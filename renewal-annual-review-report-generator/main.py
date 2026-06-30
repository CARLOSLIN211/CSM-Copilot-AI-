"""Generate customer-facing renewal annual review reports."""

from __future__ import annotations

import argparse
import json
import re
from datetime import date
from pathlib import Path
from typing import Any

from schema import CATEGORY_FOCUS, DATA_TABLE_FIELDS, FIELD_ALIASES, IMPROVEMENT_DIRECTIONS, REQUIRED_FIELDS

MISSING = "待补充"
SKILL_NAME = "renewal-annual-review-report-generator"


def get_value(payload: dict[str, Any], field: str, default: Any = None) -> Any:
    for path in FIELD_ALIASES.get(field, (field,)):
        current: Any = payload
        found = True
        for part in path.split("."):
            if isinstance(current, dict) and part in current:
                current = current[part]
            else:
                found = False
                break
        if found and current not in (None, "", [], {}):
            return current
    return default


def as_list(value: Any) -> list[Any]:
    if value in (None, "", [], {}):
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, tuple):
        return list(value)
    if isinstance(value, dict):
        return list(value.values())
    return [value]


def action_text(action: Any) -> str:
    if isinstance(action, dict):
        for key in ("recommended_action", "action", "title", "name", "customer_situation"):
            value = action.get(key)
            if value:
                return str(value)
        return json.dumps(action, ensure_ascii=False)
    return str(action)


def item_text(item: Any) -> str:
    if isinstance(item, dict):
        for key in ("name", "material", "title", "action", "recommended_action", "trigger_indicator", "reason"):
            if item.get(key):
                return str(item[key])
        return json.dumps(item, ensure_ascii=False)
    return str(item)


def fmt_number(value: Any, digits: int = 1) -> str:
    if value in (None, ""):
        return MISSING
    if isinstance(value, bool):
        return "是" if value else "否"
    if isinstance(value, (int, float)):
        rounded = round(float(value), digits)
        if rounded.is_integer():
            return str(int(rounded))
        return str(rounded)
    return str(value)


def fmt_percent(value: Any) -> str:
    if value in (None, ""):
        return MISSING
    if isinstance(value, (int, float)):
        number = float(value)
        percent = number * 100 if abs(number) <= 10 else number
        return f"{fmt_number(percent)}%"
    return str(value)


def fmt_hours(value: Any) -> str:
    return MISSING if value in (None, "") else f"{fmt_number(value)}小时"


def fmt_amount(value: Any) -> str:
    if value in (None, ""):
        return MISSING
    if isinstance(value, (int, float)):
        number = float(value)
        if abs(number) >= 10000:
            return f"{fmt_number(number / 10000)}万元"
        return f"{fmt_number(number)}元"
    return str(value)


def computed_metrics(payload: dict[str, Any]) -> dict[str, Any]:
    metrics: dict[str, Any] = {}
    total_runtime = get_value(payload, "total_runtime_hours")
    automation_days = get_value(payload, "automation_person_days")
    productivity = get_value(payload, "productivity_improvement")
    value_amount = get_value(payload, "value_amount")

    if automation_days in (None, "") and isinstance(total_runtime, (int, float)):
        automation_days = float(total_runtime) * 5 / 8
    if productivity in (None, "") and isinstance(automation_days, (int, float)):
        productivity = float(automation_days) / 250
    if value_amount in (None, "") and isinstance(productivity, (int, float)):
        value_amount = float(productivity) * 50000

    metrics["automation_person_days"] = automation_days
    metrics["productivity_improvement"] = productivity
    metrics["value_amount"] = value_amount
    return metrics


def missing_fields(payload: dict[str, Any]) -> list[str]:
    missing = [field for field in REQUIRED_FIELDS if get_value(payload, field) in (None, "", [], {})]
    for _, field in DATA_TABLE_FIELDS:
        if field in {"automation_person_days", "productivity_improvement", "value_amount"}:
            continue
        if get_value(payload, field) in (None, "", [], {}):
            missing.append(field)
    return sorted(set(missing))


def format_table_value(field: str, value: Any) -> str:
    if field in {"advanced_account_saturation", "normal_end_rate", "unattended_ratio", "formal_runtime_ratio"}:
        formatted = fmt_percent(value)
        if field == "advanced_account_saturation" and isinstance(value, (int, float)) and value > 1:
            return f"{formatted}（活跃账号数超过购买账号数，需复核口径）"
        return formatted
    if field.endswith("_runtime_hours") or field == "total_runtime_hours":
        return fmt_hours(value)
    if field == "automation_person_days":
        return MISSING if value in (None, "") else f"{fmt_number(value)}天"
    if field == "productivity_improvement":
        return MISSING if value in (None, "") else f"{fmt_number(value)}人"
    if field == "value_amount":
        return fmt_amount(value)
    if field.endswith("_count") or field.endswith("_accounts"):
        return MISSING if value in (None, "") else fmt_number(value)
    return fmt_number(value)


def data_table(payload: dict[str, Any]) -> str:
    computed = computed_metrics(payload)
    lines = ["| 指标 | 数据情况 |", "|---|---|"]
    for label, field in DATA_TABLE_FIELDS:
        value = computed.get(field) if field in computed else get_value(payload, field)
        lines.append(f"| {label} | {format_table_value(field, value)} |")
    return "\n".join(lines)


def bullet_list(items: list[Any], empty: str = MISSING) -> str:
    values = [item_text(item) for item in items if item_text(item).strip()]
    if not values:
        return f"- {empty}"
    return "\n".join(f"- {value}" for value in values)


def action_observation(action: Any) -> str:
    if not isinstance(action, dict):
        return ""
    source_triggers = action.get("source_trigger_indicators")
    if isinstance(source_triggers, list) and source_triggers:
        return "；".join(str(item) for item in source_triggers if item)
    for key in ("trigger_indicator", "reason", "customer_situation"):
        value = action.get(key)
        if value:
            return str(value)
    return ""


def match_direction(text: str, used: set[str]) -> str | None:
    keyword_map = {
        "ROI证明与价值呈现": ("ROI", "价值", "人效", "证明", "QBR"),
        "跨部门场景拓展": ("部门", "场景", "拓展", "复制"),
        "数智化专员机制": ("专员", "培训", "教练", "机制"),
        "调度中心治理": ("调度", "排期", "任务", "机器人"),
        "异常应用治理": ("异常", "稳定", "报错", "失败"),
        "无人值守提升": ("无人", "值守"),
        "高级账号利用率提升": ("账号", "饱和", "激活"),
        "应用资产增长": ("应用", "新增", "资产"),
        "工单与问题闭环": ("工单", "问题", "闭环"),
    }
    for direction, keywords in keyword_map.items():
        if direction not in used and any(keyword.lower() in text.lower() for keyword in keywords):
            return direction
    return None


def choose_direction(action: str, observation: str, used: set[str], index: int) -> str:
    matched = match_direction(action, used) or match_direction(observation, used)
    if matched:
        return matched
    for offset in range(len(IMPROVEMENT_DIRECTIONS)):
        candidate = IMPROVEMENT_DIRECTIONS[(index + offset) % len(IMPROVEMENT_DIRECTIONS)]
        if candidate not in used:
            return candidate
    return IMPROVEMENT_DIRECTIONS[index % len(IMPROVEMENT_DIRECTIONS)]


def improvement_sections(payload: dict[str, Any]) -> str:
    actions = as_list(get_value(payload, "recommended_actions"))
    triggers = [item_text(item) for item in as_list(get_value(payload, "trigger_indicators"))]
    followups = [item_text(item) for item in as_list(get_value(payload, "csm_follow_up_items"))]
    current_status = get_value(payload, "customer_current_status", MISSING)

    if not actions:
        return "上游服务建议暂未提供推荐动作，本节待补充。"

    sections: list[str] = []
    used: set[str] = set()
    for index, action in enumerate(actions[:5]):
        text = action_text(action)
        observation = action_observation(action) or (triggers[index] if index < len(triggers) else current_status)
        direction = choose_direction(text, observation or "", used, index)
        used.add(direction)
        followup = followups[index] if index < len(followups) else "由CSM确认负责人、时间表、复盘材料和客户沟通节奏。"
        sections.append(
            "\n".join(
                [
                    f"### {direction}",
                    f"- 当前观察：{observation or MISSING}",
                    f"- 建议动作：{text}",
                    "- 预期价值：帮助客户将已上线自动化能力沉淀为可持续运营机制，并支撑续费沟通中的价值呈现。",
                    f"- CSM跟进事项：{followup}",
                ]
            )
        )
    return "\n\n".join(sections)


def health_section(payload: dict[str, Any]) -> str:
    score = get_value(payload, "health_score", MISSING)
    category = get_value(payload, "customer_category", MISSING)
    current_status = get_value(payload, "customer_current_status", MISSING)
    scoring_reasons = as_list(get_value(payload, "scoring_reasons"))
    risk_points = as_list(get_value(payload, "risk_points"))
    opportunity_points = as_list(get_value(payload, "opportunity_points"))
    return "\n".join(
        [
            "## 客户健康度判断",
            "",
            f"- 续费健康度总分：{score}",
            f"- 客户分类：{category}",
            f"- 当前情况判断：{current_status}",
            "- 核心原因：",
            bullet_list(scoring_reasons, "上游评分依据待补充"),
            "- 风险点：",
            bullet_list(risk_points, "暂未提供明确风险点"),
            "- 机会点：",
            bullet_list(opportunity_points, "暂未提供明确机会点"),
        ]
    )


def top_application_insights(payload: dict[str, Any]) -> str:
    apps = as_list(get_value(payload, "top_applications"))
    if not apps:
        return "- TOP应用清单待补充，可在补充运行明细后进一步识别高价值场景。"
    lines = []
    for app in apps[:5]:
        if isinstance(app, dict):
            name = app.get("name") or app.get("application_name") or app.get("app_name") or MISSING
            runtime = app.get("runtime_hours") or app.get("run_hours") or app.get("hours")
            owner = app.get("business_owner") or app.get("business_domain") or app.get("department") or MISSING
            status = app.get("status") or app.get("run_status") or MISSING
            lines.append(f"- {name}：运行时长{fmt_hours(runtime)}，业务归属{owner}，运行状态{status}")
        else:
            lines.append(f"- {app}")
    return "\n".join(lines)


def product_updates(payload: dict[str, Any]) -> str:
    blocks = as_list(get_value(payload, "product_update_blocks"))
    if blocks:
        return "\n".join(item_text(block) for block in blocks)
    return "\n".join(
        [
            "可根据最新产品版本材料补充。",
            "",
            "- AI搭建流程：可结合自然语言或录屏方式辅助生成自动化流程。",
            "- AI辅助定位：提升元素定位稳定性，降低页面变化导致的运行中断。",
            "- AI工作流指令：将文本、图片、音视频理解等AI能力嵌入RPA流程。",
            "- 卓越中心：帮助组织统一管理学习、需求、开发、运行、运营与汇报闭环。",
        ]
    )


def material_rows(payload: dict[str, Any]) -> str:
    required = [item_text(item) for item in as_list(get_value(payload, "required_materials"))]
    links = get_value(payload, "material_template_links", {}) or {}
    if not isinstance(links, dict):
        links = {}

    names = ["年度复盘总结报告", "报价单"]
    for item in required:
        if item not in names:
            names.append(item)

    rows = ["| 材料 | 状态 | 模板链接 |", "|---|---|---|"]
    for name in names:
        if name == "年度复盘总结报告":
            status = "已生成"
        elif name == "报价单":
            status = "待 quotation Skill 生成或引用已生成报价单"
        else:
            status = "按上游服务建议准备"
        link = links.get(name) or links.get(name.upper()) or links.get(name.replace(" ", "_")) or MISSING
        rows.append(f"| {name} | {status} | {link} |")
    return "\n".join(rows)


def service_mode_section(payload: dict[str, Any]) -> str:
    return "\n".join(
        [
            "- 服务团队配置：客户成功负责续费节奏和价值沟通，技术支持负责运行问题定位，必要时协同研发处理产品问题。",
            "- 场景调研挖掘：围绕高重复性、高规则性、高容量、低例外率场景做下一阶段梳理。",
            "- 研发/技术支持响应机制：对关键应用、异常应用和客户反馈问题建立响应、处理和反馈闭环。",
            "- RPA教练或陪跑机制：通过培训、共创和定期答疑提升客户内部自动化运营能力。",
            "- 定期复盘机制：围绕运行数据、应用资产、ROI证明和续费关键事项进行周期性复盘。",
            "- 风险问题跟踪机制：对未关闭工单、逾期事项和高优问题建立清单化跟踪。",
        ]
    )


def render_report(payload: dict[str, Any], report_date: str) -> str:
    customer_name = get_value(payload, "customer_name", MISSING)
    short_name = get_value(payload, "customer_short_name", customer_name)
    category = get_value(payload, "customer_category", MISSING)
    focus = CATEGORY_FOCUS.get(str(category), "下一阶段工作应以上游服务建议为准，围绕客户价值、稳定运行和续费推进形成闭环。")
    actions = [action_text(item) for item in as_list(get_value(payload, "recommended_actions"))]
    materials = [item_text(item) for item in as_list(get_value(payload, "required_materials"))]
    journeys = as_list(get_value(payload, "customer_journeys"))
    known_issues = as_list(get_value(payload, "known_issues"))

    return "\n".join(
        [
            f"# {short_name}｜影刀项目Review",
            "",
            "> 影刀团队严格遵循影刀RPA产品合规准则，尊重用户隐私和数据安全，文档中涉及数据均为统计数据，不包含任何用户敏感信息。",
            ">",
            f"> 报告更新时间：{report_date}",
            "",
            "# 一、项目复盘",
            "",
            f"> - 针对【{short_name}】影刀RPA的系统使用数据进行总结，基于整体功能应用情况进行沟通与分析。",
            "> - 基于现阶段的影刀RPA应用基础情况，明确下一阶段的重点推广范围与计划。",
            "",
            "- **影刀RPA使用情况整体回顾：**回顾客户在本周期内的RPA使用情况、运行表现与应用沉淀。",
            "- **下一阶段重点工作：**结合上游健康度判断和服务建议，明确后续服务动作与客户沟通重点。",
            "- **最佳案例实践：**结合行业与已上线场景，沉淀可复制的自动化实践。",
            "- **影刀RPA产品功能更新：**同步本阶段可关注的产品能力更新。",
            "- **开放交流和讨论：**围绕当前使用情况、业务需求和后续计划进行开放沟通。",
            "",
            "## 整体数据",
            "",
            data_table(payload),
            "",
            health_section(payload),
            "",
            "## 可持续提升",
            "",
            improvement_sections(payload),
            "",
            "# 二、新阶段价值提升方案",
            "",
            "## 现有业务场景洞察",
            "",
            top_application_insights(payload),
            "",
            "## 客户旅程与问题概览",
            "",
            bullet_list(journeys, "本周期客户旅程待补充"),
            "",
            f"- 未关闭工单数量：{fmt_number(get_value(payload, 'open_ticket_count'))}",
            f"- 逾期工单数量：{fmt_number(get_value(payload, 'overdue_ticket_count'))}",
            f"- 高优工单数量：{fmt_number(get_value(payload, 'high_priority_ticket_count'))}",
            f"- 工单摘要：{get_value(payload, 'ticket_summary', MISSING)}",
            "",
            "已知问题：",
            bullet_list(known_issues, "暂未提供已知问题"),
            "",
            "## 下一阶段重点场景建议",
            "",
            focus,
            "",
            "## 续费/增购机会判断",
            "",
            f"上游客户分类为“{category}”，本报告沿用该判断，不重新评分或调整分类。后续沟通应围绕既有评分依据、风险点、机会点和客户确认事项推进。",
            "",
            "## 推荐服务动作",
            "",
            bullet_list(actions, "上游服务建议待补充"),
            "",
            "## 对应需要准备的材料",
            "",
            bullet_list(materials, "上游材料建议待补充"),
            "",
            "# 三、影刀全新服务模式",
            "",
            service_mode_section(payload),
            "",
            "# 四、产品功能更新",
            "",
            product_updates(payload),
            "",
            "# 五、附件与材料清单",
            "",
            material_rows(payload),
            "",
        ]
    )


def safe_filename(value: str) -> str:
    value = re.sub(r"[\\/:*?\"<>|]+", "_", value).strip()
    return value or "annual-review-report"


def build_summary(payload: dict[str, Any], title: str, report_path: Path) -> dict[str, Any]:
    actions = [action_text(item) for item in as_list(get_value(payload, "recommended_actions"))]
    return {
        "title": title,
        "health_score": get_value(payload, "health_score", 0),
        "customer_category": get_value(payload, "customer_category", ""),
        "core_conclusion": get_value(payload, "customer_current_status", ""),
        "key_value_points": [item_text(item) for item in as_list(get_value(payload, "opportunity_points"))][:5],
        "key_risk_points": [item_text(item) for item in as_list(get_value(payload, "risk_points"))][:5],
        "next_stage_actions": actions[:5],
    }


def generate_report(payload: dict[str, Any], output_dir: Path | None = None) -> dict[str, Any]:
    report_date = str(get_value(payload, "report_date", date.today().isoformat()))
    customer_name = str(get_value(payload, "customer_name", MISSING))
    short_name = str(get_value(payload, "customer_short_name", customer_name))
    title = f"{short_name}｜影刀项目Review"
    target_dir = output_dir or Path(str(get_value(payload, "output_dir", "outputs/annual_review_reports")))
    if not target_dir.is_absolute():
        target_dir = target_dir.resolve()
    target_dir.mkdir(parents=True, exist_ok=True)
    report_path = target_dir / f"{safe_filename(short_name)}-annual-review-report.md"
    report = render_report(payload, report_date)
    report_path.write_text(report, encoding="utf-8")

    warnings: list[str] = []
    if not as_list(get_value(payload, "product_update_blocks")):
        warnings.append("product_update_blocks 缺失，已保留通用产品更新结构并标记可补充。")
    if get_value(payload, "customer_category") not in CATEGORY_FOCUS:
        warnings.append("customer_category 缺失或不在预期枚举内，报告未重新判断客户分类。")
    if not as_list(get_value(payload, "scoring_reasons")):
        warnings.append("scoring_reasons 缺失，健康度判断中的核心原因已标记待补充。")

    return {
        "skill_name": SKILL_NAME,
        "success": True,
        "customer_name": customer_name,
        "customer_category": get_value(payload, "customer_category", ""),
        "output_files": [
            {
                "type": "annual_review_report",
                "format": "markdown",
                "path": str(report_path.resolve()),
                "display_name": title,
            }
        ],
        "report_summary": build_summary(payload, title, report_path),
        "missing_fields": missing_fields(payload),
        "warnings": warnings,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate renewal annual review Markdown reports.")
    parser.add_argument("--input", required=True, type=Path, help="Path to one customer JSON object or an array.")
    parser.add_argument("--output", required=True, type=Path, help="Path for the structured JSON result.")
    parser.add_argument("--report-output-dir", type=Path, default=None, help="Override report Markdown output directory.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    with args.input.open("r", encoding="utf-8-sig") as handle:
        raw = json.load(handle)

    if isinstance(raw, list):
        result: Any = [generate_report(item, args.report_output_dir) for item in raw]
    elif isinstance(raw, dict):
        result = generate_report(raw, args.report_output_dir)
    else:
        raise ValueError("Input JSON must be a customer object or an array of customer objects.")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
