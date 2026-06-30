"""Validation and cross-check helpers."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from .schema import (
    DEFAULT_TOLERANCE_CONFIG,
    ONBOARDING_COMPARE_FIELDS,
    RENEWAL_COMPARE_FIELDS,
    tracked_field_keys,
)
from .workbook_reader import to_number


def validate_complete(result: dict[str, Any]) -> None:
    """Ensure every field has a source marker and required containers exist."""
    if "field_sources" not in result:
        result["field_sources"] = {}
    if "warnings" not in result:
        result["warnings"] = []
    for key in tracked_field_keys(result):
        if key not in result["field_sources"]:
            result["field_sources"][key] = "missing"
            result["warnings"].append(f"{key} 缺少来源标记，已补为 missing。")


def compare_with_html_extract(
    excel_result: dict[str, Any],
    html_result: dict[str, Any],
    tolerance_config: dict | None = None,
) -> dict:
    """Compare Excel extraction output with HTML extractor output."""
    config = deepcopy(DEFAULT_TOLERANCE_CONFIG)
    if tolerance_config:
        config.update(tolerance_config)

    scenario = excel_result.get("scenario") or html_result.get("scenario") or "renewal"
    fields = ONBOARDING_COMPARE_FIELDS if scenario == "onboarding" else RENEWAL_COMPARE_FIELDS
    matched_fields: list[str] = []
    mismatched_fields: list[dict[str, Any]] = []
    missing_in_excel: list[str] = []
    missing_in_html: list[str] = []
    warnings: list[str] = []

    for field in fields:
        excel_value = _lookup_value(excel_result, field)
        html_value = _lookup_value(html_result, field)
        if _is_missing(excel_value):
            missing_in_excel.append(field)
            continue
        if _is_missing(html_value):
            missing_in_html.append(field)
            continue
        mismatch = _compare_field(field, excel_value, html_value, config)
        if mismatch is None:
            matched_fields.append(field)
        else:
            mismatched_fields.append(mismatch)
            if mismatch["severity"] == "low":
                warnings.append(f"{field} 存在轻微差异，需要人工确认。")

    total = len(fields)
    match_score = round(len(matched_fields) / total, 4) if total else 0.0
    high_mismatch = any(item["severity"] == "high" for item in mismatched_fields)
    if high_mismatch or missing_in_excel or missing_in_html:
        status = "fail"
    elif mismatched_fields:
        status = "warning"
    else:
        status = "pass"

    return {
        "match_score": match_score,
        "status": status,
        "matched_fields": matched_fields,
        "mismatched_fields": mismatched_fields,
        "missing_in_excel": missing_in_excel,
        "missing_in_html": missing_in_html,
        "warnings": warnings,
    }


def _compare_field(field: str, excel_value: Any, html_value: Any, config: dict[str, Any]) -> dict[str, Any] | None:
    excel_number = to_number(excel_value)
    html_number = to_number(html_value)
    if excel_number is not None and html_number is not None:
        diff = abs(float(excel_number) - float(html_number))
        tolerance = _field_tolerance(field, excel_number, html_number, config)
        if diff == 0:
            return None
        severity = "low" if diff <= tolerance else "high"
        return {
            "field": field,
            "excel_value": excel_value,
            "html_value": html_value,
            "diff": round(diff, 4),
            "tolerance": tolerance,
            "severity": severity,
        }
    if str(excel_value) == str(html_value):
        return None
    return {
        "field": field,
        "excel_value": excel_value,
        "html_value": html_value,
        "diff": None,
        "tolerance": 0,
        "severity": "high",
    }


def _field_tolerance(field: str, excel_number: Any, html_number: Any, config: dict[str, Any]) -> float:
    if "duration_hours" in field:
        ratio_tolerance = max(abs(float(excel_number)), abs(float(html_number))) * float(config["duration_hours_ratio"])
        return round(max(float(config["duration_hours_abs"]), ratio_tolerance), 4)
    if field.endswith("_count") or "count" in field:
        return float(config["count_abs"])
    if "amount" in field or "money" in field:
        return float(config["money_abs"])
    return float(config["default_abs"])


def _lookup_value(payload: dict[str, Any], field: str) -> Any:
    if field in payload:
        return payload[field]
    if field in payload.get("renewal_phase", {}):
        return payload["renewal_phase"][field]
    if field in payload.get("startup_phase", {}):
        return payload["startup_phase"][field]
    if field in payload.get("onboarding_phase", {}):
        return payload["onboarding_phase"][field]
    return payload.get("extra", {}).get(field)


def _is_missing(value: Any) -> bool:
    return value is None or value == "" or value == [] or value == {}
