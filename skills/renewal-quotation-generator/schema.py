from __future__ import annotations

from copy import deepcopy
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any


SKILL_NAME = "renewal-quotation-generator"
ITEM_TYPES = {"renewal", "upsell", "gift", "discount", "service", "other"}
TWOPLACES = Decimal("0.01")


def decimal_or_none(value: Any) -> Decimal | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, str):
        cleaned = value.replace(",", "").replace("元", "").strip()
    else:
        cleaned = str(value)
    try:
        return Decimal(cleaned)
    except (InvalidOperation, ValueError):
        return None


def money_to_float(value: Decimal) -> float:
    return float(value.quantize(TWOPLACES, rounding=ROUND_HALF_UP))


def money_text(value: Decimal) -> str:
    return f"{value.quantize(TWOPLACES, rounding=ROUND_HALF_UP):.2f}元"


def normalize_quantity(value: Decimal) -> int | float:
    if value == value.to_integral_value():
        return int(value)
    return float(value)


def validate_and_normalize(payload: dict[str, Any]) -> tuple[dict[str, Any], list[str], list[str], Decimal]:
    data = deepcopy(payload)
    missing_fields: list[str] = []
    warnings: list[str] = []
    total = Decimal("0")

    customer_info = data.setdefault("customer_info", {})
    quotation_info = data.setdefault("quotation_info", {})
    commercial_context = data.setdefault("commercial_context", {})
    line_items = data.get("line_items")

    if not str(customer_info.get("company_name") or "").strip():
        missing_fields.append("customer_info.company_name")

    if not isinstance(line_items, list) or not line_items:
        missing_fields.append("line_items")
        data["line_items"] = []
        return data, missing_fields, warnings, total

    if not str(quotation_info.get("valid_until") or "").strip():
        quotation_info["valid_until"] = "待确认"
        warnings.append("valid_until 缺失，已填入待确认")

    if not quotation_info.get("quotation_title"):
        quotation_info["quotation_title"] = "影刀产品报价单"

    if not quotation_info.get("currency"):
        quotation_info["currency"] = "CNY"

    if not commercial_context.get("approval_status"):
        commercial_context["approval_status"] = "draft"

    normalized_items: list[dict[str, Any]] = []
    for index, raw_item in enumerate(line_items):
        item = deepcopy(raw_item)
        prefix = f"line_items[{index}]"
        item_type = item.get("item_type") or "other"
        if item_type not in ITEM_TYPES:
            warnings.append(f"{prefix}.item_type 非法，已按 other 处理")
            item_type = "other"
        item["item_type"] = item_type

        unit_price = decimal_or_none(item.get("unit_price"))
        quantity = decimal_or_none(item.get("quantity"))
        override = decimal_or_none(item.get("amount_override"))

        for field_name, value in (("unit_price", unit_price), ("quantity", quantity), ("amount_override", override)):
            if value is not None and value < 0:
                missing_fields.append(f"{prefix}.{field_name}")

        if item_type == "gift":
            amount = Decimal("0")
            remark = str(item.get("remark") or "")
            if "赠送" not in remark and "商务确认" not in remark:
                item["remark"] = f"{remark}；赠送" if remark else "赠送"
                warnings.append(f"{prefix}.remark 缺少赠送/商务确认，已补充赠送标识")
        else:
            if unit_price is None:
                missing_fields.append(f"{prefix}.unit_price")
            if quantity is None:
                missing_fields.append(f"{prefix}.quantity")
            if unit_price is None or quantity is None:
                amount = Decimal("0")
            elif override is not None:
                amount = override
                warnings.append(f"{prefix} 存在手动覆盖金额")
            else:
                amount = unit_price * quantity

        if amount < 0:
            missing_fields.append(f"{prefix}.amount")
            amount = Decimal("0")

        item["item_no"] = item.get("item_no") or index + 1
        item["unit_price"] = unit_price
        item["quantity"] = quantity
        item["amount"] = amount
        total += amount
        normalized_items.append(item)

    data["line_items"] = normalized_items
    return data, missing_fields, warnings, total
