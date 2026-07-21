"""基础派生指标计算，只计算不判断好坏。"""

from __future__ import annotations

from typing import Any

from .schema import derived_metrics_template


def _safe_div(numerator: Any, denominator: Any) -> float | None:
    if numerator is None or denominator in (None, 0):
        return None
    try:
        return round(float(numerator) / float(denominator), 4)
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def calculate_derived_metrics(raw_fields: dict[str, Any]) -> dict[str, Any]:
    metrics = derived_metrics_template()
    metrics["advanced_account_activation_rate"] = _safe_div(
        raw_fields.get("active_advanced_accounts"),
        raw_fields.get("total_advanced_accounts"),
    )
    metrics["current_month_success_rate"] = _safe_div(
        raw_fields.get("current_month_normal_run_count"),
        raw_fields.get("current_month_total_run_count"),
    )
    metrics["overall_success_rate"] = _safe_div(
        raw_fields.get("normal_run_count"), raw_fields.get("total_run_count")
    )
    metrics["current_month_normal_duration_rate"] = _safe_div(
        raw_fields.get("current_month_normal_duration"),
        raw_fields.get("current_month_total_duration"),
    )
    metrics["half_year_normal_duration_rate"] = _safe_div(
        raw_fields.get("half_year_normal_duration"),
        raw_fields.get("half_year_total_duration"),
    )
    metrics["unattended_duration_rate"] = _safe_div(
        raw_fields.get("unattended_duration"), raw_fields.get("total_run_duration")
    )
    metrics["top_app_concentration_rate"] = _safe_div(
        raw_fields.get("top_app_duration_in_period"),
        raw_fields.get("total_run_duration"),
    )
    metrics["recent_duration_ratio"] = _safe_div(
        raw_fields.get("last_15_days_avg_daily_duration"),
        raw_fields.get("avg_daily_duration"),
    )
    metrics["app_growth_signal"] = {
        "current_month_new_apps": raw_fields.get("current_month_new_apps"),
        "half_year_new_apps": raw_fields.get("half_year_new_apps"),
        "active_apps_in_period": raw_fields.get("active_apps_in_period"),
    }
    return metrics
