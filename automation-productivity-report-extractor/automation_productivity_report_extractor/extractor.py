"""Extract standardized JSON from Yingdao automation productivity report HTML."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from copy import deepcopy
from datetime import datetime
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from .plotly_parser import parse_report_scripts
from .schema import (
    EXTRA_FIELDS,
    MAIN_FIELDS,
    METADATA_ONLY_FIELDS,
    RENEWAL_PHASE_FIELD_LABELS,
    SOURCE_DERIVED,
    SOURCE_HTML,
    SOURCE_METADATA,
    SOURCE_MISSING,
    STARTUP_PHASE_FIELD_LABELS,
    new_report,
    source_keys,
)


class _VisibleTextParser(HTMLParser):
    """Collect visible text while ignoring script, style, SVG, and canvas output."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._ignored_depth = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in {"script", "style", "svg", "canvas", "template", "noscript"}:
            self._ignored_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style", "svg", "canvas", "template", "noscript"} and self._ignored_depth:
            self._ignored_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._ignored_depth:
            return
        value = re.sub(r"\s+", " ", unescape(data)).strip()
        if value:
            self.parts.append(value)


def extract_report(html_content: str, metadata_override: dict | None = None) -> dict:
    """Extract the standard report JSON from HTML content."""
    metadata = metadata_override or {}
    result = new_report()
    warnings = result["warnings"]
    visible_text = _visible_text(html_content)
    scripts = parse_report_scripts(html_content, warnings)
    variables = scripts["variables"]
    plots = scripts["plots"]

    _extract_customer_header(visible_text, result)
    _extract_roi_cards(html_content, result)
    _extract_visible_cards(html_content, visible_text, result)
    _extract_js_derived_fields(variables, plots, result)
    _extract_runtime_structures(variables, result)
    _derive_missing_fields(result)
    _apply_metadata_override(result, metadata)
    _finish_sources_and_warnings(result)
    _build_phase_payloads(result)
    return result


def extract_report_from_file(html_path: str, metadata_override: dict | None = None) -> dict:
    """Read an HTML report file and return the standardized extraction dict."""
    return extract_report(Path(html_path).read_text(encoding="utf-8", errors="replace"), metadata_override)


def _visible_text(html: str) -> str:
    parser = _VisibleTextParser()
    parser.feed(html)
    parser.close()
    return "\n".join(parser.parts)


def _extract_customer_header(text: str, result: dict[str, Any]) -> None:
    match = re.search(
        r"客户(?:名称)?\s*[:：]\s*(?P<name>[^|\n]+?)\s*\|\s*周期\s*[:：]\s*"
        r"(?P<start>\d{4}[-/.年]\d{1,2}[-/.月]\d{1,2}日?)\s*(?:至|到|~|～|-)\s*"
        r"(?P<end>\d{4}[-/.年]\d{1,2}[-/.月]\d{1,2}日?)",
        text,
    )
    if not match:
        match = re.search(r"客户(?:名称)?\s*[:：]\s*(?P<name>[^\n|]{2,80})", text)
    if match and match.groupdict().get("name"):
        _set_field(result, "organization_name", match.group("name").strip(), SOURCE_HTML)
        if match.groupdict().get("start"):
            _set_period(result, "start_date", _normalize_date(match.group("start")), SOURCE_HTML)
        if match.groupdict().get("end"):
            _set_period(result, "end_date", _normalize_date(match.group("end")), SOURCE_HTML)


def _extract_roi_cards(html: str, result: dict[str, Any]) -> None:
    formal = _data_period_after_label(html, "正式运行时长")
    if formal is not None:
        _set_field(result, "current_month_normal_duration_hours", formal, SOURCE_HTML)
        _set_field(result, "current_month_non_debug_duration_hours", formal, SOURCE_HTML)
    total_match = re.search(r"总运行时长\s*[:：].{0,240}?data-period=[\"']([^\"']+)[\"']", html, re.DOTALL)
    total = _to_number(total_match.group(1)) if total_match else _data_period_after_label(html, "总运行时长", start_after="正式运行时长")
    if total is not None:
        _set_field(result, "total_duration_hours", total, SOURCE_HTML)


def _extract_visible_cards(html: str, text: str, result: dict[str, Any]) -> None:
    card_map = {
        "总应用数量": ("extra", "total_app_count"),
        "本期活跃应用数量": ("field", "current_active_app_count"),
        "本期新增应用数量": ("field", "current_month_new_app_count"),
        "人机比": ("extra", "human_machine_ratio"),
        "正式运行占比": ("extra", "formal_run_ratio"),
        "成熟度等级": ("extra", "maturity_level"),
    }
    for label, (target, key) in card_map.items():
        value = _value_after_label(html, text, label)
        if value is None:
            continue
        if target == "extra":
            _set_extra(result, key, value, SOURCE_HTML)
        else:
            _set_field(result, key, value, SOURCE_HTML)


def _extract_js_derived_fields(variables: dict[str, Any], plots: dict[str, Any], result: dict[str, Any]) -> None:
    end_month = _report_end_month(result)
    duration_series = _monthly_series(variables.get("fig_mon_dur"), value_names=("正式", "调试", "其他"))
    if duration_series:
        result["extra"]["monthly_duration_series"] = duration_series
        six_months = set(_last_n_months(end_month, 6)) if end_month else {row["month"] for row in duration_series[-6:]}
        normal = sum(row["normal_duration_hours"] or 0 for row in duration_series if row["month"] in six_months)
        total = sum(row["total_duration_hours"] or 0 for row in duration_series if row["month"] in six_months)
        _set_field(result, "half_year_normal_duration_hours", _round_number(normal), SOURCE_DERIVED)
        _set_field(result, "half_year_total_duration_hours", _round_number(total), SOURCE_DERIVED)
        if result["current_month_non_debug_duration_hours"] is None and end_month:
            month_row = next((row for row in duration_series if row["month"] == end_month), None)
            if month_row:
                _set_field(result, "current_month_non_debug_duration_hours", month_row["normal_duration_hours"], SOURCE_DERIVED)
        if result["total_duration_hours"] is None and end_month:
            month_row = next((row for row in duration_series if row["month"] == end_month), None)
            if month_row:
                _set_field(result, "total_duration_hours", month_row["total_duration_hours"], SOURCE_DERIVED)

    count_series = _monthly_series(variables.get("fig_mon_count"), value_names=("正式运行", "调试", "其他"))
    if count_series:
        result["extra"]["monthly_run_count_series"] = count_series
        month_row = next((row for row in count_series if row["month"] == end_month), count_series[-1] if count_series else None)
        if month_row:
            _set_field(result, "normal_run_count", _int_or_float(month_row["normal_duration_hours"]), SOURCE_DERIVED)
            _set_field(result, "total_run_count", _int_or_float(month_row["total_duration_hours"]), SOURCE_DERIVED)

    daily_series = _daily_duration_series(variables.get("fig_trend"))
    if daily_series:
        _set_extra(result, "daily_duration_series", daily_series, SOURCE_DERIVED)
        total = sum(row["total_duration_hours"] or 0 for row in daily_series)
        _set_field(result, "daily_average_duration_hours", _round_number(total / len(daily_series)), SOURCE_DERIVED)
        last_15 = daily_series[-15:]
        if last_15:
            last_15_total = sum(row["total_duration_hours"] or 0 for row in last_15)
            _set_field(result, "average_duration_last_15_days_hours", _round_number(last_15_total / len(last_15)), SOURCE_DERIVED)

    top_apps = _period_top_apps(plots.get("period_top_chart"))
    if top_apps:
        result["extra"]["period_top_apps"] = top_apps
        _set_field(result, "period_top_app_duration_hours", _round_number(sum(item["duration_hours"] for item in top_apps)), SOURCE_DERIVED)

    half_year_new = _half_year_new_apps(plots.get("inc_chart"), end_month)
    if half_year_new is not None:
        _set_field(result, "half_year_new_app_count", _int_or_float(half_year_new), SOURCE_DERIVED)


def _extract_runtime_structures(variables: dict[str, Any], result: dict[str, Any]) -> None:
    detail_pie = variables.get("detailPieData")
    if isinstance(detail_pie, dict):
        values = detail_pie.get("Unattended", {}).get("values")
        if isinstance(values, list):
            _set_field(result, "unattended_duration_hours", _round_number(sum(_to_number(v) or 0 for v in values)), SOURCE_HTML)

    gantt_data = variables.get("ganttData") if isinstance(variables.get("ganttData"), list) else []
    if gantt_data:
        result["extra"]["gantt_summary"] = _summarize_gantt(gantt_data)
        if result["unattended_duration_hours"] is None:
            unattended = _duration_from_gantt(gantt_data, category="Unattended")
            if unattended is not None:
                _set_field(result, "unattended_duration_hours", _round_number(unattended), SOURCE_DERIVED)
        users = _unique_users(gantt_data)
        if users:
            _set_field(result, "active_advanced_account_count", len(users), SOURCE_DERIVED)
            result["warnings"].append("active_advanced_account_count 来自周期内有运行记录的唯一 User 数，不严格等同于已购高级账号数。")

    box_data = variables.get("boxData") if isinstance(variables.get("boxData"), list) else []
    if box_data:
        result["extra"]["box_summary"] = _summarize_box(box_data)
        users = _unique_users(box_data)
        if users and result["active_advanced_account_count"] is None:
            _set_field(result, "active_advanced_account_count", len(users), SOURCE_DERIVED)
            result["warnings"].append("active_advanced_account_count 来自 boxData 中有运行记录的唯一 User 数，不严格等同于已购高级账号数。")

    score = _robot_resource_scheduling_score(result)
    if score is not None:
        _set_field(result, "robot_resource_scheduling_score", score, SOURCE_DERIVED)
        result["warnings"].append(
            "robot_resource_scheduling_score 使用 MVP 规则衍生：无人值守时长占比40、非工作时间运行占比25、"
            "活跃账号覆盖度20、异常运行占比反向15。"
        )


def _derive_missing_fields(result: dict[str, Any]) -> None:
    if result["customer_short_name"] is None and result["organization_name"]:
        short_name = re.sub(r"(有限公司|股份有限公司|控股有限公司|集团|公司)$", "", result["organization_name"]).strip()
        _set_field(result, "customer_short_name", short_name or result["organization_name"], SOURCE_DERIVED)
    total_apps = result["extra"].get("total_app_count")
    human_machine_ratio = result["extra"].get("human_machine_ratio")
    if result["total_advanced_account_count"] is None and total_apps and human_machine_ratio:
        if human_machine_ratio:
            _set_field(result, "total_advanced_account_count", round(total_apps / human_machine_ratio), SOURCE_DERIVED)


def _apply_metadata_override(result: dict[str, Any], metadata: dict[str, Any]) -> None:
    for key in MAIN_FIELDS:
        if result.get(key) is None and key in metadata:
            _set_field(result, key, _normalize_metadata_value(key, metadata[key]), SOURCE_METADATA)
    if result["customer_short_name"] is None and metadata.get("customer_short_name"):
        _set_field(result, "customer_short_name", str(metadata["customer_short_name"]), SOURCE_METADATA)
    period = metadata.get("report_period") if isinstance(metadata.get("report_period"), dict) else {}
    for key in ("start_date", "end_date"):
        flat_key = f"report_period.{key}"
        if result["report_period"].get(key) is None:
            value = period.get(key, metadata.get(flat_key))
            if value is not None:
                _set_period(result, key, _normalize_date(str(value)), SOURCE_METADATA)
    for key in EXTRA_FIELDS:
        if result["extra"].get(key) in (None, [], {}) and key in metadata:
            _set_extra(result, key, deepcopy(metadata[key]), SOURCE_METADATA)


def _finish_sources_and_warnings(result: dict[str, Any]) -> None:
    for key in source_keys():
        result["field_sources"].setdefault(key, SOURCE_MISSING)
        value = _get_source_value(result, key)
        if value is None and result["field_sources"][key] == SOURCE_MISSING:
            result["warnings"].append(f"{key} 缺失，已返回 null。")
    for key in EXTRA_FIELDS:
        result["extra_field_sources"].setdefault(key, SOURCE_MISSING if result["extra"].get(key) in (None, [], {}) else SOURCE_DERIVED)
    # Contract and CSM fields should not be invented from report titles or filenames.
    for key in METADATA_ONLY_FIELDS:
        if result.get(key) is None and key in result["field_sources"]:
            result["field_sources"][key] = SOURCE_MISSING


def _set_field(result: dict[str, Any], key: str, value: Any, source: str) -> None:
    if value is None:
        return
    result[key] = value
    result["field_sources"][key] = source


def _set_extra(result: dict[str, Any], key: str, value: Any, source: str) -> None:
    if value is None:
        return
    result["extra"][key] = value
    result["extra_field_sources"][key] = source


def _set_period(result: dict[str, Any], key: str, value: Any, source: str) -> None:
    if value is None:
        return
    result["report_period"][key] = value
    result["field_sources"][f"report_period.{key}"] = source


def _get_source_value(result: dict[str, Any], key: str) -> Any:
    if key.startswith("report_period."):
        return result["report_period"].get(key.split(".", 1)[1])
    return result.get(key)


def _data_period_after_label(html: str, label: str, start_after: str | None = None) -> float | int | None:
    start = html.find(start_after or label)
    if start == -1:
        return None
    if start_after:
        start = html.find(label, start)
        if start == -1:
            return None
    segment = html[start:start + 1400]
    match = re.search(r"data-period=[\"']([^\"']+)[\"']", segment)
    return _to_number(match.group(1)) if match else None


def _value_after_label(html: str, text: str, label: str) -> Any:
    start = html.find(label)
    if start != -1:
        segment = html[start:start + 600]
        inline = re.search(rf"{re.escape(label)}\s*[：:]\s*(?P<value>L?\d[\d,.]*%?|[A-Za-z一二三四五六七八九十]+)", _strip_tags(segment))
        if inline:
            return _parse_card_value(inline.group("value"))
        match = re.search(r"<p[^>]*>(?P<value>.*?)</p>", segment, re.DOTALL | re.IGNORECASE)
        if match:
            value_text = _strip_tags(match.group("value"))
            return _parse_card_value(value_text)
    text_match = re.search(rf"{re.escape(label)}\s*[：:]?\s*(L?\d[\d,.]*%?|[A-Za-z一二三四五六七八九十.L]\w*)", text)
    if text_match:
        return _parse_card_value(text_match.group(1))
    return None


def _parse_card_value(value: str) -> Any:
    value = re.sub(r"\s+", " ", unescape(value)).strip()
    if re.fullmatch(r"L\d+", value, re.IGNORECASE):
        return value.upper()
    number = _to_number(value)
    return number if number is not None else value


def _strip_tags(value: str) -> str:
    return re.sub(r"<[^>]+>", "", value)


def _monthly_series(fig: Any, value_names: tuple[str, ...]) -> list[dict[str, Any]]:
    if not isinstance(fig, dict) or not isinstance(fig.get("data"), list):
        return []
    rows: dict[str, dict[str, Any]] = {}
    for trace in fig["data"]:
        if not isinstance(trace, dict):
            continue
        name = str(trace.get("name", ""))
        xs = trace.get("x") if isinstance(trace.get("x"), list) else []
        ys = trace.get("y") if isinstance(trace.get("y"), list) else []
        for month, value in zip(xs, ys):
            if not re.fullmatch(r"\d{4}-\d{2}", str(month)):
                continue
            row = rows.setdefault(str(month), {"month": str(month), "normal_duration_hours": 0, "other_duration_hours": 0, "total_duration_hours": 0})
            amount = _to_number(value) or 0
            if any(token in name for token in value_names[:1]):
                row["normal_duration_hours"] += amount
            else:
                row["other_duration_hours"] += amount
            row["total_duration_hours"] += amount
    return [
        {
            "month": key,
            "normal_duration_hours": _round_number(row["normal_duration_hours"]),
            "other_duration_hours": _round_number(row["other_duration_hours"]),
            "total_duration_hours": _round_number(row["total_duration_hours"]),
        }
        for key, row in sorted(rows.items())
    ]


def _daily_duration_series(fig: Any) -> list[dict[str, Any]]:
    if not isinstance(fig, dict) or not isinstance(fig.get("data"), list):
        return []
    rows: dict[str, dict[str, Any]] = {}
    for trace in fig["data"]:
        if not isinstance(trace, dict):
            continue
        name = str(trace.get("name", ""))
        xs = trace.get("x") if isinstance(trace.get("x"), list) else []
        ys = trace.get("y") if isinstance(trace.get("y"), list) else []
        for date_value, value in zip(xs, ys):
            date = str(date_value)
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
                continue
            row = rows.setdefault(date, {"date": date, "normal_duration_hours": 0, "other_duration_hours": 0, "total_duration_hours": 0})
            amount = _to_number(value) or 0
            if "正式" in name:
                row["normal_duration_hours"] += amount
            else:
                row["other_duration_hours"] += amount
            row["total_duration_hours"] += amount
    return [
        {
            "date": key,
            "normal_duration_hours": _round_number(row["normal_duration_hours"]),
            "other_duration_hours": _round_number(row["other_duration_hours"]),
            "total_duration_hours": _round_number(row["total_duration_hours"]),
        }
        for key, row in sorted(rows.items())
    ]


def _period_top_apps(plot: Any) -> list[dict[str, Any]]:
    if not isinstance(plot, dict) or not isinstance(plot.get("data"), list):
        return []
    apps: list[dict[str, Any]] = []
    for trace in plot["data"]:
        if not isinstance(trace, dict):
            continue
        xs = trace.get("x") if isinstance(trace.get("x"), list) else []
        ys = trace.get("y") if isinstance(trace.get("y"), list) else []
        owner = trace.get("name")
        for index, value in enumerate(xs):
            duration = _to_number(value)
            if duration is None:
                continue
            app_name = str(ys[index]) if index < len(ys) else None
            apps.append({"app_name": app_name, "owner": owner, "duration_hours": _round_number(duration)})
    return apps


def _half_year_new_apps(plot: Any, end_month: str | None) -> float | int | None:
    if not isinstance(plot, dict) or not isinstance(plot.get("data"), list) or not end_month:
        return None
    months = set(_last_n_months(end_month, 6))
    total = 0
    found = False
    for trace in plot["data"]:
        xs = trace.get("x") if isinstance(trace, dict) and isinstance(trace.get("x"), list) else []
        ys = trace.get("y") if isinstance(trace, dict) and isinstance(trace.get("y"), list) else []
        for x_value, y_value in zip(xs, ys):
            month = str(x_value)[:7]
            if month in months:
                amount = _to_number(y_value)
                if amount is not None:
                    total += amount
                    found = True
    return _round_number(total) if found else None


def _summarize_gantt(records: list[dict[str, Any]]) -> dict[str, Any]:
    category_hours: Counter[str] = Counter()
    non_work_hours = 0.0
    for record in records:
        duration = _record_duration_hours(record)
        if duration is None:
            continue
        category_hours[str(record.get("Category", "未知"))] += duration
        if _is_non_work_start(record.get("Start")):
            non_work_hours += duration
    return {
        "record_count": len(records),
        "unique_user_count": len(_unique_users(records)),
        "unique_app_count": len({record.get("App") for record in records if record.get("App")}),
        "category_duration_hours": {key: _round_number(value) for key, value in category_hours.items()},
        "non_work_duration_hours": _round_number(non_work_hours),
    }


def _summarize_box(records: list[dict[str, Any]]) -> dict[str, Any]:
    statuses = Counter(str(record.get("Status", "未知")) for record in records)
    categories = Counter(str(record.get("Category", "未知")) for record in records)
    abnormal = sum(1 for record in records if record.get("IsAbnormal") or str(record.get("Status", "")).startswith("异常"))
    return {
        "record_count": len(records),
        "unique_user_count": len(_unique_users(records)),
        "status_counts": dict(statuses),
        "category_counts": dict(categories),
        "abnormal_count": abnormal,
        "abnormal_ratio": round(abnormal / len(records), 4) if records else None,
    }


def _robot_resource_scheduling_score(result: dict[str, Any]) -> float | None:
    total_duration = result.get("total_duration_hours")
    unattended = result.get("unattended_duration_hours")
    gantt_summary = result["extra"].get("gantt_summary") or {}
    box_summary = result["extra"].get("box_summary") or {}
    if not any([total_duration, unattended, gantt_summary, box_summary]):
        return None
    unattended_ratio = min((unattended or 0) / total_duration, 1) if total_duration else 0
    gantt_total = sum((gantt_summary.get("category_duration_hours") or {}).values())
    non_work_ratio = min((gantt_summary.get("non_work_duration_hours") or 0) / gantt_total, 1) if gantt_total else 0
    total_accounts = result.get("total_advanced_account_count")
    active_accounts = result.get("active_advanced_account_count")
    if total_accounts and active_accounts:
        coverage = min(active_accounts / total_accounts, 1)
    else:
        coverage = min((active_accounts or 0) / 10, 1)
    abnormal_ratio = box_summary.get("abnormal_ratio") or 0
    score = unattended_ratio * 40 + non_work_ratio * 25 + coverage * 20 + (1 - min(abnormal_ratio, 1)) * 15
    return round(score, 2)


def _duration_from_gantt(records: list[dict[str, Any]], category: str) -> float | None:
    total = 0.0
    found = False
    for record in records:
        if record.get("Category") != category:
            continue
        duration = _record_duration_hours(record)
        if duration is not None:
            total += duration
            found = True
    return total if found else None


def _record_duration_hours(record: dict[str, Any]) -> float | None:
    start = _parse_datetime(record.get("Start"))
    end = _parse_datetime(record.get("End"))
    if not start or not end:
        return None
    return max((end - start).total_seconds() / 3600, 0)


def _is_non_work_start(value: Any) -> bool:
    parsed = _parse_datetime(value)
    return bool(parsed and (parsed.weekday() >= 5 or parsed.hour < 9 or parsed.hour >= 18))


def _unique_users(records: list[dict[str, Any]]) -> set[str]:
    return {str(record["User"]) for record in records if isinstance(record, dict) and record.get("User")}


def _report_end_month(result: dict[str, Any]) -> str | None:
    end_date = result["report_period"].get("end_date")
    return str(end_date)[:7] if end_date else None


def _last_n_months(end_month: str, count: int) -> list[str]:
    year, month = (int(part) for part in end_month.split("-")[:2])
    months: list[str] = []
    for _ in range(count):
        months.append(f"{year:04d}-{month:02d}")
        month -= 1
        if month == 0:
            year -= 1
            month = 12
    return list(reversed(months))


def _normalize_metadata_value(key: str, value: Any) -> Any:
    if value is None:
        return None
    if key.endswith("_amount") or key == "renewal_amount":
        return _to_number(value)
    if key.endswith("_count") or key == "days_to_expire":
        number = _to_number(value)
        return int(number) if number is not None else value
    if key.endswith("_date"):
        return _normalize_date(str(value))
    return value


def _normalize_date(value: str) -> str | None:
    value = value.strip().replace("年", "-").replace("月", "-").replace("日", "").replace("/", "-").replace(".", "-")
    match = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", value)
    if not match:
        return None
    year, month, day = (int(part) for part in match.groups())
    return f"{year:04d}-{month:02d}-{day:02d}"


def _parse_datetime(value: Any) -> datetime | None:
    if not value:
        return None
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(str(value), fmt)
        except ValueError:
            continue
    return None


def _to_number(value: Any) -> float | int | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return _int_or_float(value)
    match = re.search(r"-?\d[\d,]*(?:\.\d+)?", str(value).replace("，", ","))
    if not match:
        return None
    number = float(match.group(0).replace(",", ""))
    if "%" in str(value):
        number /= 100
    return _int_or_float(number)


def _int_or_float(value: float | int | None) -> float | int | None:
    if value is None:
        return None
    number = float(value)
    return int(number) if number.is_integer() else number


def _round_number(value: float | int | None, digits: int = 4) -> float | int | None:
    if value is None:
        return None
    return _int_or_float(round(float(value), digits))


def _build_phase_payloads(result: dict[str, Any]) -> None:
    startup_map = {
        "organization_uuid": "organization_uuid",
        "organization_name": "organization_name",
        "customer_short_name": "customer_short_name",
        "customer_level": "customer_level",
        "owner_csm": "owner_csm",
        "technical_support": "technical_support",
        "rpa_renewal_stage": "rpa_renewal_stage",
        "contract_start_date": "contract_start_date",
        "days_to_expire": "days_to_expire",
        "renewal_amount": "renewal_amount",
        "total_advanced_account_count": "total_advanced_account_count",
        "activated_advanced_account_count": "activated_advanced_account_count",
        "active_advanced_account_count": "active_advanced_account_count",
        "active_basic_account_count": "active_basic_account_count",
        "active_app_count": "current_active_app_count",
        "deep_app_count": "deep_app_count",
        "total_app_count": "extra.total_app_count",
        "current_month_normal_run_count": "normal_run_count",
        "current_month_total_run_count": "total_run_count",
        "current_month_normal_duration_hours": "current_month_normal_duration_hours",
        "current_month_total_duration_hours": "total_duration_hours",
        "average_duration_last_15_days_hours": "average_duration_last_15_days_hours",
        "daily_average_duration_hours": "daily_average_duration_hours",
        "csm_subjective_risk": "csm_subjective_risk",
        "csm_remark": "csm_remark",
    }
    renewal_map = {
        "organization_uuid": "organization_uuid",
        "organization_name": "organization_name",
        "customer_short_name": "customer_short_name",
        "customer_level": "customer_level",
        "owner_csm": "owner_csm",
        "technical_support": "technical_support",
        "rpa_renewal_stage": "rpa_renewal_stage",
        "contract_start_date": "contract_start_date",
        "days_to_expire": "days_to_expire",
        "renewal_amount": "renewal_amount",
        "total_advanced_account_count": "total_advanced_account_count",
        "active_advanced_account_count": "active_advanced_account_count",
        "active_basic_account_count": "active_basic_account_count",
        "current_month_non_debug_duration_hours": "current_month_non_debug_duration_hours",
        "half_year_normal_duration_hours": "half_year_normal_duration_hours",
        "half_year_total_duration_hours": "half_year_total_duration_hours",
        "normal_run_count": "normal_run_count",
        "total_run_count": "total_run_count",
        "unattended_duration_hours": "unattended_duration_hours",
        "total_duration_hours": "total_duration_hours",
        "current_month_new_app_count": "current_month_new_app_count",
        "half_year_new_app_count": "half_year_new_app_count",
        "current_active_app_count": "current_active_app_count",
        "period_top_app_duration_hours": "period_top_app_duration_hours",
        "robot_resource_scheduling_score": "robot_resource_scheduling_score",
        "period_customer_journey_count": "period_customer_journey_count",
        "period_customer_journey_content": "period_customer_journey_content",
        "csm_subjective_risk": "csm_subjective_risk",
        "csm_remark": "csm_remark",
    }
    result["startup_phase"] = {key: _mapped_value(result, source_key) for key, source_key in startup_map.items()}
    result["renewal_phase"] = {key: _mapped_value(result, source_key) for key, source_key in renewal_map.items()}
    result["startup_phase_zh"] = {
        STARTUP_PHASE_FIELD_LABELS[key]: result["startup_phase"][key]
        for key in STARTUP_PHASE_FIELD_LABELS
    }
    result["renewal_phase_zh"] = {
        RENEWAL_PHASE_FIELD_LABELS[key]: result["renewal_phase"][key]
        for key in RENEWAL_PHASE_FIELD_LABELS
    }
    result["field_labels_zh"] = {
        "startup_phase": STARTUP_PHASE_FIELD_LABELS,
        "renewal_phase": RENEWAL_PHASE_FIELD_LABELS,
    }
    result["phase_field_sources"] = {
        "startup_phase": {key: _mapped_source(result, source_key) for key, source_key in startup_map.items()},
        "renewal_phase": {key: _mapped_source(result, source_key) for key, source_key in renewal_map.items()},
    }


def _mapped_value(result: dict[str, Any], source_key: str) -> Any:
    if source_key.startswith("extra."):
        return result["extra"].get(source_key.split(".", 1)[1])
    return result.get(source_key)


def _mapped_source(result: dict[str, Any], source_key: str) -> str:
    if source_key.startswith("extra."):
        return result["extra_field_sources"].get(source_key.split(".", 1)[1], SOURCE_MISSING)
    return result["field_sources"].get(source_key, SOURCE_MISSING)


def _load_metadata(path: str | None) -> dict[str, Any]:
    if not path:
        return {}
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Extract standardized JSON from an automation productivity report HTML.")
    parser.add_argument("--input", required=True, help="Path to report HTML")
    parser.add_argument("--output", required=True, help="Path to write extracted JSON")
    parser.add_argument("--metadata", help="Optional metadata_override JSON path")
    args = parser.parse_args(argv)

    result = extract_report_from_file(args.input, _load_metadata(args.metadata))
    Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
