"""Workbook loading and normalization helpers."""

from __future__ import annotations

import math
import re
import warnings
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from .schema import REQUIRED_SHEETS

MISSING_TOKENS = {"", "nan", "none", "null", "#name?", "#value!", "#ref!", "#n/a", "#div/0!"}


@dataclass
class WorkbookData:
    """Normalized workbook tables keyed by sheet name."""

    path: Path
    sheet_names: list[str]
    tables: dict[str, list[dict[str, Any]]]
    headers: dict[str, list[str]]
    warnings: list[str] = field(default_factory=list)

    def rows(self, sheet: str) -> list[dict[str, Any]]:
        return self.tables.get(sheet, [])

    def first_row(self, sheet: str) -> dict[str, Any]:
        rows = self.rows(sheet)
        return rows[0] if rows else {}


def read_workbook(excel_path: str) -> WorkbookData:
    """Read an Excel workbook into normalized row dictionaries."""
    path = Path(excel_path)
    if not path.exists():
        raise FileNotFoundError(f"Excel file not found: {path}")

    warnings.filterwarnings("ignore", message="Unknown extension is not supported.*", category=UserWarning)
    warnings.filterwarnings("ignore", message="Conditional Formatting extension is not supported.*", category=UserWarning)
    warnings.filterwarnings("ignore", category=ResourceWarning, module="xml.etree.ElementTree")
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Unknown extension is not supported.*", category=UserWarning)
        warnings.filterwarnings("ignore", message="Conditional Formatting extension is not supported.*", category=UserWarning)
        wb = load_workbook(path, read_only=True, data_only=True)
    tables: dict[str, list[dict[str, Any]]] = {}
    headers: dict[str, list[str]] = {}
    warning_messages: list[str] = []
    sheet_names = list(wb.sheetnames)

    for required in REQUIRED_SHEETS:
        if required not in sheet_names:
            warning_messages.append(f"sheet 缺失：{required}")

    try:
        for sheet_name in sheet_names:
            ws = wb[sheet_name]
            header_index, header = _find_header(ws)
            if not header:
                tables[sheet_name] = []
                headers[sheet_name] = []
                if sheet_name in REQUIRED_SHEETS and sheet_name != "数据大盘":
                    warning_messages.append(f"{sheet_name} 未识别到有效表头。")
                continue
            headers[sheet_name] = header
            rows: list[dict[str, Any]] = []
            for row in ws.iter_rows(min_row=header_index + 2, values_only=True):
                values = [_clean_value(value) for value in row[: len(header)]]
                if not any(value is not None for value in values):
                    continue
                rows.append({column: values[index] if index < len(values) else None for index, column in enumerate(header)})
            tables[sheet_name] = rows
    finally:
        wb.close()

    return WorkbookData(path=path, sheet_names=sheet_names, tables=tables, headers=headers, warnings=warning_messages)


def _find_header(ws: Any) -> tuple[int, list[str]]:
    for index, row in enumerate(ws.iter_rows(values_only=True), start=1):
        raw = [_clean_header(value) for value in row]
        non_empty = [value for value in raw if value]
        if len(non_empty) < 2:
            continue
        seen: dict[str, int] = {}
        header: list[str] = []
        for name in raw:
            if not name:
                header.append("")
                continue
            seen[name] = seen.get(name, 0) + 1
            header.append(name if seen[name] == 1 else f"{name}_{seen[name]}")
        return index - 1, header
    return 0, []


def _clean_header(value: Any) -> str:
    value = _clean_value(value)
    if value is None:
        return ""
    return re.sub(r"\s+", "", str(value)).strip()


def _clean_value(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    if isinstance(value, (datetime, date)):
        return value
    if isinstance(value, str):
        text = re.sub(r"\s+", " ", value).strip()
        if text.lower() in MISSING_TOKENS:
            return None
        return text
    return value


def get_value(row: dict[str, Any], *columns: str) -> Any:
    """Return the first present value from a row by exact normalized column name."""
    for column in columns:
        value = row.get(column)
        if value is not None:
            return value
    return None


def normalize_date(value: Any) -> str | None:
    """Normalize date-like values to YYYY-MM-DD."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    text = str(value).strip()
    if re.fullmatch(r"\d{8}", text):
        return f"{text[:4]}-{text[4:6]}-{text[6:8]}"
    text = text.replace("年", "-").replace("月", "-").replace("日", "")
    text = text.replace("/", "-").replace(".", "-")
    match = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", text)
    if not match:
        return None
    year, month, day = (int(part) for part in match.groups())
    return f"{year:04d}-{month:02d}-{day:02d}"


def normalize_month(value: Any) -> str | None:
    """Normalize month-like values to YYYY-MM."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return f"{value.year:04d}-{value.month:02d}"
    text = str(value).strip()
    if re.fullmatch(r"\d{6}", text):
        return f"{text[:4]}-{text[4:6]}"
    text = text.replace("年", "-").replace("月", "")
    match = re.search(r"(\d{4})[-/]?(\d{1,2})", text)
    if not match:
        return None
    year, month = (int(part) for part in match.groups())
    return f"{year:04d}-{month:02d}"


def to_number(value: Any) -> float | int | None:
    """Coerce a numeric-looking value to int or float."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return _int_or_float(value)
    text = str(value).replace(",", "").replace("，", "").replace("¥", "").replace("￥", "").strip()
    match = re.search(r"-?\d+(?:\.\d+)?", text)
    if not match:
        return None
    number = float(match.group(0))
    if "%" in text:
        number /= 100
    return _int_or_float(number)


def _int_or_float(value: float | int) -> float | int:
    number = float(value)
    return int(number) if number.is_integer() else round(number, 4)


def round_number(value: Any, digits: int = 4) -> float | int | None:
    number = to_number(value)
    if number is None:
        return None
    rounded = round(float(number), digits)
    return int(rounded) if rounded.is_integer() else rounded
