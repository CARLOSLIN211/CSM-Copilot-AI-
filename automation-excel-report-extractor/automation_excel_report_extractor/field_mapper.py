"""Map normalized workbook rows into renewal/onboarding JSON fields."""

from __future__ import annotations

from typing import Any

from . import metrics
from .schema import METADATA_FIELDS, SOURCE_METADATA, SOURCE_MISSING, new_report, tracked_field_keys
from .workbook_reader import WorkbookData, get_value, normalize_date, normalize_month, round_number, to_number


def build_report(
    workbook: WorkbookData,
    scenario: str,
    metadata_override: dict[str, Any] | None = None,
    *,
    top_n: int | None = None,
    deep_app_duration_threshold_hours: float = 1.0,
) -> dict[str, Any]:
    result = new_report(scenario)
    result["warnings"].extend(workbook.warnings)
    metadata = metadata_override or {}

    enterprise = workbook.first_row("企业汇总数据")
    month_rows = workbook.rows("企业月数据")
    user_month_rows = workbook.rows("用户月数据")
    user_summary_rows = workbook.rows("用户汇总数据")
    app_summary_rows = workbook.rows("应用汇总数据")
    run_rows = workbook.rows("运行明细数据")
    top_rows = workbook.rows("应用TOP数据")

    _extract_base(result, enterprise)
    start_date = result["report_period"]["start_date"]
    end_date = result["report_period"]["end_date"]
    end_month = normalize_month(end_date)
    current_month = metrics.row_for_month(month_rows, end_month)
    month_window = metrics.last_n_months(end_month, 6)

    _populate_common_metrics(
        result,
        enterprise,
        current_month,
        month_rows,
        user_month_rows,
        user_summary_rows,
        app_summary_rows,
        run_rows,
        top_rows,
        month_window,
        end_month,
        start_date,
        end_date,
        top_n,
        deep_app_duration_threshold_hours,
    )
    if scenario == "renewal":
        _populate_renewal(result, enterprise, current_month, month_rows, top_rows, month_window, top_n)
    else:
        _populate_onboarding(result, enterprise, current_month, user_summary_rows, app_summary_rows, run_rows, start_date, end_date, deep_app_duration_threshold_hours)

    _apply_metadata_override(result, metadata)
    _finish_sources(result)
    return result


def _extract_base(result: dict[str, Any], enterprise: dict[str, Any]) -> None:
    _set_field(result, "organization_name", get_value(enterprise, "企业名称"), "excel:企业汇总数据.企业名称")
    _set_period(result, "start_date", normalize_date(get_value(enterprise, "数据范围开始时间")), "excel:企业汇总数据.数据范围开始时间")
    _set_period(result, "end_date", normalize_date(get_value(enterprise, "数据范围结束时间")), "excel:企业汇总数据.数据范围结束时间")


def _populate_common_metrics(
    result: dict[str, Any],
    enterprise: dict[str, Any],
    current_month: dict[str, Any] | None,
    month_rows: list[dict[str, Any]],
    user_month_rows: list[dict[str, Any]],
    user_summary_rows: list[dict[str, Any]],
    app_summary_rows: list[dict[str, Any]],
    run_rows: list[dict[str, Any]],
    top_rows: list[dict[str, Any]],
    month_window: list[str],
    end_month: str | None,
    start_date: str | None,
    end_date: str | None,
    top_n: int | None,
    deep_app_duration_threshold_hours: float,
) -> None:
    _set_number(result, "total_advanced_account_count", get_value(enterprise, "高级账号数量"), "excel:企业汇总数据.高级账号数量")
    _set_extra(result, "total_basic_account_count", round_number(get_value(enterprise, "基础账号数量")), "excel:企业汇总数据.基础账号数量")
    if "total_app_count" in result["extra"]:
        _set_extra(result, "total_app_count", round_number(get_value(enterprise, "总应用数量")), "excel:企业汇总数据.总应用数量")
    _set_extra(result, "running_app_count", round_number(get_value(enterprise, "运行应用数量")), "excel:企业汇总数据.运行应用数量")

    if current_month:
        _set_number(result, "active_advanced_account_count", get_value(current_month, "本月高级账号活跃数"), "excel:企业月数据.本月高级账号活跃数")
        _set_number(result, "active_basic_account_count", get_value(current_month, "本月基础账号活跃数"), "excel:企业月数据.本月基础账号活跃数")
    if result.get("active_advanced_account_count") is None:
        _set_number(result, "active_advanced_account_count", metrics.count_active_users(user_month_rows, end_month, "高级账号"), "derived:用户月数据.高级账号活跃用户数")
    if result.get("active_basic_account_count") is None:
        _set_number(result, "active_basic_account_count", metrics.count_active_users(user_month_rows, end_month, "基础账号"), "derived:用户月数据.基础账号活跃用户数")

    _set_extra(result, "monthly_series", metrics.build_monthly_series(month_rows), "derived:企业月数据.monthly_series")
    _set_extra(result, "user_summary", metrics.summarize_users(user_summary_rows), "derived:用户汇总数据.user_summary")
    _set_extra(result, "app_summary", metrics.summarize_apps(app_summary_rows, deep_app_duration_threshold_hours), "derived:应用汇总数据.app_summary")
    _set_extra(result, "run_detail_summary", metrics.summarize_run_details(run_rows), "derived:运行明细数据.run_detail_summary")

    normal_duration = round_number(get_value(enterprise, "区间正式运行时长（小时）"))
    total_duration = round_number(get_value(enterprise, "区间运行时长（小时）"))
    normal_count = round_number(get_value(enterprise, "区间正式运行次数"))
    total_count = round_number(get_value(enterprise, "区间运行次数"))
    unattended = metrics.unattended_duration_hours(run_rows)
    abnormal_ratio = metrics.abnormal_run_ratio(run_rows)
    non_work_hours = metrics.non_work_formal_duration_hours(run_rows)

    _set_extra(result, "formal_run_ratio", _safe_ratio(normal_duration, total_duration), "derived:区间正式运行时长/区间运行时长")
    _set_extra(result, "unattended_run_ratio", _safe_ratio(unattended, normal_duration), "derived:无人值守时长/区间正式运行时长")
    _set_extra(result, "abnormal_run_ratio", abnormal_ratio, "derived:运行明细数据.异常运行占比")
    _set_number(result, "unattended_duration_hours", unattended, "derived:运行明细数据.无人值守时长")

    score = metrics.robot_resource_scheduling_score(
        unattended,
        normal_duration,
        non_work_hours,
        result.get("active_advanced_account_count"),
        result.get("total_advanced_account_count"),
        abnormal_ratio,
    )
    if score is not None and "robot_resource_scheduling_score" in result:
        _set_field(result, "robot_resource_scheduling_score", score, "derived:robot_resource_scheduling_score")
        result["warnings"].append("robot_resource_scheduling_score 使用 MVP 规则衍生，不是 Excel 原生字段。")


def _populate_renewal(
    result: dict[str, Any],
    enterprise: dict[str, Any],
    current_month: dict[str, Any] | None,
    month_rows: list[dict[str, Any]],
    top_rows: list[dict[str, Any]],
    month_window: list[str],
    top_n: int | None,
) -> None:
    _set_number(result, "current_month_non_debug_duration_hours", get_value(enterprise, "区间正式运行时长（小时）"), "excel:企业汇总数据.区间正式运行时长（小时）")
    _set_number(result, "normal_run_count", get_value(enterprise, "区间正式运行次数"), "excel:企业汇总数据.区间正式运行次数")
    _set_number(result, "total_run_count", get_value(enterprise, "区间运行次数"), "excel:企业汇总数据.区间运行次数")
    _set_number(result, "total_duration_hours", get_value(enterprise, "区间运行时长（小时）"), "excel:企业汇总数据.区间运行时长（小时）")
    _set_number(result, "current_month_new_app_count", get_value(enterprise, "区间新增应用数量"), "excel:企业汇总数据.区间新增应用数量")

    half_year_normal = metrics.sum_months(month_rows, "统计月份", "本月正式运行时长（小时）", month_window)
    half_year_total = metrics.sum_months(month_rows, "统计月份", "本月运行时长（小时）", month_window)
    half_year_new = metrics.sum_months(month_rows, "统计月份", "本月新增应用数量", month_window)
    _set_number(result, "half_year_normal_duration_hours", half_year_normal, "derived:企业月数据.本月正式运行时长近6月求和")
    _set_number(result, "half_year_total_duration_hours", half_year_total, "derived:企业月数据.本月运行时长近6月求和")
    _set_number(result, "half_year_new_app_count", half_year_new, "derived:企业月数据.本月新增应用数量近6月求和")

    if current_month:
        _set_number(result, "current_active_app_count", get_value(current_month, "本月活跃应用数量"), "excel:企业月数据.本月活跃应用数量")
    if result.get("current_active_app_count") is None:
        _set_number(result, "current_active_app_count", get_value(enterprise, "运行应用数量"), "excel:企业汇总数据.运行应用数量")

    top_duration, top_apps = metrics.period_top_apps(top_rows, top_n)
    _set_number(result, "period_top_app_duration_hours", top_duration, "derived:应用TOP数据.前1月运行时长求和")
    _set_extra(result, "period_top_apps", top_apps, "derived:应用TOP数据.period_top_apps")


def _populate_onboarding(
    result: dict[str, Any],
    enterprise: dict[str, Any],
    current_month: dict[str, Any] | None,
    user_summary_rows: list[dict[str, Any]],
    app_summary_rows: list[dict[str, Any]],
    run_rows: list[dict[str, Any]],
    start_date: str | None,
    end_date: str | None,
    deep_app_duration_threshold_hours: float,
) -> None:
    _set_number(result, "activated_advanced_account_count", metrics.count_activated_advanced_users(user_summary_rows), "derived:用户汇总数据.非删除高级账号数")
    if current_month:
        _set_number(result, "active_app_count", get_value(current_month, "本月活跃应用数量"), "excel:企业月数据.本月活跃应用数量")
    _set_number(result, "deep_app_count", metrics.count_deep_apps(app_summary_rows, deep_app_duration_threshold_hours), "derived:应用汇总数据.深度应用数")
    _set_number(result, "total_app_count", get_value(enterprise, "总应用数量"), "excel:企业汇总数据.总应用数量")
    _set_number(result, "current_month_normal_run_count", get_value(enterprise, "区间正式运行次数"), "excel:企业汇总数据.区间正式运行次数")
    _set_number(result, "current_month_total_run_count", get_value(enterprise, "区间运行次数"), "excel:企业汇总数据.区间运行次数")
    _set_number(result, "current_month_normal_duration_hours", get_value(enterprise, "区间正式运行时长（小时）"), "excel:企业汇总数据.区间正式运行时长（小时）")
    _set_number(result, "current_month_total_duration_hours", get_value(enterprise, "区间运行时长（小时）"), "excel:企业汇总数据.区间运行时长（小时）")
    _set_number(result, "last_15_days_avg_duration_hours", metrics.last_15_days_avg_duration_hours(run_rows, end_date), "derived:运行明细数据.最近15日日均运行时长")
    _set_number(result, "daily_avg_duration_hours", metrics.daily_avg_duration_hours(result.get("current_month_total_duration_hours"), start_date, end_date), "derived:区间运行时长/报告周期天数")
    _set_extra(result, "active_account_ratio", _safe_ratio(result.get("active_advanced_account_count"), result.get("total_advanced_account_count")), "derived:活跃高级账号数/总高级账号数")
    _set_extra(result, "active_app_ratio", _safe_ratio(result.get("active_app_count"), result.get("total_app_count")), "derived:活跃应用数/总应用数")
    _set_extra(result, "deep_app_ratio", _safe_ratio(result.get("deep_app_count"), result.get("total_app_count")), "derived:深度应用数/总应用数")


def _apply_metadata_override(result: dict[str, Any], metadata: dict[str, Any]) -> None:
    for key in METADATA_FIELDS:
        if key in result and result.get(key) is None and key in metadata:
            _set_field(result, key, _normalize_metadata_value(key, metadata[key]), SOURCE_METADATA)
    period = metadata.get("report_period") if isinstance(metadata.get("report_period"), dict) else {}
    for key in ("start_date", "end_date"):
        flat_key = f"report_period.{key}"
        if result["report_period"].get(key) is None:
            value = period.get(key, metadata.get(flat_key))
            _set_period(result, key, normalize_date(value), SOURCE_METADATA)


def _finish_sources(result: dict[str, Any]) -> None:
    for key in tracked_field_keys(result):
        if key in result["field_sources"]:
            continue
        value = _value_for_source_key(result, key)
        result["field_sources"][key] = SOURCE_MISSING if _is_missing(value) else "derived"
        if _is_missing(value):
            result["warnings"].append(f"{key} 缺失，已返回 null。")


def _set_number(result: dict[str, Any], key: str, value: Any, source: str) -> None:
    _set_field(result, key, round_number(value), source)


def _set_field(result: dict[str, Any], key: str, value: Any, source: str) -> None:
    if value is None or key not in result:
        return
    result[key] = value
    result["field_sources"][key] = source


def _set_period(result: dict[str, Any], key: str, value: Any, source: str) -> None:
    if value is None:
        return
    result["report_period"][key] = value
    result["field_sources"][f"report_period.{key}"] = source


def _set_extra(result: dict[str, Any], key: str, value: Any, source: str) -> None:
    if value is None or key not in result.get("extra", {}):
        return
    result["extra"][key] = value
    result["field_sources"][f"extra.{key}"] = source


def _safe_ratio(numerator: Any, denominator: Any) -> float | None:
    top = to_number(numerator)
    bottom = to_number(denominator)
    if top is None or not bottom:
        return None
    return round(float(top) / float(bottom), 4)


def _normalize_metadata_value(key: str, value: Any) -> Any:
    if key.endswith("_date"):
        return normalize_date(value)
    if key.endswith("_amount") or key == "renewal_amount":
        return round_number(value)
    if key.endswith("_count") or key == "days_to_expire":
        number = round_number(value)
        return int(number) if isinstance(number, (int, float)) else value
    return value


def _value_for_source_key(result: dict[str, Any], key: str) -> Any:
    if key.startswith("report_period."):
        return result["report_period"].get(key.split(".", 1)[1])
    if key.startswith("extra."):
        return result["extra"].get(key.split(".", 1)[1])
    return result.get(key)


def _is_missing(value: Any) -> bool:
    return value is None or value == [] or value == {}
