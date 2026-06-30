"""Derived metric calculations for Excel report extraction."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta
from typing import Any

from .workbook_reader import get_value, normalize_month, round_number, to_number


def last_n_months(end_month: str | None, count: int) -> list[str]:
    if not end_month:
        return []
    year, month = (int(part) for part in end_month.split("-"))
    months: list[str] = []
    for _ in range(count):
        months.append(f"{year:04d}-{month:02d}")
        month -= 1
        if month == 0:
            year -= 1
            month = 12
    return list(reversed(months))


def row_for_month(rows: list[dict[str, Any]], month: str | None) -> dict[str, Any] | None:
    if not month:
        return None
    for row in rows:
        if normalize_month(get_value(row, "统计月份", "统计日期", "统计周")) == month:
            return row
    return None


def sum_months(rows: list[dict[str, Any]], month_column: str, value_column: str, months: list[str]) -> float | int | None:
    month_set = set(months)
    found = False
    total = 0.0
    for row in rows:
        if normalize_month(row.get(month_column)) in month_set:
            value = to_number(row.get(value_column))
            if value is not None:
                total += float(value)
                found = True
    return round_number(total) if found else None


def build_monthly_series(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    series: list[dict[str, Any]] = []
    for row in rows:
        month = normalize_month(row.get("统计月份"))
        if not month:
            continue
        series.append(
            {
                "month": month,
                "active_advanced_account_count": to_number(row.get("本月高级账号活跃数")),
                "active_basic_account_count": to_number(row.get("本月基础账号活跃数")),
                "new_app_count": to_number(row.get("本月新增应用数量")),
                "active_app_count": to_number(row.get("本月活跃应用数量")),
                "normal_duration_hours": to_number(row.get("本月正式运行时长（小时）")),
                "total_duration_hours": to_number(row.get("本月运行时长（小时）")),
                "normal_run_count": to_number(row.get("本月正式运行次数")),
                "total_run_count": to_number(row.get("本月运行次数")),
            }
        )
    return sorted(series, key=lambda item: item["month"])


def count_active_users(rows: list[dict[str, Any]], month: str | None, account_type: str) -> int | None:
    users: set[str] = set()
    for row in rows:
        if month and normalize_month(row.get("统计月份")) != month:
            continue
        if row.get("账号类型") != account_type or row.get("本月是否活跃") != "是":
            continue
        user = row.get("用户uuid") or row.get("用户账号") or row.get("用户名称")
        if user:
            users.add(str(user))
    return len(users) if users else None


def count_activated_advanced_users(rows: list[dict[str, Any]]) -> int | None:
    users: set[str] = set()
    for row in rows:
        if row.get("账号类型") != "高级账号":
            continue
        if row.get("用户状态") == "删除":
            continue
        user = row.get("用户uuid") or row.get("用户账号") or row.get("用户名称")
        if user:
            users.add(str(user))
    return len(users) if users else None


def count_deep_apps(rows: list[dict[str, Any]], threshold_hours: float = 1.0) -> int | None:
    count = 0
    found = False
    for row in rows:
        duration = to_number(row.get("区间正式运行时长（小时）"))
        if duration is None:
            continue
        found = True
        if float(duration) >= threshold_hours:
            count += 1
    return count if found else None


def summarize_users(rows: list[dict[str, Any]]) -> dict[str, Any]:
    account_types = Counter(str(row.get("账号类型")) for row in rows if row.get("账号类型"))
    active_by_type = Counter(str(row.get("账号类型")) for row in rows if row.get("账号类型") and row.get("区间是否活跃") == "是")
    return {
        "row_count": len(rows),
        "account_type_counts": dict(account_types),
        "active_account_type_counts": dict(active_by_type),
    }


def summarize_apps(rows: list[dict[str, Any]], threshold_hours: float = 1.0) -> dict[str, Any]:
    active = sum(1 for row in rows if row.get("区间是否活跃") == "是")
    deep = count_deep_apps(rows, threshold_hours)
    return {"row_count": len(rows), "active_app_rows": active, "deep_app_count": deep}


def summarize_run_details(rows: list[dict[str, Any]]) -> dict[str, Any]:
    run_modes = Counter(str(row.get("运行方式")) for row in rows if row.get("运行方式"))
    launch_modes = Counter(str(row.get("启动方式")) for row in rows if row.get("启动方式"))
    statuses = Counter(str(row.get("运行状态")) for row in rows if row.get("运行状态"))
    return {
        "row_count": len(rows),
        "run_mode_counts": dict(run_modes),
        "launch_mode_counts": dict(launch_modes),
        "status_counts": dict(statuses),
    }


def unattended_duration_hours(rows: list[dict[str, Any]]) -> float | int | None:
    total = 0.0
    found = False
    for row in rows:
        if row.get("运行方式") == "正式" and row.get("启动方式") == "计划":
            duration = to_number(row.get("运行时长（小时）"))
            if duration is not None:
                total += float(duration)
                found = True
    return round_number(total) if found else None


def abnormal_run_ratio(rows: list[dict[str, Any]]) -> float | None:
    if not rows:
        return None
    abnormal = 0
    for row in rows:
        status = str(row.get("运行状态") or "")
        if "异常" in status or ("成功" not in status and status):
            abnormal += 1
    return round(float(abnormal) / len(rows), 4)


def non_work_formal_duration_hours(rows: list[dict[str, Any]]) -> float | int | None:
    total = 0.0
    found = False
    for row in rows:
        if row.get("运行方式") != "正式":
            continue
        start = parse_datetime(row.get("运行开始时间"))
        duration = to_number(row.get("运行时长（小时）"))
        if not start or duration is None:
            continue
        if start.weekday() >= 5 or start.hour < 9 or start.hour >= 18:
            total += float(duration)
            found = True
    return round_number(total) if found else None


def last_15_days_avg_duration_hours(rows: list[dict[str, Any]], end_date: str | None) -> float | int | None:
    if not end_date:
        return None
    end = datetime.strptime(end_date, "%Y-%m-%d").date()
    start = end - timedelta(days=14)
    total = 0.0
    found = False
    for row in rows:
        started_at = parse_datetime(row.get("运行开始时间"))
        if not started_at or not (start <= started_at.date() <= end):
            continue
        duration = to_number(row.get("运行时长（小时）"))
        if duration is not None:
            total += float(duration)
            found = True
    return round_number(total / 15) if found else None


def daily_avg_duration_hours(total_duration_hours: Any, start_date: str | None, end_date: str | None) -> float | int | None:
    total = to_number(total_duration_hours)
    if total is None or not start_date or not end_date:
        return None
    start = datetime.strptime(start_date, "%Y-%m-%d").date()
    end = datetime.strptime(end_date, "%Y-%m-%d").date()
    days = (end - start).days + 1
    if days <= 0:
        return None
    return round_number(float(total) / days)


def period_top_apps(rows: list[dict[str, Any]], top_n: int | None = None) -> tuple[float | int | None, list[dict[str, Any]]]:
    records: list[dict[str, Any]] = []
    selected = rows[:top_n] if top_n else rows
    total = 0.0
    found = False
    for row in selected:
        duration = to_number(row.get("前1月运行时长（小时）"))
        if duration is None:
            continue
        found = True
        total += float(duration)
        records.append(
            {
                "app_uuid": row.get("应用uuid"),
                "app_name": row.get("应用名称"),
                "owner_account": row.get("拥有者账号"),
                "duration_hours": round_number(duration),
            }
        )
    return (round_number(total) if found else None, records)


def robot_resource_scheduling_score(
    unattended_hours: Any,
    formal_duration_hours: Any,
    non_work_hours: Any,
    active_advanced_accounts: Any,
    total_advanced_accounts: Any,
    abnormal_ratio: Any,
) -> float | None:
    formal = to_number(formal_duration_hours)
    if not formal:
        return None
    unattended_ratio = min(float(to_number(unattended_hours) or 0) / float(formal), 1)
    non_work_ratio = min(float(to_number(non_work_hours) or 0) / float(formal), 1)
    total_accounts = to_number(total_advanced_accounts)
    active_accounts = to_number(active_advanced_accounts)
    account_coverage = min(float(active_accounts or 0) / float(total_accounts), 1) if total_accounts else 0
    abnormal = min(float(to_number(abnormal_ratio) or 0), 1)
    return round(unattended_ratio * 40 + non_work_ratio * 25 + account_coverage * 20 + (1 - abnormal) * 15, 2)


def parse_datetime(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    text = str(value).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S", "%Y-%m-%d", "%Y%m%d"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None
