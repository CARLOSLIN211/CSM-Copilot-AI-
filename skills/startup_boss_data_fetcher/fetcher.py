"""启动期 BOSS 数据抓取主编排。"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from .client import BossAPIClient, BossAPIError
from .metrics import calculate_derived_metrics
from .normalizer import normalize_duration, normalize_raw_fields
from .schema import (
    SKILL_NAME,
    SKILL_VERSION,
    error_response,
    raw_fields_template,
    validate_output_structure,
)
from .validators import validate_data_quality


MODULE_FIELDS = {
    "customer_profile": [
        "organization_uuid",
        "organization_name",
        "customer_short_name",
        "customer_star_level",
        "customer_success",
        "technical_support",
        "rpa_stage",
        "contract_start_date",
        "days_to_expire",
        "renewal_amount",
    ],
    "account_usage": [
        "total_advanced_accounts",
        "active_advanced_accounts",
        "active_basic_accounts",
    ],
    "rpa_runtime_metrics": [
        "current_month_non_debug_duration",
        "half_year_normal_duration",
        "half_year_total_duration",
        "normal_run_count",
        "total_run_count",
        "unattended_duration",
        "total_run_duration",
        "current_month_normal_run_count",
        "current_month_total_run_count",
        "current_month_normal_duration",
        "current_month_total_duration",
        "last_15_days_avg_daily_duration",
        "avg_daily_duration",
    ],
    "application_metrics": [
        "current_month_new_apps",
        "half_year_new_apps",
        "active_apps_in_period",
        "top_app_duration_in_period",
    ],
    "robot_resource_score": ["robot_resource_scheduling_score"],
    "customer_journey": [
        "customer_journey_count_in_period",
        "customer_journey_content_in_period",
    ],
}


def _today() -> date:
    return date.today()


def _parse_date_or_default(value: str | None, default: date) -> date:
    if not value:
        return default
    return datetime.strptime(value, "%Y-%m-%d").date()


def _date_windows(start_date: str | None, end_date: str | None) -> dict[str, str]:
    end = _parse_date_or_default(end_date, _today())
    start = _parse_date_or_default(start_date, end - timedelta(days=30))
    month_start = end.replace(day=1)
    return {
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "last_15_start_date": (end - timedelta(days=14)).isoformat(),
        "last_15_end_date": end.isoformat(),
        "half_year_start_date": (end - timedelta(days=179)).isoformat(),
        "half_year_end_date": end.isoformat(),
        "month_start_date": month_start.isoformat(),
        "month_end_date": end.isoformat(),
    }


def _resolve_identifier(
    organization_uuid: str | None,
    organization_name: str | None,
    customer_short_name: str | None,
) -> dict[str, str | None]:
    if organization_uuid:
        return {
            "type": "organization_uuid",
            "value": organization_uuid,
            "organization_uuid": organization_uuid,
        }
    if organization_name:
        return {
            "type": "organization_name",
            "value": organization_name,
            "organization_name": organization_name,
        }
    if customer_short_name:
        return {
            "type": "customer_short_name",
            "value": customer_short_name,
            "customer_short_name": customer_short_name,
        }
    raise BossAPIError("MISSING_CUSTOMER_IDENTIFIER", "Missing customer identifier.")


def _unwrap_response(response: Any) -> Any:
    if response is None:
        raise BossAPIError("BOSS_EMPTY_RESPONSE", "BOSS API returned empty response.")
    if isinstance(response, dict):
        if response.get("code") in {401, 403, "401", "403"}:
            raise BossAPIError("BOSS_AUTH_ERROR", "BOSS authentication failed.")
        if response.get("success") is False:
            raise BossAPIError(
                "BOSS_API_ERROR", str(response.get("message") or "BOSS API error.")
            )
        for key in ("data", "result"):
            if key in response:
                return response[key]
    return response


def _as_records(data: Any) -> list[dict[str, Any]]:
    data = _unwrap_response(data)
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    if isinstance(data, dict):
        for key in ("records", "items", "list", "rows"):
            if isinstance(data.get(key), list):
                return [item for item in data[key] if isinstance(item, dict)]
        return [data]
    raise BossAPIError("BOSS_RESPONSE_SCHEMA_ERROR", "Unexpected BOSS response schema.")


def _extract_single_customer(response: Any, identifier_type: str) -> dict[str, Any]:
    records = _as_records(response)
    if not records:
        raise BossAPIError(
            "CUSTOMER_NOT_FOUND", "Customer not found from BOSS by given identifier."
        )
    if identifier_type != "organization_uuid" and len(records) > 1:
        raise BossAPIError(
            "MULTIPLE_CUSTOMERS_MATCHED",
            "Multiple customers matched by given identifier.",
        )
    return records[0]


def _pick(record: dict[str, Any], *names: str) -> Any:
    for name in names:
        if name in record and record[name] not in (None, ""):
            return record[name]
    return None


def _sum(records: list[dict[str, Any]], *names: str) -> Any:
    values = [_pick(record, *names) for record in records]
    values = [v for v in values if v not in (None, "")]
    if not values:
        return None
    total = 0
    for value in values:
        try:
            total += float(value)
        except (TypeError, ValueError):
            return None
    return total


def _sum_duration(records: list[dict[str, Any]], *names: str) -> Any:
    values = [_pick(record, *names) for record in records]
    values = [v for v in values if v not in (None, "")]
    if not values:
        return None
    total = 0.0
    for value in values:
        normalized = normalize_duration(value)
        if normalized is None:
            return None
        total += normalized
    return round(total, 2)


def _avg_daily_duration(records: list[dict[str, Any]], start: str, end: str) -> Any:
    total = _sum_duration(
        records, "total_run_duration", "run_duration", "duration", "duration_hours"
    )
    if total is None:
        return None
    days = (
        datetime.strptime(end, "%Y-%m-%d").date()
        - datetime.strptime(start, "%Y-%m-%d").date()
    ).days + 1
    return total / max(days, 1)


def _trace(module: str, fields: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        field: {
            "module": module,
            "api_name": module,
            "raw_field_name": field,
            "raw_value": value,
        }
        for field, value in fields.items()
    }


def fetch_customer_profile(client, customer_identifier: dict) -> dict:
    params = {customer_identifier["type"]: customer_identifier["value"]}
    record = _extract_single_customer(
        client.get("customer_profile", params=params), str(customer_identifier["type"])
    )
    return {
        "organization_uuid": _pick(
            record, "organization_uuid", "organizationUuid", "org_uuid", "uuid"
        ),
        "organization_name": _pick(
            record, "organization_name", "organizationName", "name"
        ),
        "customer_short_name": _pick(
            record, "customer_short_name", "customerShortName", "abbr", "short_name"
        ),
        "customer_star_level": _pick(
            record, "customer_star_level", "customerStarLevel", "star_level"
        ),
        "customer_success": _pick(record, "customer_success", "customerSuccess", "csm"),
        "technical_support": _pick(
            record, "technical_support", "technicalSupport", "ts"
        ),
        "rpa_stage": _pick(record, "rpa_stage", "rpaStage", "stage"),
        "contract_start_date": _pick(
            record, "contract_start_date", "contractStartDate", "start_date"
        ),
        "days_to_expire": _pick(record, "days_to_expire", "daysToExpire"),
        "renewal_amount": _pick(record, "renewal_amount", "renewalAmount"),
    }


def fetch_account_usage(
    client, organization_uuid: str, start_date: str, end_date: str
) -> dict:
    records = _as_records(
        client.get(
            "account_usage",
            {
                "organization_uuid": organization_uuid,
                "start_date": start_date,
                "end_date": end_date,
            },
        )
    )
    record = records[0] if len(records) == 1 else {}
    return {
        "total_advanced_accounts": _pick(
            record, "total_advanced_accounts", "totalAdvancedAccounts"
        )
        or _sum(records, "total_advanced_accounts", "totalAdvancedAccounts"),
        "active_advanced_accounts": _pick(
            record, "active_advanced_accounts", "activeAdvancedAccounts"
        )
        or _sum(records, "active_advanced_accounts", "activeAdvancedAccounts"),
        "active_basic_accounts": _pick(
            record, "active_basic_accounts", "activeBasicAccounts"
        )
        or _sum(records, "active_basic_accounts", "activeBasicAccounts"),
    }


def fetch_rpa_runtime_metrics(
    client, organization_uuid: str, start_date: str, end_date: str
) -> dict:
    windows = _date_windows(start_date, end_date)
    period_records = _as_records(
        client.get(
            "rpa_runtime_metrics",
            {
                "organization_uuid": organization_uuid,
                "start_date": windows["start_date"],
                "end_date": windows["end_date"],
            },
        )
    )
    month_records = _as_records(
        client.get(
            "rpa_runtime_metrics",
            {
                "organization_uuid": organization_uuid,
                "start_date": windows["month_start_date"],
                "end_date": windows["month_end_date"],
                "window": "current_month",
            },
        )
    )
    half_records = _as_records(
        client.get(
            "rpa_runtime_metrics",
            {
                "organization_uuid": organization_uuid,
                "start_date": windows["half_year_start_date"],
                "end_date": windows["half_year_end_date"],
                "window": "half_year",
            },
        )
    )
    recent_records = _as_records(
        client.get(
            "rpa_runtime_metrics",
            {
                "organization_uuid": organization_uuid,
                "start_date": windows["last_15_start_date"],
                "end_date": windows["last_15_end_date"],
                "window": "last_15_days",
            },
        )
    )
    return {
        "current_month_non_debug_duration": _sum_duration(
            month_records,
            "current_month_non_debug_duration",
            "non_debug_duration",
            "nonDebugDuration",
        ),
        "half_year_normal_duration": _sum_duration(
            half_records,
            "half_year_normal_duration",
            "normal_duration",
            "normalDuration",
        ),
        "half_year_total_duration": _sum_duration(
            half_records, "half_year_total_duration", "total_duration", "totalDuration"
        ),
        "normal_run_count": _sum(period_records, "normal_run_count", "normalRunCount"),
        "total_run_count": _sum(period_records, "total_run_count", "totalRunCount"),
        "unattended_duration": _sum_duration(
            period_records, "unattended_duration", "unattendedDuration"
        ),
        "total_run_duration": _sum_duration(
            period_records, "total_run_duration", "totalRunDuration", "duration"
        ),
        "current_month_normal_run_count": _sum(
            month_records,
            "current_month_normal_run_count",
            "normal_run_count",
            "normalRunCount",
        ),
        "current_month_total_run_count": _sum(
            month_records,
            "current_month_total_run_count",
            "total_run_count",
            "totalRunCount",
        ),
        "current_month_normal_duration": _sum_duration(
            month_records,
            "current_month_normal_duration",
            "normal_duration",
            "normalDuration",
        ),
        "current_month_total_duration": _sum_duration(
            month_records,
            "current_month_total_duration",
            "total_duration",
            "totalDuration",
        ),
        "last_15_days_avg_daily_duration": _avg_daily_duration(
            recent_records, windows["last_15_start_date"], windows["last_15_end_date"]
        ),
        "avg_daily_duration": _avg_daily_duration(
            period_records, windows["start_date"], windows["end_date"]
        ),
    }


def fetch_application_metrics(
    client, organization_uuid: str, start_date: str, end_date: str
) -> dict:
    windows = _date_windows(start_date, end_date)
    period_records = _as_records(
        client.get(
            "application_metrics",
            {
                "organization_uuid": organization_uuid,
                "start_date": windows["start_date"],
                "end_date": windows["end_date"],
            },
        )
    )
    month_records = _as_records(
        client.get(
            "application_metrics",
            {
                "organization_uuid": organization_uuid,
                "start_date": windows["month_start_date"],
                "end_date": windows["month_end_date"],
                "window": "current_month",
            },
        )
    )
    half_records = _as_records(
        client.get(
            "application_metrics",
            {
                "organization_uuid": organization_uuid,
                "start_date": windows["half_year_start_date"],
                "end_date": windows["half_year_end_date"],
                "window": "half_year",
            },
        )
    )
    app_ids = {
        str(_pick(record, "app_uuid", "appUuid", "app_id", "appId", "name"))
        for record in period_records
        if _pick(record, "app_uuid", "appUuid", "app_id", "appId", "name")
    }
    durations = [
        _sum_duration(
            [record],
            "top_app_duration_in_period",
            "total_run_duration",
            "duration",
            "runDuration",
        )
        for record in period_records
    ]
    durations = [duration for duration in durations if duration is not None]
    return {
        "current_month_new_apps": _sum(
            month_records, "current_month_new_apps", "new_apps", "newApps"
        ),
        "half_year_new_apps": _sum(
            half_records, "half_year_new_apps", "new_apps", "newApps"
        ),
        "active_apps_in_period": len(app_ids)
        if app_ids
        else _sum(period_records, "active_apps_in_period", "activeApps"),
        "top_app_duration_in_period": max(durations) if durations else None,
    }


def fetch_robot_resource_score(
    client, organization_uuid: str, start_date: str, end_date: str
) -> dict:
    records = _as_records(
        client.get(
            "robot_resource_score",
            {
                "organization_uuid": organization_uuid,
                "start_date": start_date,
                "end_date": end_date,
            },
        )
    )
    record = records[0] if records else {}
    return {
        "robot_resource_scheduling_score": _pick(
            record,
            "robot_resource_scheduling_score",
            "score",
            "robotResourceSchedulingScore",
        )
    }


def fetch_customer_journey(
    client, organization_uuid: str, start_date: str, end_date: str
) -> dict:
    records = _as_records(
        client.get(
            "customer_journey",
            {
                "organization_uuid": organization_uuid,
                "start_date": start_date,
                "end_date": end_date,
            },
        )
    )
    summaries = []
    for record in records:
        summary = _pick(
            record, "customer_journey_content_in_period", "summary", "content", "remark"
        )
        if summary:
            summaries.append(str(summary).strip())
    count = _sum(records, "customer_journey_count_in_period", "count")
    return {
        "customer_journey_count_in_period": count
        if count is not None
        else len(records),
        "customer_journey_content_in_period": "\n".join(summaries)
        if summaries
        else None,
    }


def _call_optional_module(
    module: str, func, *args
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    try:
        return func(*args), None
    except BossAPIError as exc:
        return {field: None for field in MODULE_FIELDS[module]}, {
            "module": module,
            "error_code": exc.code,
            "message": exc.message,
        }
    except Exception as exc:  # noqa: BLE001 - Skill 需隔离非核心模块失败
        return {field: None for field in MODULE_FIELDS[module]}, {
            "module": module,
            "error_code": "BOSS_API_ERROR",
            "message": str(exc),
        }


def fetch_startup_boss_data(
    organization_uuid: str | None = None,
    organization_name: str | None = None,
    customer_short_name: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    stage: str = "startup",
) -> dict:
    """Fetch startup-stage customer data from BOSS APIs."""
    try:
        identifier = _resolve_identifier(
            organization_uuid, organization_name, customer_short_name
        )
    except BossAPIError as exc:
        return error_response(
            exc.code,
            stage,
            {
                "organization_uuid": organization_uuid,
                "organization_name": organization_name,
                "customer_short_name": customer_short_name,
            },
            exc.message,
        )

    windows = _date_windows(start_date, end_date)
    query_context = {
        "organization_uuid": organization_uuid,
        "organization_name": organization_name,
        "customer_short_name": customer_short_name,
        "start_date": windows["start_date"],
        "end_date": windows["end_date"],
        "resolved_identifier_type": identifier["type"],
    }
    try:
        client = BossAPIClient()
        profile = fetch_customer_profile(client, identifier)
    except BossAPIError as exc:
        return error_response(exc.code, stage, query_context, exc.message)
    except Exception as exc:  # noqa: BLE001 - 输出结构化错误
        return error_response("BOSS_API_ERROR", stage, query_context, str(exc))

    resolved_uuid = profile.get("organization_uuid")
    if not resolved_uuid:
        return error_response(
            "BOSS_RESPONSE_SCHEMA_ERROR",
            stage,
            query_context,
            "Customer profile missing organization_uuid.",
        )
    query_context["organization_uuid"] = resolved_uuid
    query_context["organization_name"] = profile.get(
        "organization_name"
    ) or query_context.get("organization_name")
    query_context["customer_short_name"] = profile.get(
        "customer_short_name"
    ) or query_context.get("customer_short_name")

    raw_fields = raw_fields_template()
    raw_fields.update(profile)
    source_trace = {"field_api_map": _trace("customer_profile", profile)}
    success_modules = ["customer_profile"]
    failed_modules: list[dict[str, Any]] = []

    optional_calls = [
        (
            "account_usage",
            fetch_account_usage,
            client,
            resolved_uuid,
            windows["start_date"],
            windows["end_date"],
        ),
        (
            "rpa_runtime_metrics",
            fetch_rpa_runtime_metrics,
            client,
            resolved_uuid,
            windows["start_date"],
            windows["end_date"],
        ),
        (
            "application_metrics",
            fetch_application_metrics,
            client,
            resolved_uuid,
            windows["start_date"],
            windows["end_date"],
        ),
        (
            "robot_resource_score",
            fetch_robot_resource_score,
            client,
            resolved_uuid,
            windows["start_date"],
            windows["end_date"],
        ),
        (
            "customer_journey",
            fetch_customer_journey,
            client,
            resolved_uuid,
            windows["start_date"],
            windows["end_date"],
        ),
    ]
    for module, func, *args in optional_calls:
        fields, error = _call_optional_module(module, func, *args)
        raw_fields.update(fields)
        source_trace["field_api_map"].update(_trace(module, fields))
        if error:
            failed_modules.append(error)
        else:
            success_modules.append(module)

    try:
        normalized_fields = normalize_raw_fields(raw_fields)
    except Exception as exc:  # noqa: BLE001
        return error_response("NORMALIZATION_ERROR", stage, query_context, str(exc))

    derived_metrics = calculate_derived_metrics(normalized_fields)
    data_quality = validate_data_quality(normalized_fields, stage=stage)
    for failure in failed_modules:
        data_quality["warnings"].append(
            f"Module {failure['module']} failed: {failure['message']}"
        )

    output = {
        "skill_name": SKILL_NAME,
        "skill_version": SKILL_VERSION,
        "stage": stage,
        "query_context": query_context,
        "api_call_summary": {
            "success_modules": success_modules,
            "failed_modules": failed_modules,
            "partial_success": bool(failed_modules),
        },
        "customer": {
            "raw_fields": normalized_fields,
            "derived_metrics": derived_metrics,
            "data_quality": data_quality,
            "source_trace": source_trace,
        },
    }
    schema_errors = validate_output_structure(output)
    if schema_errors:
        return error_response(
            "SCHEMA_VALIDATION_ERROR",
            stage,
            query_context,
            {"schema_errors": schema_errors},
        )
    return output
