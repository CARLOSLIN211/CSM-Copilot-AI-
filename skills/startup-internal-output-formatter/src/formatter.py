"""Deterministic Markdown formatter for startup-period internal CSM output."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any


EMPTY_INPUT_MESSAGE = "无法生成启动期对内结构化输出：缺少客户基础信息、启动健康度评分结果和服务动作推荐结果。"

SITUATION_BY_DIAGNOSIS = {
    "未启动/账号未激活型": (
        "客户当前还没有形成有效启动，账号激活和正式运行都偏弱。",
        "当前问题不是使用深度不足，而是客户尚未真正进入产品验证和场景落地阶段。",
    ),
    "冷启动/低活跃预警型": (
        "客户当前还没有形成有效启动，账号激活和正式运行都偏弱。",
        "当前问题不是使用深度不足，而是客户尚未真正进入产品验证和场景落地阶段。",
    ),
    "浅运行/验证未转生产型": (
        "客户已经开始学习和验证产品，但还没有形成稳定生产使用。",
        "当前问题不是没有启动，而是没有完成从“试用验证”到“生产上线”的转化。",
    ),
    "应用分散/场景未闭环型": (
        "客户已经创建了一定数量的应用，但活跃应用和深度应用占比不足。",
        "当前问题不是应用数量不够，而是缺少一个能持续运行、能体现业务价值的闭环场景。",
    ),
    "多场景分散待治理型": (
        "客户已经创建了一定数量的应用，但活跃应用和深度应用占比不足。",
        "当前问题不是应用数量不够，而是缺少一个能持续运行、能体现业务价值的闭环场景。",
    ),
    "稳定性不足/上线卡点型": (
        "客户已经进入实际运行阶段，但运行成功率和稳定性仍存在波动。",
        "当前问题不是客户没有使用意愿，而是关键卡点影响了客户持续上线的信心。",
    ),
    "业务价值未显性化型": (
        "客户已有一定使用基础，但业务价值尚未被清晰量化和呈现。",
        "当前问题不是单纯的运行数据不足，而是缺少能让客户内部认可的价值证明。",
    ),
    "生产化推进良好型": (
        "客户已具备较好的启动基础，并开始形成较稳定的生产化使用。",
        "当前重点不是基础启动，而是继续扩大场景覆盖、沉淀标杆案例和推动更深层使用。",
    ),
    "单场景稳定运行型": (
        "客户已具备较好的启动基础，并开始形成较稳定的生产化使用。",
        "当前重点不是基础启动，而是继续扩大场景覆盖、沉淀标杆案例和推动更深层使用。",
    ),
    "标杆扩散型": (
        "客户已具备较好的启动基础，并开始形成较稳定的生产化使用。",
        "当前重点不是基础启动，而是继续扩大场景覆盖、沉淀标杆案例和推动更深层使用。",
    ),
}

RISK_BY_DIAGNOSIS = {
    "未启动/账号未激活型": "如果客户长期停留在账号未激活和低运行状态，后续容易形成“买了但没人用”的启动失败风险。",
    "冷启动/低活跃预警型": "如果客户长期停留在账号未激活和低运行状态，后续容易形成“买了但没人用”的启动失败风险。",
    "浅运行/验证未转生产型": "如果继续停留在测试状态，客户无法感知明确业务价值，后续容易启动失败或使用中断。",
    "应用分散/场景未闭环型": "如果应用持续分散但没有稳定闭环场景，客户容易误以为产品价值有限，后续难以形成组织级推广。",
    "多场景分散待治理型": "如果应用持续分散但没有稳定闭环场景，客户容易误以为产品价值有限，后续难以形成组织级推广。",
    "稳定性不足/上线卡点型": "如果关键运行卡点不及时解决，客户可能将问题归因于产品不稳定，从而影响上线信心和后续使用意愿。",
    "业务价值未显性化型": "如果使用价值长期无法被量化呈现，客户内部难以形成继续投入和扩散使用的共识。",
    "生产化推进良好型": "如果不及时沉淀价值和扩展路径，客户可能停留在单点使用，影响后续组织级推广。",
    "单场景稳定运行型": "如果不及时沉淀价值和扩展路径，客户可能停留在单点使用，影响后续组织级推广。",
    "标杆扩散型": "如果不及时沉淀价值和扩展路径，客户可能停留在单点使用，影响后续组织级推广。",
}


def format_startup_internal_output(payload: dict[str, Any] | None, today: date | None = None) -> str:
    if not isinstance(payload, dict) or not payload:
        return EMPTY_INPUT_MESSAGE

    today = today or date.today()
    profile = _first_dict(payload, "customer_profile", "customerProfile")
    health = _first_dict(payload, "startup_health_result", "healthScoreResult", "health_score_result")
    metrics = _merge_dicts(_first_dict(payload, "key_metrics", "keyMetrics"), _first_dict(payload, "operationData", "operation_data"))
    current_situation = _first_dict(payload, "current_situation", "currentSituation")
    risk_summary = _first_dict(payload, "risk_summary", "riskSummary")
    ticket_summary = _first_dict(payload, "ticket_summary", "ticketSummary", "ticketData", "ticket_data")

    diagnosis_type = _diagnosis_type(payload, health, metrics, current_situation, ticket_summary)
    customer_name = _customer_name(payload, profile)
    stage_text = _stage_text(payload, profile, today)
    health_text, health_label = _health_text(payload, health)
    diagnosis_label = _diagnosis_label(diagnosis_type)
    sections = [
        _header_section(customer_name, stage_text, health_text, diagnosis_type, diagnosis_label),
        f"## 👤 客户名称\n{customer_name}",
        f"## 📍 客户阶段\n{stage_text}",
        f"## 🚦 启动健康度\n{health_label} {health_text}",
        f"## 🧭 诊断类型\n{diagnosis_label} {diagnosis_type}。",
        _key_data_section(payload, health, metrics),
        _current_situation_section(current_situation, diagnosis_type),
        _risk_section(risk_summary, diagnosis_type),
        _ticket_section(ticket_summary),
        _actions_section(payload),
        _materials_section(payload),
    ]
    return "\n\n".join(sections)


def _header_section(customer_name: str, stage_text: str, health_text: str, diagnosis_type: str, diagnosis_label: str) -> str:
    return (
        f"# 📊 {customer_name} - 启动期对内结构化结论\n\n"
        f"> **客户阶段：** {stage_text}  \n"
        f"> **启动健康度：** {_health_label_from_text(health_text)} {health_text}  \n"
        f"> **诊断类型：** {diagnosis_label} {diagnosis_type}。  \n"
        f"> **报告用途：** CSM / TS 内部启动判断、风险处理与服务动作协同"
    )


def _customer_name(payload: dict[str, Any], profile: dict[str, Any]) -> str:
    name = _string(
        _pick(profile, "customer_name", "customerName", "organizationName", "organization_name")
        or _pick(payload, "customer_name", "customerName", "organization_name", "organizationName")
        or _pick(profile, "customer_short_name", "customerShortName")
        or _pick(payload, "customer_short_name", "customerShortName")
    )
    return name or "未识别客户名称"


def _stage_text(payload: dict[str, Any], profile: dict[str, Any], today: date) -> str:
    signed_days = _number(_pick(profile, "signed_days", "signedDays") or _pick(payload, "signed_days", "signedDays", "days_since_contract_start"))
    contract_start = _string(_pick(profile, "contract_start_date", "contractStartDate") or _pick(payload, "contract_start_date", "contractStartDate"))

    if signed_days is None and contract_start:
        signed_days = _days_since(contract_start, today)

    if signed_days is None:
        stage_text = "启动期客户，签约天数暂缺。"
    else:
        stage_text = f"签约后第{int(signed_days)}天，启动期客户。"
        if signed_days > 90:
            stage_text = f"{stage_text}\n当前客户已超过标准启动期周期，建议确认是否仍按启动期策略跟进。"
    return stage_text


def _health_text(payload: dict[str, Any], health: dict[str, Any]) -> tuple[str, str]:
    score = _number(_pick(health, "startup_health_score", "startupHealthScore", "total_score", "totalScore") or _pick(payload, "startup_health_score", "startupHealthScore", "total_score", "totalScore"))
    if score is None:
        return "暂无评分，需先完成启动健康度评分。", "⚪"
    level = _string(_pick(health, "startup_health_level", "startupHealthLevel", "health_level", "healthLevel") or _pick(payload, "startup_health_level", "startupHealthLevel", "health_level", "healthLevel"))
    if not level:
        level = _health_level_from_score(score)
    return f"{_format_number(score)}分，{level}。", _health_label(score, level)


def _diagnosis_type(
    payload: dict[str, Any],
    health: dict[str, Any],
    metrics: dict[str, Any],
    current_situation: dict[str, Any],
    ticket_summary: dict[str, Any],
) -> str:
    diagnosis = _string(
        _pick(health, "diagnosis_type", "diagnosisType")
        or _nested(payload, ["diagnosis", "type"])
        or _pick(payload, "diagnosis_type", "diagnosisType")
    )
    if diagnosis:
        return diagnosis
    return _infer_diagnosis(metrics, current_situation, ticket_summary)


def _key_data_section(payload: dict[str, Any], health: dict[str, Any], metrics: dict[str, Any]) -> str:
    reasons = _string_list(
        _pick(health, "score_reasons", "scoreReasons", "key_findings", "keyFindings")
        or _pick(payload, "score_reasons", "scoreReasons", "key_findings", "keyFindings")
    )
    if not reasons:
        reasons = _metric_judgements(metrics)
    if not reasons:
        reasons = ["关键数据暂缺，需补齐启动健康度评分依据。"]
    return "## 📌 关键数据\n" + "\n".join(f"{index}. {_sentence(item)}" for index, item in enumerate(reasons[:5], start=1))


def _current_situation_section(current_situation: dict[str, Any], diagnosis_type: str) -> str:
    summary = _string(_pick(current_situation, "summary"))
    judgement = _string(_pick(current_situation, "core_judgement", "coreJudgement", "keyJudgement"))
    if not summary or not judgement:
        fallback_summary, fallback_judgement = SITUATION_BY_DIAGNOSIS.get(diagnosis_type, SITUATION_BY_DIAGNOSIS["浅运行/验证未转生产型"])
        summary = summary or fallback_summary
        judgement = judgement or fallback_judgement
    return f"## 🧩 客户当前情况\n{_sentence(summary)}\n{_sentence(judgement)}"


def _risk_section(risk_summary: dict[str, Any], diagnosis_type: str) -> str:
    risk = _string(_pick(risk_summary, "main_risk", "mainRisk"))
    if not risk:
        risk = RISK_BY_DIAGNOSIS.get(diagnosis_type, RISK_BY_DIAGNOSIS["浅运行/验证未转生产型"])
    return f"## ⚠️ 主要风险\n{_risk_label(diagnosis_type)} {_sentence(risk)}"


def _ticket_section(ticket_summary: dict[str, Any]) -> str:
    if not ticket_summary:
        return "## 🛠️ 工单进线频率\n⚪ 暂无工单进线数据，建议结合工单系统进一步确认客户是否存在未暴露卡点。"

    users = _string_list(_pick(ticket_summary, "high_frequency_users", "highFrequencyUsers"))
    user_text = "、".join(users) if users else "暂未识别"
    count = _pick(ticket_summary, "ticket_count", "ticketCount", "openTicketCount")
    count_text = f"{_format_number(_number(count))}次" if _number(count) is not None else "暂缺"
    avg_time = _string(_pick(ticket_summary, "average_ticket_resolution_time", "averageTicketResolutionTime", "averageTicketTime"))
    avg_text = avg_time or "暂缺"

    lines = [f"## 🛠️ 工单进线频率\n{_ticket_label(ticket_summary)} 高频人员：{user_text}；进线次数：{count_text}；平均进线时长：{avg_text}。"]
    issues = _string_list(_pick(ticket_summary, "main_ticket_issues", "mainTicketIssues", "mainIssueTypes"))
    if issues:
        lines.append(f"主要问题集中在：{'、'.join(issues)}。")
    return "\n".join(lines)


def _actions_section(payload: dict[str, Any]) -> str:
    raw_actions = _pick(payload, "csm_priority_actions", "csmPriorityActions")
    actions = [_action_text(item) for item in _as_list(raw_actions)]
    actions = [item for item in actions if item]
    if not actions:
        return "## 🎯 CSM优先动作\n⚪ 暂无推荐动作，需先调用启动期服务动作推荐 Skill。"
    return "## 🎯 CSM优先动作\n" + "\n".join(f"{index}. 🔴 {_sentence(action)}" for index, action in enumerate(actions[:5], start=1))


def _materials_section(payload: dict[str, Any]) -> str:
    raw_materials = (
        _pick(payload, "recommended_materials", "recommendedMaterials")
        or _nested(payload, ["material_retrieval_result", "matched_materials"])
        or _nested(payload, ["materialRetrievalResult", "matchedMaterials"])
    )
    materials = [_material_text(item) for item in _as_list(raw_materials)]
    materials = [item for item in materials if item]
    if not materials:
        return "## 📦 推荐弹药包\n⚪ 暂无匹配材料，建议先调用材料检索 Skill。"
    return "## 📦 推荐弹药包\n" + "\n".join(f"- 🟢 {item}" for item in materials)


def _infer_diagnosis(metrics: dict[str, Any], current_situation: dict[str, Any], ticket_summary: dict[str, Any]) -> str:
    activation = _ratio(_pick(metrics, "account_activation_rate", "accountActivationRate"))
    activity = _ratio(_pick(metrics, "account_activity_rate", "accountActivityRate"))
    monthly_hours = _number(_pick(metrics, "monthly_formal_run_hours", "monthlyFormalRunHours"))
    active_app_count = _number(_pick(metrics, "active_application_count", "activeApplicationCount", "activeAppCount"))
    active_app_ratio = _ratio(_pick(metrics, "active_application_ratio", "activeApplicationRatio", "activeAppRatio"))
    deep_app_ratio = _ratio(_pick(metrics, "deep_application_ratio", "deepApplicationRatio", "deepAppRatio"))
    success_rate = _ratio(_pick(metrics, "production_success_rate", "productionSuccessRate", "normalRunRatio"))
    ticket_count = _number(_pick(ticket_summary, "ticket_count", "ticketCount", "openTicketCount"))
    situation_text = f"{_pick(current_situation, 'summary') or ''}{_pick(current_situation, 'core_judgement', 'coreJudgement') or ''}"

    if (activation is not None and activation < 0.4) and (monthly_hours is None or monthly_hours < 10) and (active_app_count is None or active_app_count <= 1):
        return "未启动/账号未激活型"
    if (activation is not None and activation >= 0.4) and (monthly_hours is not None and monthly_hours < 50):
        return "浅运行/验证未转生产型"
    if (active_app_count is not None and active_app_count >= 3) and ((active_app_ratio is not None and active_app_ratio < 0.5) or (deep_app_ratio is not None and deep_app_ratio < 0.3)):
        return "应用分散/场景未闭环型"
    if (monthly_hours is not None and monthly_hours >= 50) and ((success_rate is not None and success_rate < 0.8) or (ticket_count is not None and ticket_count >= 8)):
        return "稳定性不足/上线卡点型"
    if "价值" in situation_text or "验收" in situation_text:
        return "业务价值未显性化型"
    if (activity is not None and activity >= 0.6) and (monthly_hours is not None and monthly_hours >= 80) and (success_rate is not None and success_rate >= 0.9):
        return "生产化推进良好型"
    return "浅运行/验证未转生产型"


def _metric_judgements(metrics: dict[str, Any]) -> list[str]:
    judgements: list[str] = []
    activation = _ratio(_pick(metrics, "account_activation_rate", "accountActivationRate"))
    activity = _ratio(_pick(metrics, "account_activity_rate", "accountActivityRate"))
    monthly_hours = _number(_pick(metrics, "monthly_formal_run_hours", "monthlyFormalRunHours"))
    active_ratio = _ratio(_pick(metrics, "active_application_ratio", "activeApplicationRatio", "activeAppRatio"))
    deep_ratio = _ratio(_pick(metrics, "deep_application_ratio", "deepApplicationRatio", "deepAppRatio"))
    success_rate = _ratio(_pick(metrics, "production_success_rate", "productionSuccessRate", "normalRunRatio"))
    stability_desc = _string(_pick(metrics, "run_stability_description", "runStabilityDescription"))

    if activation is not None or activity is not None:
        if activation is not None and activation >= 0.6 and (activity is None or activity < 0.5):
            judgements.append("账号激活度较高，但账号活跃度一般。")
        elif activation is not None and activation < 0.4:
            judgements.append("账号激活度偏低，客户尚未形成有效启动基础。")
        else:
            judgements.append("账号使用已有基础，但仍需关注持续活跃情况。")
    if monthly_hours is not None:
        if monthly_hours < 50:
            judgements.append("已创建应用，但月正式运行时长偏低。")
        else:
            judgements.append("月正式运行时长已有基础，需要继续确认是否形成稳定生产使用。")
    if active_ratio is not None and active_ratio < 0.5:
        judgements.append("活跃应用占比不足，说明当前应用尚未形成稳定使用。")
    if deep_ratio is not None and deep_ratio < 0.3:
        judgements.append("深度应用占比低，客户仍停留在浅层验证阶段。")
    if success_rate is not None:
        if success_rate < 0.8:
            suffix = f"，{stability_desc}" if stability_desc else ""
            judgements.append(f"生产成功率中等{suffix}，可能影响客户上线信心。")
        else:
            judgements.append("生产成功率较好，但仍需结合运行稳定性确认上线质量。")
    return judgements


def _first_dict(payload: dict[str, Any], *keys: str) -> dict[str, Any]:
    for key in keys:
        value = payload.get(key)
        if isinstance(value, dict):
            return value
    return {}


def _merge_dicts(*items: dict[str, Any]) -> dict[str, Any]:
    merged: dict[str, Any] = {}
    for item in items:
        merged.update(item)
    return merged


def _pick(mapping: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in mapping and mapping[key] not in (None, ""):
            return mapping[key]
    return None


def _nested(mapping: dict[str, Any], keys: list[str]) -> Any:
    current: Any = mapping
    for key in keys:
        if not isinstance(current, dict) or key not in current:
            return None
        current = current[key]
    return current


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def _string(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _string_list(value: Any) -> list[str]:
    result: list[str] = []
    for item in _as_list(value):
        text = _string(item)
        if text:
            result.append(text)
    return result


def _number(value: Any) -> float | None:
    if value in (None, ""):
        return None
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace("%", "")
    try:
        number = float(text)
    except ValueError:
        return None
    if isinstance(value, str) and "%" in value:
        return number / 100
    return number


def _ratio(value: Any) -> float | None:
    number = _number(value)
    if number is None:
        return None
    if number > 1 and number <= 100:
        return number / 100
    return number


def _format_number(value: float | None) -> str:
    if value is None:
        return "暂缺"
    if value.is_integer():
        return str(int(value))
    return f"{value:g}"


def _health_level_from_score(score: float) -> str:
    if score >= 80:
        return "优秀"
    if score >= 60:
        return "合格"
    if score >= 40:
        return "需关注"
    return "高风险"


def _health_label(score: float, level: str) -> str:
    if score >= 80 or level in {"优秀", "健康"}:
        return "🟢"
    if score >= 40 or level in {"合格", "需关注", "预警"}:
        return "🟡"
    return "🔴"


def _health_label_from_text(health_text: str) -> str:
    score = _number(health_text.split("分", 1)[0])
    if score is None:
        return "⚪"
    return _health_label(score, health_text)


def _diagnosis_label(diagnosis_type: str) -> str:
    if diagnosis_type in {"生产化推进良好型", "单场景稳定运行型", "标杆扩散型"}:
        return "🟢"
    if diagnosis_type in {"未启动/账号未激活型", "冷启动/低活跃预警型", "稳定性不足/上线卡点型"}:
        return "🔴"
    return "🟡"


def _risk_label(diagnosis_type: str) -> str:
    if _diagnosis_label(diagnosis_type) == "🟢":
        return "🟡"
    return _diagnosis_label(diagnosis_type)


def _ticket_label(ticket_summary: dict[str, Any]) -> str:
    level = _string(_pick(ticket_summary, "ticket_frequency_level", "ticketFrequencyLevel"))
    count = _number(_pick(ticket_summary, "ticket_count", "ticketCount", "openTicketCount"))
    if level in {"高频", "高"} or (count is not None and count >= 8):
        return "🔴"
    if level in {"中频", "中"} or (count is not None and count > 0):
        return "🟡"
    return "🟢"


def _sentence(text: str) -> str:
    text = _string(text)
    if not text:
        return text
    if text.endswith(("。", "！", "？", ".", "!", "?")):
        return text
    return f"{text}。"


def _days_since(contract_start: str, today: date) -> float | None:
    for fmt in ("%Y-%m-%d", "%Y/%m/%d"):
        try:
            start = datetime.strptime(contract_start[:10], fmt).date()
            return float((today - start).days)
        except ValueError:
            continue
    return None


def _action_text(item: Any) -> str:
    if isinstance(item, dict):
        return _string(_pick(item, "action", "title", "name"))
    return _string(item)


def _material_text(item: Any) -> str:
    if isinstance(item, dict):
        name = _string(_pick(item, "materialName", "material_name", "name", "title"))
        link = _string(_pick(item, "link", "url"))
        if name:
            return f"{name}：{link or '暂无链接'}"
        if link:
            return f"未识别资料名称：{link}"
        return ""
    name = _string(item)
    if name:
        return f"{name}：暂无链接"
    return ""
