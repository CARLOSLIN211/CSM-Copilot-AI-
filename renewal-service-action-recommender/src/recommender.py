"""Deterministic service action recommendations for renewal customers."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any


RULES_PATH = Path(__file__).resolve().parents[1] / "config" / "rules.json"
FIELD_REF_PATTERN = re.compile(r"\b(metrics|csm_inputs)\.([A-Za-z_][A-Za-z0-9_]*)\b")
PRIORITY_RANK = {"高": 0, "中": 1, "低": 2}
EXPANSION_SIGNAL_FIELDS = (
    "has_expansion_signal",
    "has_new_department_interest",
    "has_new_scenario_interest",
    "has_new_function_interest",
    "has_ai_interest",
)
RULE_SET_BY_CUSTOMER_TYPE = {
    "风险客户": "risk_customer_rules",
    "平续客户": "flat_renewal_customer_rules",
    "增购客户": "expansion_customer_rules",
}
PERCENT_FIELDS = {
    "advanced_account_saturation",
    "formal_run_ratio",
    "unattended_ratio",
    "normal_end_rate",
    "abnormal_or_cancel_ratio",
    "robot_resource_saturation",
}
HOUR_FIELDS = {"monthly_formal_run_hours", "half_year_formal_run_hours", "max_single_app_run_hours"}
COUNT_FIELDS = {
    "active_app_count",
    "new_app_count",
    "scheduled_robot_account_count",
    "total_advanced_account_count",
}
MATERIAL_PURPOSES = {
    "QBR": "用于向客户证明当前自动化使用价值和续费合理性。",
    "ROI_PROOF": "用于量化节省人天、FTE 提升或扩容收益。",
    "CASE_PACKAGE": "用于结合行业案例启发客户新场景。",
    "BUSINESS_PROPOSAL": "用于支持销售准备续费或升级商务方案。",
    "ABNORMAL_APP_GOVERNANCE_LIST": "用于排查和治理影响续费体验的异常应用。",
    "EXPANSION_OPPORTUNITY_CARD": "用于记录客户扩张需求、场景、预算和销售跟进信息。",
    "RENEWAL_PROCESS_CHECKLIST": "用于确认续费联系人、采购流程、预算审批和到期时间。",
    "CUSTOMER_JOURNEY_RECORD": "用于复盘拜访、培训、项目推进和关键人变化。",
    "ACCOUNT_USAGE_DETAIL": "用于证明账号资源使用情况和扩容依据。",
    "TOP_APP_VALUE_PROOF": "用于包装高价值应用案例和续费价值。",
    "KEY_PERSON_COMMUNICATION_SCRIPT": "用于与客户关键人确认目标、痛点和阻塞点。",
    "EXPANSION_PLAN_PACKAGE": "用于设计跨部门、集团复制或资源扩容方案。",
    "AI_AUTOMATION_PILOT_PLAN": "用于设计 AI 自动化试点和能力介绍。",
}
MATERIAL_ALIASES = {
    "行业场景案例包": "CASE_PACKAGE",
    "行业案例包": "CASE_PACKAGE",
    "历史商务方案": "BUSINESS_PROPOSAL",
    "商务方案": "BUSINESS_PROPOSAL",
    "续费流程确认清单": "RENEWAL_PROCESS_CHECKLIST",
    "客户旅程记录": "CUSTOMER_JOURNEY_RECORD",
    "账号使用明细": "ACCOUNT_USAGE_DETAIL",
    "异常应用治理清单": "ABNORMAL_APP_GOVERNANCE_LIST",
    "TOP 异常应用明细": "ABNORMAL_APP_GOVERNANCE_LIST",
    "高价值应用案例": "TOP_APP_VALUE_PROOF",
    "TOP 应用价值证明": "TOP_APP_VALUE_PROOF",
    "客户关键人沟通提纲": "KEY_PERSON_COMMUNICATION_SCRIPT",
    "高层回访提纲": "KEY_PERSON_COMMUNICATION_SCRIPT",
    "增购机会卡": "EXPANSION_OPPORTUNITY_CARD",
    "账号扩容方案": "EXPANSION_PLAN_PACKAGE",
    "跨部门扩展方案": "EXPANSION_PLAN_PACKAGE",
    "集团复制方案": "EXPANSION_PLAN_PACKAGE",
    "AI 能力介绍材料": "AI_AUTOMATION_PILOT_PLAN",
}


@dataclass
class RuleEvaluation:
    hit: bool
    missing_fields: list[str]


def recommend_service_actions(payload: dict[str, Any]) -> dict[str, Any]:
    rules_config = _load_rules()
    customer_type = payload.get("customer_type", "")
    selected_rule_set = RULE_SET_BY_CUSTOMER_TYPE.get(customer_type)
    selected_rules = rules_config.get(selected_rule_set, []) if selected_rule_set else []
    material_config = payload.get("material_template_config") or {}
    data_gap: list[dict[str, str]] = []
    trigger_items: list[dict[str, Any]] = []

    for rule in selected_rules:
        evaluation = _evaluate_rule(rule, payload)
        if evaluation.missing_fields:
            for field in evaluation.missing_fields:
                _add_gap(
                    data_gap,
                    field,
                    f"无法判断规则 {rule['rule_id']}：{rule['trigger_indicator']}。",
                )
            continue
        if not evaluation.hit:
            continue
        trigger_items.append(_build_trigger_action_item(rule, payload, material_config))

    _record_observability_gaps(payload, data_gap)
    display_customer_type = _display_customer_type(payload)
    service_mode = _service_mode(customer_type, display_customer_type, payload)
    trigger_items = _adjust_priority_for_expiry(trigger_items, payload)
    service_suggestions = _build_service_suggestions(trigger_items, payload, display_customer_type)

    output = {
        "customer_name": payload.get("customer_name", ""),
        "customer_stage_desc": _customer_stage_desc(payload),
        "health_score": payload.get("health_score"),
        "original_customer_type": customer_type,
        "display_customer_type": display_customer_type,
        "service_mode": service_mode,
        "core_metrics": _core_metrics(payload),
        "current_situation": _current_situation(display_customer_type, trigger_items),
        "trigger_action_items": trigger_items,
        "service_suggestions": service_suggestions,
        "materials_to_prepare": _materials_to_prepare(trigger_items, material_config),
        "risk_or_opportunity_notes": _risk_or_opportunity_notes(display_customer_type, payload, trigger_items),
        "data_gap": data_gap,
        "next_step": _next_step(service_mode, payload, service_suggestions),
    }
    return output


def _load_rules() -> dict[str, list[dict[str, Any]]]:
    with RULES_PATH.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _evaluate_rule(rule: dict[str, Any], payload: dict[str, Any]) -> RuleEvaluation:
    condition = rule["condition"]
    missing_fields = _missing_condition_fields(condition, payload)
    if missing_fields:
        return RuleEvaluation(hit=False, missing_fields=missing_fields)
    expression = _to_python_expression(condition)
    context = {
        "metrics": _namespace(payload.get("metrics") or {}),
        "csm_inputs": _namespace(payload.get("csm_inputs") or {}),
    }
    return RuleEvaluation(hit=bool(eval(expression, {"__builtins__": {}}, context)), missing_fields=[])


def _missing_condition_fields(condition: str, payload: dict[str, Any]) -> list[str]:
    missing: list[str] = []
    for section, field in FIELD_REF_PATTERN.findall(condition):
        value = (payload.get(section) or {}).get(field)
        if value is None or value == "":
            full_name = f"{section}.{field}"
            if full_name not in missing:
                missing.append(full_name)
    return missing


def _to_python_expression(condition: str) -> str:
    expression = condition
    expression = re.sub(r"\bAND\b", "and", expression)
    expression = re.sub(r"\bOR\b", "or", expression)
    expression = re.sub(r"\bIN\b", "in", expression)
    expression = re.sub(r"\btrue\b", "True", expression)
    expression = re.sub(r"\bfalse\b", "False", expression)
    return expression


def _namespace(values: dict[str, Any]) -> SimpleNamespace:
    return SimpleNamespace(**values)


def _build_trigger_action_item(
    rule: dict[str, Any],
    payload: dict[str, Any],
    material_config: dict[str, str],
) -> dict[str, Any]:
    materials = [
        {"material_name": material, "template_link": _template_link(material, material_config)}
        for material in rule["materials"]
    ]
    return {
        "source_rule_id": rule["rule_id"],
        "trigger_indicator": rule["trigger_indicator"],
        "actual_value": _actual_value(rule, payload),
        "customer_situation": rule["customer_situation"],
        "recommended_action": rule["recommended_action"],
        "owner": rule["owner"],
        "priority": rule["priority"],
        "materials": materials,
    }


def _actual_value(rule: dict[str, Any], payload: dict[str, Any]) -> str:
    refs = FIELD_REF_PATTERN.findall(rule["condition"])
    if not refs:
        return "数据缺失"
    for section, field in refs:
        value = (payload.get(section) or {}).get(field)
        if value is not None and value != "":
            return _format_field_value(field, value)
    return "数据缺失"


def _format_field_value(field: str, value: Any) -> str:
    if isinstance(value, bool):
        return "是" if value else "否"
    if field in PERCENT_FIELDS and isinstance(value, (int, float)):
        return f"{value:.0%}"
    if field in HOUR_FIELDS and isinstance(value, (int, float)):
        return f"{value:g} 小时"
    if field in COUNT_FIELDS and isinstance(value, (int, float)):
        return f"{value:g} 个"
    return str(value)


def _display_customer_type(payload: dict[str, Any]) -> str:
    customer_type = payload.get("customer_type", "")
    if customer_type == "增购客户" and not _has_expansion_signal(payload):
        return "增购潜力客户"
    return customer_type


def _service_mode(customer_type: str, display_customer_type: str, payload: dict[str, Any]) -> str:
    if customer_type == "风险客户":
        return "价值恢复"
    if customer_type == "平续客户":
        return "稳定平续"
    if display_customer_type == "增购潜力客户":
        return "增购孵化"
    if customer_type == "增购客户":
        return "增购推进"
    return "待确认"


def _has_expansion_signal(payload: dict[str, Any]) -> bool:
    csm_inputs = payload.get("csm_inputs") or {}
    return any(csm_inputs.get(field) is True for field in EXPANSION_SIGNAL_FIELDS)


def _adjust_priority_for_expiry(items: list[dict[str, Any]], payload: dict[str, Any]) -> list[dict[str, Any]]:
    days = payload.get("days_to_expire")
    if not isinstance(days, (int, float)) or days > 30 or payload.get("customer_type") != "风险客户":
        return items
    adjusted: list[dict[str, Any]] = []
    for item in items:
        copied = dict(item)
        if copied["priority"] in {"中", "低"}:
            copied["priority"] = "高"
        adjusted.append(copied)
    return adjusted


def _build_service_suggestions(
    trigger_items: list[dict[str, Any]],
    payload: dict[str, Any],
    display_customer_type: str,
) -> list[dict[str, Any]]:
    sorted_items = sorted(
        trigger_items,
        key=lambda item: (
            PRIORITY_RANK.get(item["priority"], 9),
            _expiry_keyword_rank(item, payload),
            item["source_rule_id"],
        ),
    )
    suggestions: list[dict[str, Any]] = []
    seen_actions: dict[str, dict[str, Any]] = {}
    for item in sorted_items:
        action = _suggestion_action(item, display_customer_type)
        if action in seen_actions:
            existing = seen_actions[action]
            existing["source_rule_ids"].append(item["source_rule_id"])
            existing["source_trigger_indicators"].append(item["trigger_indicator"])
            continue
        suggestion = {
            "action": action,
            "source_rule_ids": [item["source_rule_id"]],
            "source_trigger_indicators": [item["trigger_indicator"]],
            "owner": item["owner"],
            "priority": item["priority"],
            "reason": item["customer_situation"],
            "expected_output": _expected_output(item, display_customer_type),
        }
        seen_actions[action] = suggestion
        suggestions.append(suggestion)
        if len(suggestions) >= 5:
            break
    return suggestions


def _suggestion_action(item: dict[str, Any], display_customer_type: str) -> str:
    action = item["recommended_action"]
    if display_customer_type == "增购潜力客户":
        return f"先进行增购孵化：{action}；补充明确扩张需求后再进入强增购推进。"
    return action


def _expected_output(item: dict[str, Any], display_customer_type: str) -> str:
    if display_customer_type == "增购潜力客户":
        return "形成扩张信号验证记录、潜在场景清单和后续孵化计划。"
    if "异常" in item["trigger_indicator"]:
        return "形成异常应用清单、修复优先级和客户沟通口径。"
    if "续费" in item["recommended_action"] or "采购" in item["recommended_action"]:
        return "确认续费联系人、采购流程、预算审批节点和预计续费时间。"
    if "ROI" in item["recommended_action"] or "QBR" in item["recommended_action"]:
        return "形成可用于续费沟通的价值证明材料。"
    if "增购" in item["recommended_action"] or "扩容" in item["recommended_action"]:
        return "形成增购机会卡、扩容依据和销售跟进信息。"
    return "形成责任人明确、材料齐备、可进入下一步跟进的服务动作记录。"


def _expiry_keyword_rank(item: dict[str, Any], payload: dict[str, Any]) -> int:
    days = payload.get("days_to_expire")
    if not isinstance(days, (int, float)) or days > 30:
        return 1
    text = f"{item['trigger_indicator']} {item['recommended_action']} {' '.join(m['material_name'] for m in item['materials'])}"
    urgent_keywords = ("续费", "采购", "预算", "关键人", "联系人", "风险", "挽回")
    return 0 if any(keyword in text for keyword in urgent_keywords) else 1


def _materials_to_prepare(
    trigger_items: list[dict[str, Any]],
    material_config: dict[str, str],
) -> list[dict[str, str]]:
    output: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in trigger_items:
        for material in item["materials"]:
            name = material["material_name"]
            if name in seen:
                continue
            seen.add(name)
            output.append(
                {
                    "material_name": name,
                    "purpose": _material_purpose(name),
                    "template_link": _template_link(name, material_config),
                }
            )
            if len(output) >= 6:
                return output
    return output


def _template_link(material_name: str, material_config: dict[str, str]) -> str:
    if material_name in material_config:
        return material_config.get(material_name) or ""
    alias = MATERIAL_ALIASES.get(material_name)
    if alias:
        return material_config.get(alias) or ""
    return ""


def _material_purpose(material_name: str) -> str:
    if material_name in MATERIAL_PURPOSES:
        return MATERIAL_PURPOSES[material_name]
    alias = MATERIAL_ALIASES.get(material_name)
    if alias and alias in MATERIAL_PURPOSES:
        return MATERIAL_PURPOSES[alias]
    return "用于支撑对应服务动作的执行、沟通或复盘。"


def _core_metrics(payload: dict[str, Any]) -> list[dict[str, str]]:
    metrics = payload.get("metrics") or {}
    candidates = [
        ("advanced_account_saturation", "高级账号饱和度"),
        ("monthly_formal_run_hours", "单月正式运行时长"),
        ("formal_run_ratio", "正式运行时长 / 总运行时长"),
        ("unattended_ratio", "无人值守占比"),
        ("normal_end_rate", "正常结束率"),
        ("active_app_count", "活跃应用数量"),
    ]
    output: list[dict[str, str]] = []
    for field, name in candidates:
        if field not in metrics or metrics[field] is None:
            continue
        output.append(
            {
                "name": name,
                "value": _format_field_value(field, metrics[field]),
                "interpretation": _metric_interpretation(field, metrics[field]),
            }
        )
    return output[:6]


def _metric_interpretation(field: str, value: Any) -> str:
    if not isinstance(value, (int, float)):
        return "可作为服务判断辅助信息。"
    if field == "advanced_account_saturation":
        return "账号资源接近饱和。" if value >= 0.9 else "账号资源利用不足。" if value < 0.5 else "账号资源使用较稳定。"
    if field == "monthly_formal_run_hours":
        return "已形成较稳定生产使用。" if value > 300 else "正式生产使用不足。" if value < 30 else "存在一定生产使用基础。"
    if field == "formal_run_ratio":
        return "运行主要来自正式生产环境。" if value >= 0.7 else "正式生产化占比仍需提升。"
    if field == "unattended_ratio":
        return "自动化成熟度较高。" if value > 0.7 else "无人值守成熟度不足。" if value < 0.3 else "无人值守使用处于过渡阶段。"
    if field == "normal_end_rate":
        return "运行稳定性较好。" if value > 0.7 else "运行稳定性存在风险。"
    if field == "active_app_count":
        return "应用覆盖面较广。" if value > 70 else "应用覆盖面仍有提升空间。"
    return "可作为服务判断辅助信息。"


def _current_situation(display_customer_type: str, trigger_items: list[dict[str, Any]]) -> dict[str, Any]:
    summary_by_type = {
        "风险客户": "客户当前存在使用深度不足、价值感知弱或服务触达不足的问题，需要先恢复客户对自动化价值的认知，再推进续费。",
        "平续客户": "客户已具备较稳定的生产使用基础，当前服务重点是证明价值、确认续费流程，并排查隐性续费风险。",
        "增购客户": "客户当前使用深度较高，部分资源接近饱和，并出现扩张信号，适合从续费保障进一步升级为增购推进。",
        "增购潜力客户": "客户数据表现健康，但缺少明确新增部门、新场景、新功能或 AI 需求信号，当前更适合进行增购孵化，而不是直接推进增购。",
    }
    return {
        "summary": summary_by_type.get(display_customer_type, "客户类型待确认，需要先补齐关键字段后再生成服务判断。"),
        "reasons": [item["customer_situation"] for item in trigger_items[:5]],
    }


def _risk_or_opportunity_notes(
    display_customer_type: str,
    payload: dict[str, Any],
    trigger_items: list[dict[str, Any]],
) -> list[str]:
    notes: list[str] = []
    if display_customer_type == "增购潜力客户":
        notes.append("数据健康，但缺少明确扩张信号，暂不建议直接进入增购推进。")
    days = payload.get("days_to_expire")
    if isinstance(days, (int, float)) and days <= 30:
        notes.append("客户到期时间已进入 30 天内，服务动作需要优先收敛到续费闭环和风险闭环。")
    if not trigger_items:
        notes.append("当前规则未命中，建议检查 customer_type、metrics 和 csm_inputs 是否完整。")
    return notes


def _record_observability_gaps(payload: dict[str, Any], data_gap: list[dict[str, str]]) -> None:
    metrics = payload.get("metrics") or {}
    observability_impacts = {
        "metrics.normal_end_rate": "无法判断应用运行稳定性，可能影响风险排查或续费价值证明。",
        "metrics.robot_resource_saturation": "无法判断机器人资源是否接近饱和，可能影响扩容或调度优化建议。",
    }
    for field, impact in observability_impacts.items():
        _, metric_name = field.split(".")
        if metric_name not in metrics or metrics.get(metric_name) in {None, ""}:
            _add_gap(data_gap, field, impact)


def _next_step(service_mode: str, payload: dict[str, Any], suggestions: list[dict[str, Any]]) -> str:
    if not suggestions:
        return "先补齐缺失字段或复核客户分类，再重新生成服务动作建议。"
    days = payload.get("days_to_expire")
    if isinstance(days, (int, float)) and days <= 30:
        return "优先执行最高优先级动作，并在 3 个工作日内完成续费联系人、采购流程、预算审批和风险闭环确认。"
    if service_mode == "价值恢复":
        return "先执行价值恢复和风险排查动作，再进入续费商务推进。"
    if service_mode == "稳定平续":
        return "准备 QBR、ROI 或续费流程材料，推动续费路径确认。"
    if service_mode == "增购孵化":
        return "先补充明确扩张信号，再决定是否升级为增购推进。"
    if service_mode == "增购推进":
        return "拉通 CSM、TS 与销售，形成增购机会卡、扩容依据和商务跟进计划。"
    return "按最高优先级服务建议推进，并持续补齐数据缺口。"


def _customer_stage_desc(payload: dict[str, Any]) -> str:
    stage = payload.get("customer_stage") or "续费期"
    days = payload.get("days_to_expire")
    if isinstance(days, (int, float)):
        return f"{stage}，到期前 {int(days)} 天"
    return stage


def _add_gap(data_gap: list[dict[str, str]], field: str, impact: str) -> None:
    if any(item["field"] == field for item in data_gap):
        return
    data_gap.append({"field": field, "impact": impact})
