from __future__ import annotations

import argparse
import json
import re
from copy import copy
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from openpyxl import load_workbook
from openpyxl.cell.cell import MergedCell
from openpyxl.worksheet.cell_range import CellRange

from schema import SKILL_NAME, money_text, money_to_float, normalize_quantity, validate_and_normalize


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_TEMPLATE = BASE_DIR / "templates" / "quotation_template.xlsx"
DEFAULT_OUTPUT_DIR = BASE_DIR / "outputs"
SHEET_NAME = "合同报价单"
DETAIL_HEADER_LABEL = "序号"
DETAIL_COLUMNS = {
    "item_no": "C",
    "product_name": "D",
    "unit_price": "E",
    "quantity": "F",
    "unit": "G",
    "amount": "H",
    "remark": "I",
}


def build_result(
    payload: dict[str, Any],
    success: bool,
    total: Decimal,
    missing_fields: list[str],
    warnings: list[str],
    output_path: Path | None = None,
) -> dict[str, Any]:
    customer_info = payload.get("customer_info", {})
    quotation_info = payload.get("quotation_info", {})
    commercial_context = payload.get("commercial_context", {})
    display_name = output_path.name if output_path else ""
    return {
        "skill_name": SKILL_NAME,
        "success": success,
        "customer_name": customer_info.get("customer_name") or customer_info.get("company_name") or "",
        "output_files": [
            {
                "type": "quotation",
                "format": "xlsx",
                "path": str(output_path),
                "display_name": display_name,
            }
        ]
        if output_path
        else [],
        "quotation_summary": {
            "total_amount": money_to_float(total),
            "currency": quotation_info.get("currency", "CNY"),
            "line_item_count": len(payload.get("line_items", [])),
            "valid_until": quotation_info.get("valid_until", ""),
            "approval_status": commercial_context.get("approval_status", "draft"),
        },
        "missing_fields": missing_fields,
        "warnings": warnings,
    }


def parse_date_like(value: Any) -> datetime | str | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y%m%d", "%Y年%m月%d日"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return text


def date_for_filename(value: Any) -> str:
    parsed = parse_date_like(value)
    if isinstance(parsed, datetime):
        return parsed.strftime("%Y%m%d")
    return date.today().strftime("%Y%m%d")


def display_date(value: Any) -> str:
    parsed = parse_date_like(value)
    if isinstance(parsed, datetime):
        return f"{parsed.year}年{parsed.month}月{parsed.day}日"
    return str(value or "待确认")


def safe_filename_part(value: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\r\n\t]+', "_", str(value).strip())
    return cleaned.strip(" .") or "客户"


def find_cell(ws: Any, label: str) -> tuple[int, int] | None:
    for row in ws.iter_rows():
        for cell in row:
            if cell.value == label:
                return cell.row, cell.column
    return None


def write_cell(ws: Any, coordinate: str, value: Any) -> None:
    cell = ws[coordinate]
    if isinstance(cell, MergedCell):
        for merged_range in ws.merged_cells.ranges:
            if coordinate in merged_range:
                ws.cell(merged_range.min_row, merged_range.min_col).value = value
                return
    cell.value = value


def clone_cell_style(source: Any, target: Any) -> None:
    if source.has_style:
        target._style = copy(source._style)
    target.font = copy(source.font)
    target.fill = copy(source.fill)
    target.border = copy(source.border)
    target.alignment = copy(source.alignment)
    target.number_format = source.number_format
    target.protection = copy(source.protection)


def insert_rows_preserving_merges(ws: Any, row_index: int, count: int) -> None:
    if count <= 0:
        return

    merged_ranges = [CellRange(str(merged_range)) for merged_range in ws.merged_cells.ranges]
    for merged_range in list(ws.merged_cells.ranges):
        ws.unmerge_cells(str(merged_range))

    ws.insert_rows(row_index, count)

    for merged_range in merged_ranges:
        if merged_range.min_row >= row_index:
            merged_range.shift(row_shift=count)
        elif merged_range.max_row >= row_index:
            merged_range.max_row += count
        ws.merge_cells(str(merged_range))


def copy_detail_row_style(ws: Any, source_row: int, target_row: int) -> None:
    ws.row_dimensions[target_row].height = ws.row_dimensions[source_row].height
    for col in range(3, 10):
        clone_cell_style(ws.cell(source_row, col), ws.cell(target_row, col))


def clear_detail_rows(ws: Any, start_row: int, end_row: int) -> None:
    for row in range(start_row, end_row + 1):
        for col in range(3, 10):
            ws.cell(row, col).value = None


def fill_notes(ws: Any, row: int, valid_until: str, tax_included: bool, approval_status: str) -> None:
    tax_note = "价格为含税报价；" if tax_included else "价格为未税报价，税费以最终合同为准。"
    if approval_status == "approved":
        approval_note = "本报价已完成商务确认，以最终合同为准。"
    else:
        approval_note = "本报价为草案，需经商务确认后对外发送。"
    notes = (
        " 说明： \n"
        f"1. 本次报价有效期截止至{valid_until}，逾期请复询；\n"
        f"2. {tax_note}\n"
        "3. 报价请勿外传；\n"
        f"4. {approval_note}"
    )
    write_cell(ws, f"C{row}", notes)


def fill_workbook(payload: dict[str, Any], total: Decimal, output_path: Path, template_path: Path) -> None:
    with template_path.open("rb") as template_file:
        wb = load_workbook(template_file)
    ws = wb[SHEET_NAME] if SHEET_NAME in wb.sheetnames else wb[wb.sheetnames[0]]
    if ws.title != SHEET_NAME:
        ws.title = SHEET_NAME

    customer_info = payload.get("customer_info", {})
    manager_info = payload.get("account_manager_info", {})
    quotation_info = payload.get("quotation_info", {})
    commercial_context = payload.get("commercial_context", {})
    line_items = payload.get("line_items", [])

    header_cell = find_cell(ws, DETAIL_HEADER_LABEL)
    if not header_cell:
        raise ValueError("模板中未找到产品明细表头：序号")
    header_row = header_cell[0]
    detail_start_row = header_row + 1
    notes_cell = None
    for row in ws.iter_rows():
        for cell in row:
            if isinstance(cell.value, str) and "说明" in cell.value:
                notes_cell = (cell.row, cell.column)
                break
        if notes_cell:
            break
    if not notes_cell:
        raise ValueError("模板中未找到说明区域")

    notes_row = notes_cell[0]
    default_capacity = notes_row - detail_start_row
    extra_rows = max(0, len(line_items) - default_capacity)
    if extra_rows:
        insert_rows_preserving_merges(ws, notes_row, extra_rows)
        for target_row in range(notes_row, notes_row + extra_rows):
            copy_detail_row_style(ws, notes_row - 1, target_row)
        notes_row += extra_rows

    clear_detail_rows(ws, detail_start_row, notes_row - 1)

    quotation_date = parse_date_like(quotation_info.get("quotation_date"))
    valid_until = quotation_info.get("valid_until") or "待确认"
    valid_until_cell_value = parse_date_like(valid_until)

    write_cell(ws, "C3", quotation_info.get("quotation_title") or "影刀产品报价单")
    if quotation_date:
        write_cell(ws, "H3", quotation_date)
    if valid_until_cell_value:
        write_cell(ws, "H5", valid_until_cell_value)

    write_cell(ws, "C8", f"姓名：{manager_info.get('name', '')}")
    write_cell(ws, "C9", f"职位：{manager_info.get('title', '')}")
    write_cell(ws, "C10", f"手机号码：{manager_info.get('phone', '')}")
    write_cell(ws, "F8", f"公司：{customer_info.get('company_name', '')}")
    write_cell(ws, "F9", f"联系人：{customer_info.get('contact_name', '')}")
    write_cell(ws, "F10", f"手机号码：{customer_info.get('contact_phone', '')}")
    write_cell(ws, "H8", customer_info.get("company_address") or "待补充")

    for offset, item in enumerate(line_items):
        row = detail_start_row + offset
        write_cell(ws, f"{DETAIL_COLUMNS['item_no']}{row}", item.get("item_no", offset + 1))
        write_cell(ws, f"{DETAIL_COLUMNS['product_name']}{row}", item.get("product_name", ""))
        unit_price = item.get("unit_price")
        write_cell(ws, f"{DETAIL_COLUMNS['unit_price']}{row}", money_text(unit_price) if unit_price is not None else "")
        quantity = item.get("quantity")
        write_cell(ws, f"{DETAIL_COLUMNS['quantity']}{row}", normalize_quantity(quantity) if quantity is not None else "")
        write_cell(ws, f"{DETAIL_COLUMNS['unit']}{row}", item.get("unit", ""))
        write_cell(ws, f"{DETAIL_COLUMNS['amount']}{row}", money_text(item.get("amount", Decimal("0"))))
        write_cell(ws, f"{DETAIL_COLUMNS['remark']}{row}", item.get("remark", ""))

    fill_notes(
        ws,
        notes_row,
        display_date(valid_until),
        bool(quotation_info.get("tax_included", True)),
        commercial_context.get("approval_status", "draft"),
    )
    write_cell(ws, f"H{notes_row}", "总计")
    write_cell(ws, f"I{notes_row}", money_text(total))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        wb.save(output_path)
    finally:
        archive = getattr(wb, "_archive", None)
        if archive:
            archive.close()
        wb.close()


def generate_quotation(payload: dict[str, Any]) -> dict[str, Any]:
    normalized, missing_fields, warnings, total = validate_and_normalize(payload)
    if missing_fields:
        return build_result(normalized, False, total, sorted(set(missing_fields)), warnings)

    template_path = Path(normalized.get("template_path") or DEFAULT_TEMPLATE)
    if not template_path.is_absolute():
        template_path = (BASE_DIR / template_path).resolve()
    if not template_path.exists():
        return build_result(normalized, False, total, ["template_path"], warnings + [f"模板不存在：{template_path}"])

    output_dir = Path(normalized.get("output_dir") or DEFAULT_OUTPUT_DIR)
    if not output_dir.is_absolute():
        output_dir = (BASE_DIR / output_dir).resolve()

    customer_info = normalized.get("customer_info", {})
    customer_name = customer_info.get("customer_short_name") or customer_info.get("customer_name") or customer_info.get("company_name")
    date_part = date_for_filename(normalized.get("quotation_info", {}).get("quotation_date"))
    output_path = output_dir / f"{safe_filename_part(customer_name)}_续费报价单_{date_part}.xlsx"

    try:
        fill_workbook(normalized, total, output_path, template_path)
    except Exception as exc:
        return build_result(normalized, False, total, missing_fields, warnings + [f"生成报价单失败：{exc}"])

    return build_result(normalized, True, total, missing_fields, warnings, output_path)


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Yingdao renewal quotation xlsx.")
    parser.add_argument("--input", required=True, help="Path to input JSON.")
    parser.add_argument("--output-json", help="Optional path to write result JSON.")
    args = parser.parse_args()

    payload = load_json(Path(args.input))
    result = generate_quotation(payload)
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output_json:
        Path(args.output_json).write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
