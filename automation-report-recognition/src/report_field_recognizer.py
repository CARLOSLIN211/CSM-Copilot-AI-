"""Recognize renewal-scoring evidence from automation productivity report HTML."""

from __future__ import annotations

import hashlib
import json
import re
from calendar import monthrange
from collections import Counter
from dataclasses import dataclass
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

SATISFIED = "满足"
PARTIAL = "部分满足"
MISSING = "缺失"


@dataclass(frozen=True)
class FieldSpec:
    """A report label and its corresponding renewal scoring field, if any."""

    key: str
    display_name: str
    aliases: tuple[str, ...]
    unit: str | None = None
    scorer_field: str | None = None
    required_context: str | None = None


REPORT_FIELDS = (
    FieldSpec("customer_name", "客户名称", ("客户名称", "客户名", "客户"), scorer_field="customer_name"),
    FieldSpec("statistics_period", "统计周期", ("统计周期", "报告周期", "数据周期", "统计时间", "周期")),
    FieldSpec("runtime_hours", "运行时长", ("总运行时长",), "小时"),
    FieldSpec("formal_runtime_hours", "正式运行时长", ("正式运行时长",), "小时", "monthly_formal_runtime_hours"),
    FieldSpec("formal_runtime_ratio", "正式运行占比", ("正式运行占比",), "%", "formal_runtime_ratio"),
    FieldSpec("automation_person_days", "自动化人天", ("自动化人天", "节省人天", "节约人天"), "人天"),
    FieldSpec("fte", "FTE", ("FTE", "人力节省", "人力释放"), "FTE"),
    FieldSpec("roi", "ROI", ("ROI", "投资回报率", "投入产出比"), "报告货币金额", required_context="需确认币种、投入成本和 ROI 计算公式"),
    FieldSpec("application_count", "应用数量", ("应用数量", "应用总数", "自动化应用数", "流程总数", "总应用数量"), "个"),
    FieldSpec("active_apps", "活跃应用", ("活跃应用", "活跃应用数", "活跃流程", "本期活跃应用数量"), "个", "active_apps"),
    FieldSpec("new_apps", "新增应用", ("新增应用", "新增应用数", "新建应用", "新增流程", "本期新增应用数量"), "个", "monthly_new_apps"),
    FieldSpec("run_status", "运行状态", ("运行状态", "正常结束率", "成功率", "成功执行率", "运行成功率", "正式运行成功率"), scorer_field="normal_end_rate"),
    FieldSpec("exception_rate", "异常率", ("异常率", "异常运行率", "异常和失败率", "失败率", "报错率"), scorer_field="abnormal_cancel_error_rate"),
    FieldSpec("run_mode", "运行模式", ("运行模式", "执行模式", "无人值守", "有人值守"), scorer_field="unattended_ratio", required_context="需要各运行模式时长或次数占比"),
    FieldSpec("execution_subject", "执行主体", ("执行主体", "执行对象", "执行机器人", "机器人主体"), required_context="实际执行主体、数量及机器人/人工占比"),
)


CORE_FIELDS: dict[str, str] = {
    "customer_id": "客户唯一标识",
    "customer_name": "客户名称",
    "days_to_expire": "距到期天数",
    "account_saturation_ratio": "账号/机器人资源饱和度",
    "monthly_formal_runtime_hours": "月正式运行时长",
    "half_year_formal_runtime_hours": "近半年正式运行时长",
    "formal_runtime_ratio": "正式运行占比",
    "runtime_trend": "运行趋势",
    "unattended_ratio": "无人值守占比",
    "has_event_driven_automation": "是否有事件驱动自动化",
    "manual_or_debug_ratio": "人工/调试运行占比",
    "normal_end_rate": "正常结束率",
    "abnormal_cancel_error_rate": "异常/取消/报错率",
    "high_failure_top_apps_controlled": "高失败应用是否受控",
    "monthly_new_apps": "月新增应用数",
    "half_year_new_apps": "近半年新增应用数",
    "active_apps": "活跃应用数",
    "max_single_app_runtime_hours": "单应用最高运行时长",
    "has_core_apps": "是否存在核心应用",
    "has_clear_renewal_path": "续费路径是否明确",
    "has_key_person": "关键人是否明确",
    "has_package_plan": "套餐/续费方案是否明确",
    "has_sales_context": "销售客户情况是否明确",
    "has_connected_but_not_confirmed": "是否已联系但未确认",
    "has_personnel_change_or_project_stagnation": "是否存在人员变化或项目停滞",
    "no_owner_or_no_response": "是否无负责人或无响应",
    "has_new_department_signal": "是否有新部门信号",
    "has_new_scenario_signal": "是否有新场景信号",
    "has_ai_scenario_signal": "是否有 AI 场景信号",
    "robot_resource_high_usage": "机器人资源是否高使用",
    "customer_expansion_intent_confirmed": "客户增购意向是否已确认",
}


CSM_SUPPLEMENTS = {
    "customer_id": "CRM 中的客户唯一 ID。",
    "customer_name": "CRM 中的客户名称，并与报告主体核对。",
    "days_to_expire": "合同到期日或距到期天数。",
    "account_saturation_ratio": "已用与已购账号/机器人资源数量（并说明统计口径）。",
    "monthly_formal_runtime_hours": "确认报告为完整自然月，且数值仅包含正式运行。",
    "half_year_formal_runtime_hours": "近 6 个自然月的正式运行时长汇总。",
    "formal_runtime_ratio": "正式运行时长 ÷ 全部运行时长。",
    "runtime_trend": "至少连续 3 个月运行时长，用于判断 stable/growing/fluctuating/declining。",
    "unattended_ratio": "无人值守运行时长或次数占总运行的比例。",
    "has_event_driven_automation": "是否有已上线的事件驱动自动化及其证据。",
    "manual_or_debug_ratio": "人工触发或调试运行时长/次数占比。",
    "normal_end_rate": "统计期内正常结束次数、总运行次数及正常结束的定义。",
    "abnormal_cancel_error_rate": "统计期内异常、取消、报错次数和总运行次数，以及合并口径。",
    "high_failure_top_apps_controlled": "失败最多应用的治理状态、负责人和复盘记录。",
    "monthly_new_apps": "确认新增应用的统计周期为完整自然月。",
    "active_apps": "确认活跃应用的定义与统计周期。",
    "half_year_new_apps": "近 6 个月每月新增应用数及汇总。",
    "max_single_app_runtime_hours": "统计期内单个应用的最高正式运行时长。",
    "has_core_apps": "核心业务应用清单及业务重要性确认。",
    "has_clear_renewal_path": "续费时间线、决策流程、责任人和下一节点。",
    "has_key_person": "业务关键人、技术负责人和采购/决策人信息。",
    "has_package_plan": "续费套餐、数量、报价与预算状态。",
    "has_sales_context": "商机阶段、竞争情况、风险及销售跟进记录。",
    "has_connected_but_not_confirmed": "客户沟通状态及尚未确认事项。",
    "has_personnel_change_or_project_stagnation": "人员变动、项目停滞及恢复计划。",
    "no_owner_or_no_response": "当前客户侧和我方负责人与最近响应情况。",
    "has_new_department_signal": "新部门需求或试点线索。",
    "has_new_scenario_signal": "新增自动化场景线索。",
    "has_ai_scenario_signal": "AI 相关场景线索及可行性。",
    "robot_resource_high_usage": "机器人/账号资源的已用、已购和峰值使用情况。",
    "customer_expansion_intent_confirmed": "已确认的增购意向、预算和决策时间。",
}

REPORT_SUPPLEMENTS = {
    "customer_name": "报告抬头或 CRM 中的客户名称。",
    "statistics_period": "报告统计起止日期和统计口径。",
    "runtime_hours": "正式运行时长，并确认是否为自然月数据。",
    "formal_runtime_hours": "正式运行时长，并确认是否为自然月数据。",
    "formal_runtime_ratio": "正式运行时长占全部运行时长的比例及统计口径。",
    "automation_person_days": "自动化节省人天及计算方法。",
    "fte": "FTE 数值及换算口径。",
    "roi": "ROI 数值、成本范围和计算公式。",
    "application_count": "应用总数及纳入统计范围。",
    "active_apps": "活跃应用数及活跃定义。",
    "new_apps": "新增应用数及所属统计周期。",
    "run_status": "正常结束率/成功率及状态分类口径。",
    "exception_rate": "异常率及异常、取消、报错的合并规则。",
    "run_mode": "无人值守、有人值守及调试模式分别占比。",
    "execution_subject": "实际执行主体（机器人、人工或混合）及数量。",
}


class _VisibleTextParser(HTMLParser):
    """Collect text that a reader can see, while discarding rendering code."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._ignored_depth = 0
        self.text_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in {"style", "script", "noscript", "template", "svg", "canvas"}:
            self._ignored_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"style", "script", "noscript", "template", "svg", "canvas"} and self._ignored_depth:
            self._ignored_depth -= 1

    def handle_data(self, data: str) -> None:
        if not self._ignored_depth:
            value = re.sub(r"\s+", " ", unescape(data)).strip()
            if value:
                self.text_parts.append(_repair_mojibake(value))


def _repair_mojibake(value: str) -> str:
    """Repair a GBK-as-UTF-8 fragment only when it clearly improves Chinese text."""
    if "�" not in value and not re.search(r"[\u4e00-\u9fff]", value):
        return value
    try:
        repaired = value.encode("utf-8").decode("gb18030")
    except UnicodeError:
        return value
    labels = "客户统计周期运行时长自动化人天应用活跃新增异常模式执行主体正常成功"
    original_score = sum(value.count(char) for char in labels) - value.count("�") * 3
    repaired_score = sum(repaired.count(char) for char in labels) - repaired.count("�") * 3
    return repaired if repaired_score > original_score else value


def _visible_text(html_path: Path) -> str:
    parser = _VisibleTextParser()
    parser.feed(html_path.read_text(encoding="utf-8", errors="replace"))
    parser.close()
    return "\n".join(parser.text_parts)


class _StaticTableParser(HTMLParser):
    """Extract only real HTML tables, retaining the nearest preceding heading."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._ignored_depth = 0
        self._heading_parts: list[str] | None = None
        self._last_heading: str | None = None
        self._table: dict[str, Any] | None = None
        self._row: list[tuple[str, str]] | None = None
        self._cell_kind: str | None = None
        self._cell_parts: list[str] | None = None
        self.tables: list[dict[str, Any]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        lowered = tag.lower()
        if lowered in {"style", "script", "noscript", "template", "svg", "canvas"}:
            self._ignored_depth += 1
            return
        if self._ignored_depth:
            return
        if lowered in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self._heading_parts = []
        elif lowered == "table":
            self._table = {"title": self._last_heading, "headers": [], "raw_rows": []}
        elif lowered == "tr" and self._table is not None:
            self._row = []
        elif lowered in {"th", "td"} and self._row is not None:
            self._cell_kind = lowered
            self._cell_parts = []

    def handle_endtag(self, tag: str) -> None:
        lowered = tag.lower()
        if lowered in {"style", "script", "noscript", "template", "svg", "canvas"} and self._ignored_depth:
            self._ignored_depth -= 1
            return
        if self._ignored_depth:
            return
        if lowered in {"h1", "h2", "h3", "h4", "h5", "h6"} and self._heading_parts is not None:
            heading = _repair_mojibake(re.sub(r"\s+", " ", "".join(self._heading_parts)).strip())
            self._last_heading = heading or self._last_heading
            self._heading_parts = None
        elif lowered in {"th", "td"} and self._row is not None and self._cell_parts is not None:
            value = _repair_mojibake(re.sub(r"\s+", " ", "".join(self._cell_parts)).strip())
            self._row.append((self._cell_kind or lowered, value))
            self._cell_kind = None
            self._cell_parts = None
        elif lowered == "tr" and self._table is not None and self._row is not None:
            if self._row:
                kinds, values = zip(*self._row)
                if all(kind == "th" for kind in kinds) and not self._table["headers"]:
                    self._table["headers"] = list(values)
                else:
                    self._table["raw_rows"].append(list(values))
            self._row = None
        elif lowered == "table" and self._table is not None:
            if not self._table["headers"] and self._table["raw_rows"]:
                self._table["headers"] = self._table["raw_rows"].pop(0)
            headers = self._table["headers"]
            self.tables.append(
                {
                    "table_index": len(self.tables) + 1,
                    "title": self._table["title"],
                    "headers": headers,
                    "row_count": len(self._table["raw_rows"]),
                    "rows": [dict(zip(headers, row)) for row in self._table["raw_rows"]],
                    "raw_rows": self._table["raw_rows"],
                }
            )
            self._table = None

    def handle_data(self, data: str) -> None:
        if self._ignored_depth:
            return
        if self._heading_parts is not None:
            self._heading_parts.append(data)
        if self._cell_parts is not None:
            self._cell_parts.append(data)


def _extract_static_tables(html_path: Path) -> list[dict[str, Any]]:
    parser = _StaticTableParser()
    parser.feed(html_path.read_text(encoding="utf-8", errors="replace"))
    parser.close()
    return parser.tables


def _extract_run_records(html_path: Path) -> list[dict[str, Any]]:
    """Read the static execution-record payload, never the chart-rendering logic."""
    source = html_path.read_text(encoding="utf-8", errors="replace")
    match = re.search(r"\b(?:const|let|var)\s+boxData\s*=\s*", source)
    if not match:
        return []
    try:
        payload, _ = json.JSONDecoder().raw_decode(source[match.end():].lstrip())
    except json.JSONDecodeError:
        return []
    return [record for record in payload if isinstance(record, dict)] if isinstance(payload, list) else []


def _runtime_record_summary(records: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not records:
        return None
    statuses = Counter(str(record.get("Status", "未知")) for record in records)
    categories = Counter(str(record.get("Category", "未知")) for record in records)
    total = len(records)
    normal = statuses["正常结束"]
    abnormal = statuses["异常结束"]
    manual_cancel = statuses["手动取消"]
    users = sorted({str(record["User"]) for record in records if record.get("User")})
    return {
        "record_count": total,
        "status_counts": dict(statuses),
        "category_counts": dict(categories),
        "normal_end_rate": round(normal / total, 4),
        "abnormal_cancel_error_rate": round((abnormal + manual_cancel) / total, 4),
        "unattended_ratio": round(categories["Unattended"] / total, 4),
        "manual_or_debug_ratio": round((categories["Attended"] + categories["Dev"]) / total, 4),
        "has_event_driven_automation": categories["Event"] > 0,
        "execution_subjects": users,
    }


def _extract_value(text: str, spec: FieldSpec) -> tuple[Any, str | None, str | None]:
    if spec.key == "statistics_period":
        match = re.search(r"(?:统计周期|报告周期|数据周期|统计时间|周期)\s*(?:[:：=]|为)?\s*(\d{4}[-/.年]\d{1,2}(?:[-/.月]\d{1,2}日?)?\s*(?:至|到|[-~～]|[^\d\n]{1,6})\s*\d{4}[-/.年]\d{1,2}(?:[-/.月]\d{1,2}日?)?)", text)
        if match:
            return match.group(1).strip(), match.group(1).strip(), _evidence(text, match.start(), match.end())
        return None, None, None
    if spec.key == "customer_name":
        match = re.search(r"(?:客户名称|客户名|客户)\s*(?:[:：=]|为|是)\s*([^\n，。；;|]{2,80})", text)
        if match:
            return match.group(1).strip(), match.group(1).strip(), _evidence(text, match.start(), match.end())
        return None, None, None
    if spec.key == "runtime_hours":
        match = re.search(r"总运行时长\s*[:：]\s*(\d[\d,]*(?:\.\d+)?\s*[hH小时]*)", text)
        if match:
            raw = match.group(1).strip()
            return _normalise_number(raw), raw, _evidence(text, match.start(), match.end())
    if spec.key == "formal_runtime_hours":
        match = re.search(
            r"总运行时长\s*=\s*正式运行时长\s*\+\s*调试运行时长\s*(\d[\d,]*(?:\.\d+)?\s*[hH小时]*)\s*总运行时长\s*[:：]",
            text,
        )
        if match:
            raw = match.group(1).strip()
            return _normalise_number(raw), raw, _evidence(text, match.start(), match.end())
    if spec.key == "run_mode":
        match = re.search(r"运行模式(?:分布分析)?", text)
        if match:
            modes = [mode for mode in ("无人值守", "人工辅助", "开发", "事件驱动") if mode in text]
            return modes, "、".join(modes), _evidence(text, match.start(), match.end())
        return None, None, None
    if spec.key == "execution_subject":
        match = re.search(r"(?:执行主体|执行对象|执行机器人|机器人主体)\s*(?:[:：=]|为|是)?\s*([^\n，。；;]{1,40})", text)
        if match:
            return match.group(1).strip(), match.group(1).strip(), _evidence(text, match.start(), match.end())
        return None, None, None
    if spec.key == "exception_rate":
        direct = re.search(r"(?:异常率|异常运行率|异常和失败率|失败率|报错率)(?:[^\d]{0,20})(?P<value>-?\d[\d,]*(?:\.\d+)?\s*%)", text)
        if direct:
            raw = direct.group("value").strip()
            return _normalise_number(raw), raw, _evidence(text, direct.start(), direct.end())
        match = re.search(r"异常应用诊断", text)
        if match and "失败率" in text[match.start():]:
            return {"scope": "高失败应用明细", "aggregate_rate": None}, None, _evidence(text, match.start(), match.end())
        return None, None, None
    labels = "|".join(re.escape(label) for label in spec.aliases)
    if spec.key in {"run_status", "exception_rate"}:
        value = r"(?P<value>-?\d[\d,]*(?:\.\d+)?\s*%)"
    else:
        value = r"(?P<value>-?\d[\d,]*(?:\.\d+)?\s*(?:%|小时|小時|h|H|个|人天|FTE|倍|元|万元|万|次)?)"
    match = re.search(rf"(?:{labels})(?:[^\d]{{0,20}}){value}", text, re.IGNORECASE)
    if match:
        raw = match.group("value").strip()
        return _normalise_number(raw), raw, _evidence(text, match.start(), match.end())
    return None, None, None


def _normalise_number(raw: str) -> float | int:
    number = float(re.search(r"-?\d[\d,]*(?:\.\d+)?", raw).group().replace(",", ""))
    if "%" in raw:
        return number / 100
    return int(number) if number.is_integer() else number


def _evidence(text: str, start: int, end: int) -> str:
    return re.sub(r"\s+", " ", text[max(0, start - 35): min(len(text), end + 35)]).strip()


def _status_for(spec: FieldSpec, value: Any) -> str:
    if value is None:
        return MISSING
    if spec.key in {"run_mode", "roi"} or (spec.key == "exception_rate" and isinstance(value, dict)):
        return PARTIAL
    if spec.key == "execution_subject" and str(value).startswith("选择账号"):
        return PARTIAL
    return SATISFIED


def _is_complete_calendar_month(period: Any) -> bool:
    """Accept one complete month only; do not infer a month from a vague period label."""
    if not isinstance(period, str):
        return False
    dates = re.findall(r"(\d{4})-(\d{1,2})-(\d{1,2})", period)
    if len(dates) != 2:
        return False
    start_year, start_month, start_day = (int(part) for part in dates[0])
    end_year, end_month, end_day = (int(part) for part in dates[1])
    return (
        start_year == end_year
        and start_month == end_month
        and start_day == 1
        and end_day == monthrange(end_year, end_month)[1]
    )


def _mapping_status(field: str, source: dict[str, Any] | None, report_fields: dict[str, dict[str, Any]]) -> str:
    if source is None or source["status"] == MISSING:
        return MISSING
    if field in {"monthly_formal_runtime_hours", "monthly_new_apps"}:
        period = report_fields["statistics_period"]
        return SATISFIED if source["status"] == SATISFIED and _is_complete_calendar_month(period["value"]) else PARTIAL
    if field in {"unattended_ratio", "manual_or_debug_ratio"}:
        return SATISFIED if source["status"] == SATISFIED else PARTIAL
    return source["status"]


def _validate_core_handoff(candidate_payload: dict[str, Any], blockers: list[str]) -> dict[str, Any]:
    """Describe the handoff state without importing or executing the scoring core."""
    if blockers:
        return {
            "status": "blocked",
            "valid": False,
            "reason": "仍有未满足评分字段；禁止使用评分内核默认值替代缺失业务事实。",
        }
    return {
        "status": "pending_core_validation",
        "valid": None,
        "reason": "字段覆盖已完成；请将 candidate_payload 交由续费健康度评分内核校验后再评分。",
    }


def recognize_renewal_fields(html_path: Path) -> dict[str, Any]:
    """Return traceable report fields, scoring mappings, and a safe scoring handoff."""
    text = _visible_text(html_path)
    runtime_records = _extract_run_records(html_path)
    runtime_summary = _runtime_record_summary(runtime_records)
    static_tables = _extract_static_tables(html_path)
    report_fields: dict[str, dict[str, Any]] = {}
    core_evidence: dict[str, dict[str, Any]] = {}

    for spec in REPORT_FIELDS:
        value, raw, evidence = _extract_value(text, spec)
        status = _status_for(spec, value)
        item = {
            "display_name": spec.display_name,
            "value": value,
            "raw_value": raw,
            "unit": spec.unit,
            "status": status,
            "evidence": [evidence] if evidence else [],
            "csm_supplement": (
                (spec.required_context or REPORT_SUPPLEMENTS[spec.key]) if status != SATISFIED else None
            ),
        }
        report_fields[spec.key] = item
        if spec.scorer_field:
            core_evidence[spec.scorer_field] = item

    if runtime_summary:
        runtime_evidence = [
            f"boxData 静态运行明细：共 {runtime_summary['record_count']} 条；"
            f"正常结束 {runtime_summary['status_counts'].get('正常结束', 0)} 条、"
            f"异常结束 {runtime_summary['status_counts'].get('异常结束', 0)} 条、"
            f"手动取消 {runtime_summary['status_counts'].get('手动取消', 0)} 条。"
        ]
        record_fields = {
            "run_status": {
                "display_name": "运行状态",
                "value": {
                    "normal_end_count": runtime_summary["status_counts"].get("正常结束", 0),
                    "total_run_count": runtime_summary["record_count"],
                    "normal_end_rate": runtime_summary["normal_end_rate"],
                },
                "scoring_value": runtime_summary["normal_end_rate"],
                "raw_value": None,
                "unit": "%",
                "status": SATISFIED,
                "evidence": runtime_evidence,
                "csm_supplement": None,
            },
            "exception_rate": {
                "display_name": "异常/取消率",
                "value": {
                    "abnormal_end_count": runtime_summary["status_counts"].get("异常结束", 0),
                    "manual_cancel_count": runtime_summary["status_counts"].get("手动取消", 0),
                    "total_run_count": runtime_summary["record_count"],
                    "abnormal_cancel_error_rate": runtime_summary["abnormal_cancel_error_rate"],
                },
                "scoring_value": runtime_summary["abnormal_cancel_error_rate"],
                "raw_value": None,
                "unit": "%",
                "status": SATISFIED,
                "evidence": runtime_evidence,
                "csm_supplement": None,
            },
            "run_mode": {
                "display_name": "运行模式",
                "value": runtime_summary["category_counts"],
                "scoring_value": runtime_summary["unattended_ratio"],
                "raw_value": None,
                "unit": "运行次数",
                "status": SATISFIED,
                "evidence": runtime_evidence,
                "csm_supplement": None,
            },
            "execution_subject": {
                "display_name": "执行主体",
                "value": runtime_summary["execution_subjects"],
                "raw_value": None,
                "unit": "主体数",
                "status": SATISFIED,
                "evidence": runtime_evidence,
                "csm_supplement": None,
            },
            "manual_or_debug_ratio": {
                "display_name": "人工/调试运行占比",
                "value": runtime_summary["manual_or_debug_ratio"],
                "raw_value": None,
                "unit": "%",
                "status": SATISFIED,
                "evidence": runtime_evidence,
                "csm_supplement": None,
            },
            "event_driven_automation": {
                "display_name": "事件驱动自动化",
                "value": runtime_summary["has_event_driven_automation"],
                "raw_value": None,
                "unit": None,
                "status": SATISFIED,
                "evidence": runtime_evidence,
                "csm_supplement": None,
            },
        }
        report_fields.update(record_fields)
        core_evidence["normal_end_rate"] = record_fields["run_status"]
        core_evidence["abnormal_cancel_error_rate"] = record_fields["exception_rate"]
        core_evidence["unattended_ratio"] = record_fields["run_mode"]
        core_evidence["manual_or_debug_ratio"] = record_fields["manual_or_debug_ratio"]
        core_evidence["has_event_driven_automation"] = record_fields["event_driven_automation"]

    total_runtime = report_fields["runtime_hours"]
    formal_runtime = report_fields["formal_runtime_hours"]
    if not runtime_summary and total_runtime["status"] == SATISFIED and formal_runtime["status"] == SATISFIED and total_runtime["value"]:
        debug_ratio = round((total_runtime["value"] - formal_runtime["value"]) / total_runtime["value"], 4)
        derived_item = {
            "display_name": "调试运行占比（由总运行时长与正式运行时长推导）",
            "value": debug_ratio,
            "raw_value": None,
            "unit": "%",
            "status": PARTIAL,
            "evidence": formal_runtime["evidence"] + total_runtime["evidence"],
            "csm_supplement": "该值仅覆盖调试运行；请补充人工触发运行占比，确认与评分口径一致。",
        }
        report_fields["debug_runtime_ratio"] = derived_item
        core_evidence["manual_or_debug_ratio"] = derived_item

    source_hash = hashlib.sha256(html_path.read_bytes()).hexdigest()[:16]
    mappings: dict[str, dict[str, Any]] = {}
    candidate_payload: dict[str, Any] = {}
    for field, display_name in CORE_FIELDS.items():
        source = core_evidence.get(field)
        mapping_status = _mapping_status(field, source, report_fields)
        if source and mapping_status == SATISFIED:
            normalized = source.get("scoring_value", source["value"])
            mappings[field] = {
                "display_name": display_name,
                "status": SATISFIED,
                "value": normalized,
                "source_field": next(key for key, item in report_fields.items() if item is source),
                "evidence": source["evidence"],
                "csm_supplement": None,
            }
            candidate_payload[field] = normalized
        elif source and mapping_status == PARTIAL:
            mappings[field] = {
                "display_name": display_name,
                "status": PARTIAL,
                "value": source["value"],
                "source_field": next(key for key, item in report_fields.items() if item is source),
                "evidence": source["evidence"],
                "csm_supplement": source["csm_supplement"] or CSM_SUPPLEMENTS.get(field, f"补充{display_name}。"),
            }
        else:
            mappings[field] = {
                "display_name": display_name,
                "status": MISSING,
                "value": None,
                "source_field": None,
                "evidence": [],
                "csm_supplement": CSM_SUPPLEMENTS.get(field, f"补充{display_name}。"),
            }

    blockers = [field for field, item in mappings.items() if item["status"] != SATISFIED]
    status_counts = {
        status: sum(1 for item in mappings.values() if item["status"] == status)
        for status in (SATISFIED, PARTIAL, MISSING)
    }
    return {
        "schema_version": "renewal-field-recognition/v1",
        "source": {
            "file_name": html_path.name,
            "file_sha256_prefix": source_hash,
            "extraction_policy": "忽略样式、脚本渲染逻辑和图表节点；仅额外读取 boxData 静态运行明细数据。",
            "ignored_elements": ["style", "script", "noscript", "template", "svg", "canvas"],
            "structured_data_extraction": ["boxData 静态运行明细"] if runtime_summary else [],
            "static_table_count": len(static_tables),
            "visible_text_characters": len(text),
        },
        "report_fields": report_fields,
        "runtime_execution_records": {
            "source": "boxData 静态运行明细" if runtime_summary else None,
            "summary": runtime_summary,
            "records": runtime_records,
        },
        "static_tables": static_tables,
        "renewal_scoring_fields": mappings,
        "field_coverage": {
            "total_core_fields": len(mappings),
            "satisfied": status_counts[SATISFIED],
            "partial": status_counts[PARTIAL],
            "missing": status_counts[MISSING],
        },
        "scoring_handoff": {
            "ready_for_core_scoring": not blockers,
            "candidate_payload": candidate_payload,
            "source_report_fingerprint": source_hash,
            "blocking_fields": blockers,
            "core_input_validation": _validate_core_handoff(candidate_payload, blockers),
            "message": (
                "字段齐全，可传入续费评分内核。"
                if not blockers
                else "不可直接评分：请先补齐 blocking_fields。评分内核的默认值是保守值，不能代替缺失事实。"
            ),
        },
    }
