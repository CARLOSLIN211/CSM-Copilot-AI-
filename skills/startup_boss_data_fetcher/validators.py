"""数据质量校验。"""

from __future__ import annotations

from typing import Any

from .schema import DURATION_FIELDS, OPTIONAL_FIELDS, QUANTITY_FIELDS, REQUIRED_FIELDS


def _is_missing(value: Any) -> bool:
    return value is None or value == "" or value == []


def validate_data_quality(
    raw_fields: dict[str, Any], stage: str = "startup"
) -> dict[str, Any]:
    missing_required_fields = [
        field for field in REQUIRED_FIELDS if _is_missing(raw_fields.get(field))
    ]
    missing_optional_fields = [
        field for field in OPTIONAL_FIELDS if _is_missing(raw_fields.get(field))
    ]
    abnormal_fields: list[dict[str, Any]] = []

    def add(field: str, value: Any, reason: str, severity: str = "warning") -> None:
        abnormal_fields.append(
            {"field": field, "value": value, "reason": reason, "severity": severity}
        )

    pairs = [
        (
            "active_advanced_accounts",
            "total_advanced_accounts",
            "active_advanced_accounts cannot be greater than total_advanced_accounts",
        ),
        (
            "current_month_normal_run_count",
            "current_month_total_run_count",
            "current_month_normal_run_count cannot be greater than current_month_total_run_count",
        ),
        (
            "normal_run_count",
            "total_run_count",
            "normal_run_count cannot be greater than total_run_count",
        ),
        (
            "current_month_normal_duration",
            "current_month_total_duration",
            "current_month_normal_duration cannot be greater than current_month_total_duration",
        ),
        (
            "half_year_normal_duration",
            "half_year_total_duration",
            "half_year_normal_duration cannot be greater than half_year_total_duration",
        ),
        (
            "unattended_duration",
            "total_run_duration",
            "unattended_duration cannot be greater than total_run_duration",
        ),
        (
            "top_app_duration_in_period",
            "total_run_duration",
            "top_app_duration_in_period cannot be greater than total_run_duration",
        ),
    ]
    for left, right, reason in pairs:
        left_value = raw_fields.get(left)
        right_value = raw_fields.get(right)
        if (
            left_value is not None
            and right_value is not None
            and left_value > right_value
        ):
            add(left, left_value, reason)

    for field in QUANTITY_FIELDS:
        value = raw_fields.get(field)
        if value is not None and value < 0:
            add(field, value, f"{field} cannot be negative")
    for field in DURATION_FIELDS:
        value = raw_fields.get(field)
        if value is not None and value < 0:
            add(field, value, f"{field} cannot be negative")

    if _is_missing(raw_fields.get("days_to_expire")) or not isinstance(
        raw_fields.get("days_to_expire"), int
    ):
        add(
            "days_to_expire",
            raw_fields.get("days_to_expire"),
            "days_to_expire is empty or non-numeric",
        )

    rpa_stage = str(raw_fields.get("rpa_stage") or "").lower()
    if (
        stage == "startup"
        and rpa_stage
        and "启动" not in rpa_stage
        and "startup" not in rpa_stage
    ):
        add(
            "rpa_stage",
            raw_fields.get("rpa_stage"),
            "BOSS returned customer stage is not startup",
        )

    return {
        "missing_required_fields": missing_required_fields,
        "missing_optional_fields": missing_optional_fields,
        "abnormal_fields": abnormal_fields,
        "warnings": [],
    }
