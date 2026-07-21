"""标准输出字段、错误码与轻量 schema 校验。"""

from __future__ import annotations

from copy import deepcopy
from typing import Any


SKILL_NAME = "startup-boss-data-fetcher"
SKILL_VERSION = "1.0.0"

RAW_FIELD_DEFAULTS: dict[str, Any] = {
    "organization_uuid": None,
    "organization_name": None,
    "customer_short_name": None,
    "customer_star_level": None,
    "customer_success": None,
    "technical_support": None,
    "rpa_stage": None,
    "contract_start_date": None,
    "days_to_expire": None,
    "renewal_amount": None,
    "total_advanced_accounts": None,
    "active_advanced_accounts": None,
    "active_basic_accounts": None,
    "current_month_non_debug_duration": None,
    "half_year_normal_duration": None,
    "half_year_total_duration": None,
    "normal_run_count": None,
    "total_run_count": None,
    "unattended_duration": None,
    "total_run_duration": None,
    "current_month_new_apps": None,
    "half_year_new_apps": None,
    "active_apps_in_period": None,
    "top_app_duration_in_period": None,
    "robot_resource_scheduling_score": None,
    "customer_journey_count_in_period": None,
    "customer_journey_content_in_period": None,
    "current_month_normal_run_count": None,
    "current_month_total_run_count": None,
    "current_month_normal_duration": None,
    "current_month_total_duration": None,
    "last_15_days_avg_daily_duration": None,
    "avg_daily_duration": None,
}

REQUIRED_FIELDS = [
    "organization_uuid",
    "organization_name",
    "customer_short_name",
    "customer_success",
    "technical_support",
    "rpa_stage",
    "contract_start_date",
    "total_advanced_accounts",
    "active_advanced_accounts",
    "current_month_non_debug_duration",
    "current_month_total_duration",
    "current_month_total_run_count",
    "active_apps_in_period",
    "customer_journey_content_in_period",
]

OPTIONAL_FIELDS = [
    "customer_star_level",
    "days_to_expire",
    "renewal_amount",
    "active_basic_accounts",
    "half_year_normal_duration",
    "half_year_total_duration",
    "normal_run_count",
    "total_run_count",
    "unattended_duration",
    "total_run_duration",
    "current_month_new_apps",
    "half_year_new_apps",
    "top_app_duration_in_period",
    "robot_resource_scheduling_score",
    "customer_journey_count_in_period",
    "current_month_normal_run_count",
    "current_month_normal_duration",
    "last_15_days_avg_daily_duration",
    "avg_daily_duration",
]

DURATION_FIELDS = [
    "current_month_non_debug_duration",
    "half_year_normal_duration",
    "half_year_total_duration",
    "unattended_duration",
    "total_run_duration",
    "top_app_duration_in_period",
    "current_month_normal_duration",
    "current_month_total_duration",
    "last_15_days_avg_daily_duration",
    "avg_daily_duration",
]

QUANTITY_FIELDS = [
    "days_to_expire",
    "total_advanced_accounts",
    "active_advanced_accounts",
    "active_basic_accounts",
    "normal_run_count",
    "total_run_count",
    "current_month_new_apps",
    "half_year_new_apps",
    "active_apps_in_period",
    "customer_journey_count_in_period",
    "current_month_normal_run_count",
    "current_month_total_run_count",
]

ERROR_MESSAGES = {
    "MISSING_CUSTOMER_IDENTIFIER": "Missing customer identifier.",
    "CUSTOMER_NOT_FOUND": "Customer not found from BOSS by given identifier.",
    "MULTIPLE_CUSTOMERS_MATCHED": "Multiple customers matched by given identifier.",
    "BOSS_AUTH_ERROR": "BOSS authentication or configuration error.",
    "BOSS_API_TIMEOUT": "BOSS API timeout.",
    "BOSS_API_ERROR": "BOSS API error.",
    "BOSS_RESPONSE_SCHEMA_ERROR": "BOSS response schema error.",
    "BOSS_EMPTY_RESPONSE": "BOSS API returned empty response.",
    "NORMALIZATION_ERROR": "Data normalization error.",
    "SCHEMA_VALIDATION_ERROR": "Output schema validation error.",
}


def raw_fields_template() -> dict[str, Any]:
    return deepcopy(RAW_FIELD_DEFAULTS)


def derived_metrics_template() -> dict[str, Any]:
    return {
        "advanced_account_activation_rate": None,
        "current_month_success_rate": None,
        "overall_success_rate": None,
        "current_month_normal_duration_rate": None,
        "half_year_normal_duration_rate": None,
        "unattended_duration_rate": None,
        "top_app_concentration_rate": None,
        "recent_duration_ratio": None,
        "app_growth_signal": {
            "current_month_new_apps": None,
            "half_year_new_apps": None,
            "active_apps_in_period": None,
        },
    }


def error_response(
    code: str,
    stage: str = "startup",
    details: dict[str, Any] | None = None,
    message: str | None = None,
) -> dict[str, Any]:
    return {
        "skill_name": SKILL_NAME,
        "skill_version": SKILL_VERSION,
        "stage": stage,
        "error": {
            "code": code,
            "message": message or ERROR_MESSAGES.get(code, code),
            "details": details or {},
        },
    }


def validate_output_structure(output: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for key in [
        "skill_name",
        "skill_version",
        "stage",
        "query_context",
        "api_call_summary",
        "customer",
    ]:
        if key not in output:
            errors.append(f"missing top-level key: {key}")
    customer = output.get("customer", {})
    for key in ["raw_fields", "derived_metrics", "data_quality", "source_trace"]:
        if key not in customer:
            errors.append(f"missing customer key: {key}")
    raw = customer.get("raw_fields", {})
    for key in RAW_FIELD_DEFAULTS:
        if key not in raw:
            errors.append(f"missing raw field: {key}")
    return errors
