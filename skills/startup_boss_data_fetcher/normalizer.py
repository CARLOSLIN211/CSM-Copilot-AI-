"""字段标准化：日期、金额、时长、数量和文本。"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from .schema import DURATION_FIELDS, QUANTITY_FIELDS


def normalize_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def normalize_date(value: Any) -> str | None:
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        ts = float(value)
        if ts > 10_000_000_000:
            ts /= 1000
        return datetime.fromtimestamp(ts, tz=timezone.utc).date().isoformat()
    text = str(value).strip()
    for fmt in (
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%Y%m%d",
        "%Y-%m-%d %H:%M:%S",
        "%Y/%m/%d %H:%M:%S",
    ):
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).date().isoformat()
    except ValueError:
        return None


def normalize_amount(value: Any) -> float | None:
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace(",", "").replace("¥", "").replace("￥", "")
    multiplier = 1
    if "万" in text:
        multiplier = 10_000
        text = text.replace("万元", "").replace("万", "")
    match = re.search(r"-?\d+(?:\.\d+)?", text)
    if not match:
        return None
    return float(match.group()) * multiplier


def normalize_duration(value: Any, unit: str | None = None) -> float | None:
    """统一转小时，保留两位小数；数值无单位时按小时处理。"""
    if value in (None, ""):
        return None
    raw_unit = (unit or "").lower()
    number: float | None = None
    if isinstance(value, dict):
        raw_unit = str(value.get("unit") or raw_unit).lower()
        value = value.get("value")
    if isinstance(value, (int, float)):
        number = float(value)
    else:
        text = str(value).strip().lower()
        match = re.search(r"-?\d+(?:\.\d+)?", text)
        if not match:
            return None
        number = float(match.group())
        if any(token in text for token in ["毫秒", "ms", "millisecond"]):
            raw_unit = "ms"
        elif any(token in text for token in ["秒", "sec", "second"]):
            raw_unit = "second"
        elif any(token in text for token in ["分钟", "minute", "min"]):
            raw_unit = "minute"
        elif any(token in text for token in ["小时", "hour", "h"]):
            raw_unit = "hour"
    if raw_unit in {"ms", "millisecond", "milliseconds", "毫秒"}:
        hours = number / 3_600_000
    elif raw_unit in {"s", "sec", "second", "seconds", "秒"}:
        hours = number / 3600
    elif raw_unit in {"m", "min", "minute", "minutes", "分钟"}:
        hours = number / 60
    else:
        hours = number
    return round(hours, 2)


def normalize_quantity(value: Any) -> int | None:
    if value in (None, ""):
        return None
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return int(value)
    match = re.search(r"-?\d+(?:\.\d+)?", str(value).replace(",", ""))
    if not match:
        return None
    return int(float(match.group()))


def normalize_raw_fields(raw_fields: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(raw_fields)
    for key in [
        "organization_uuid",
        "organization_name",
        "customer_short_name",
        "customer_star_level",
        "customer_success",
        "technical_support",
        "rpa_stage",
        "customer_journey_content_in_period",
    ]:
        normalized[key] = normalize_text(normalized.get(key))
    normalized["contract_start_date"] = normalize_date(
        normalized.get("contract_start_date")
    )
    normalized["renewal_amount"] = normalize_amount(normalized.get("renewal_amount"))
    for key in DURATION_FIELDS:
        normalized[key] = normalize_duration(normalized.get(key))
    for key in QUANTITY_FIELDS:
        normalized[key] = normalize_quantity(normalized.get(key))
    return normalized
