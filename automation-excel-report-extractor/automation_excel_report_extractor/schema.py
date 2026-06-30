"""Schemas and constants for Excel report extraction."""

from __future__ import annotations

from collections import OrderedDict
from copy import deepcopy
from typing import Any

SOURCE_METADATA = "metadata_override"
SOURCE_MISSING = "missing"

REQUIRED_SHEETS = (
    "数据大盘",
    "企业日数据",
    "企业周数据",
    "企业月数据",
    "应用日数据",
    "应用周数据",
    "应用月数据",
    "用户日数据",
    "用户周数据",
    "用户月数据",
    "运行明细数据",
    "企业汇总数据",
    "应用汇总数据",
    "用户汇总数据",
    "应用TOP数据",
    "用户TOP数据",
    "应用TOP增加数据",
    "应用TOP减少数据",
)

BASE_FIELDS = (
    "organization_uuid",
    "organization_name",
    "customer_short_name",
    "customer_level",
    "owner_csm",
    "technical_support",
    "rpa_renewal_stage",
    "contract_start_date",
    "days_to_expire",
    "renewal_amount",
)

METADATA_FIELDS = (
    "organization_uuid",
    "customer_short_name",
    "customer_level",
    "owner_csm",
    "technical_support",
    "rpa_renewal_stage",
    "contract_start_date",
    "days_to_expire",
    "renewal_amount",
    "period_customer_journey_count",
    "period_customer_journey_content",
    "csm_subjective_risk",
    "csm_remark",
)

RENEWAL_FIELDS = (
    *BASE_FIELDS,
    "total_advanced_account_count",
    "active_advanced_account_count",
    "active_basic_account_count",
    "current_month_non_debug_duration_hours",
    "half_year_normal_duration_hours",
    "half_year_total_duration_hours",
    "normal_run_count",
    "total_run_count",
    "unattended_duration_hours",
    "total_duration_hours",
    "current_month_new_app_count",
    "half_year_new_app_count",
    "current_active_app_count",
    "period_top_app_duration_hours",
    "robot_resource_scheduling_score",
    "period_customer_journey_count",
    "period_customer_journey_content",
    "csm_subjective_risk",
    "csm_remark",
)

ONBOARDING_FIELDS = (
    *BASE_FIELDS,
    "total_advanced_account_count",
    "activated_advanced_account_count",
    "active_advanced_account_count",
    "active_basic_account_count",
    "active_app_count",
    "deep_app_count",
    "total_app_count",
    "current_month_normal_run_count",
    "current_month_total_run_count",
    "current_month_normal_duration_hours",
    "current_month_total_duration_hours",
    "last_15_days_avg_duration_hours",
    "daily_avg_duration_hours",
    "csm_subjective_risk",
    "csm_remark",
)

RENEWAL_EXTRA_DEFAULTS: OrderedDict[str, Any] = OrderedDict(
    [
        ("total_basic_account_count", None),
        ("total_app_count", None),
        ("running_app_count", None),
        ("formal_run_ratio", None),
        ("unattended_run_ratio", None),
        ("abnormal_run_ratio", None),
        ("period_top_apps", []),
        ("monthly_series", []),
        ("user_summary", {}),
        ("app_summary", {}),
        ("run_detail_summary", {}),
    ]
)

ONBOARDING_EXTRA_DEFAULTS: OrderedDict[str, Any] = OrderedDict(
    [
        ("total_basic_account_count", None),
        ("formal_run_ratio", None),
        ("active_account_ratio", None),
        ("active_app_ratio", None),
        ("deep_app_ratio", None),
        ("monthly_series", []),
        ("user_summary", {}),
        ("app_summary", {}),
        ("run_detail_summary", {}),
    ]
)

DEFAULT_TOLERANCE_CONFIG = {
    "duration_hours_abs": 1.0,
    "duration_hours_ratio": 0.02,
    "count_abs": 3,
    "money_abs": 1.0,
    "default_abs": 0.0,
}

RENEWAL_COMPARE_FIELDS = (
    "organization_name",
    "total_advanced_account_count",
    "active_advanced_account_count",
    "active_basic_account_count",
    "current_month_non_debug_duration_hours",
    "normal_run_count",
    "total_run_count",
    "total_duration_hours",
    "current_month_new_app_count",
    "current_active_app_count",
    "period_top_app_duration_hours",
)

ONBOARDING_COMPARE_FIELDS = (
    "organization_name",
    "total_advanced_account_count",
    "activated_advanced_account_count",
    "active_advanced_account_count",
    "active_basic_account_count",
    "active_app_count",
    "deep_app_count",
    "total_app_count",
    "current_month_normal_run_count",
    "current_month_total_run_count",
    "current_month_normal_duration_hours",
    "current_month_total_duration_hours",
    "daily_avg_duration_hours",
)


def new_report(scenario: str) -> OrderedDict[str, Any]:
    """Return a fresh scenario schema with stable field order."""
    if scenario not in {"renewal", "onboarding"}:
        raise ValueError('scenario must be "renewal" or "onboarding"')
    fields = RENEWAL_FIELDS if scenario == "renewal" else ONBOARDING_FIELDS
    extra = RENEWAL_EXTRA_DEFAULTS if scenario == "renewal" else ONBOARDING_EXTRA_DEFAULTS
    result: OrderedDict[str, Any] = OrderedDict()
    result["scenario"] = scenario
    for field in fields:
        result[field] = None
    result["report_period"] = OrderedDict([("start_date", None), ("end_date", None)])
    result["extra"] = deepcopy(extra)
    result["field_sources"] = OrderedDict()
    result["warnings"] = []
    return result


def tracked_field_keys(result: dict[str, Any]) -> list[str]:
    """Return all fields that should receive a source marker."""
    keys = [key for key in result if key not in {"scenario", "report_period", "extra", "field_sources", "warnings"}]
    keys.extend(["report_period.start_date", "report_period.end_date"])
    keys.extend([f"extra.{key}" for key in result.get("extra", {})])
    return keys
