"""Deterministic service action recommendations for startup-period customers."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


TS_ACTION_CODES = {
    "TS_STABILITY_INTERVENTION",
    "BUILD_TOP_ISSUE_LIST",
    "OPTIMIZE_CORE_SCENARIO_STABILITY",
}
ISSUE_TYPES_REQUIRING_TS = {"元素失效", "权限异常", "环境异常", "调度失败", "登录失败"}

DIAGNOSIS_ORDER = {
    "冷启动/低活跃预警型": [
        "RESTART_KICKOFF_MEETING",
        "CONFIRM_FIRST_MVP_SCENARIO",
        "BUILD_7_DAY_STARTUP_PLAN",
        "TS_STABILITY_INTERVENTION",
        "DEFINE_ACCEPTANCE_CRITERIA",
    ],
    "浅运行/验证未转生产型": [
        "FOCUS_MINIMUM_CLOSED_LOOP",
        "DEFINE_ACCEPTANCE_CRITERIA",
        "BUILD_7_DAY_STARTUP_PLAN",
        "BUILD_TOP_ISSUE_LIST",
        "TS_STABILITY_INTERVENTION",
    ],
    "多场景分散待治理型": [
        "APPLICATION_ASSET_INVENTORY",
        "FOCUS_MINIMUM_CLOSED_LOOP",
        "OPTIMIZE_CORE_SCENARIO_STABILITY",
        "DEFINE_ACCEPTANCE_CRITERIA",
        "DESIGN_SECOND_SCENARIO",
    ],
    "单场景稳定运行型": [
        "OPTIMIZE_CORE_SCENARIO_STABILITY",
        "SINGLE_SCENARIO_VALUE_REVIEW",
        "DESIGN_SECOND_SCENARIO",
        "DEFINE_ACCEPTANCE_CRITERIA",
        "APPLICATION_ASSET_INVENTORY",
    ],
    "标杆扩散型": [
        "STARTUP_VALUE_REVIEW",
        "CUSTOMER_CASE_STUDY",
        "CROSS_DEPARTMENT_EXPANSION",
        "SECOND_PHASE_OPPORTUNITY",
        "BEST_PRACTICE_SUMMARY",
    ],
}

ACTION_POOL = {
    "RESTART_KICKOFF_MEETING": {
        "action": "重新约启动会",
        "owner": "CSM",
        "deadline": "3天内",
        "expectedOutcome": "重新建立客户侧启动共识，明确业务负责人、使用负责人和上线节奏",
        "materials": ["启动会模板", "业务负责人确认清单"],
    },
    "CONFIRM_FIRST_MVP_SCENARIO": {
        "action": "确认首个MVP场景",
        "owner": "CSM+TS",
        "deadline": "3-5天内",
        "expectedOutcome": "确定一个可在短周期内跑通的最小闭环场景",
        "materials": ["MVP场景筛选表", "最小闭环场景模板"],
    },
    "BUILD_7_DAY_STARTUP_PLAN": {
        "action": "建立7天启动作战计划",
        "owner": "CSM",
        "deadline": "7天内",
        "expectedOutcome": "让客户从学习产品进入真实业务运行",
        "materials": ["7天启动作战计划"],
    },
    "FOCUS_MINIMUM_CLOSED_LOOP": {
        "action": "聚焦一个最小闭环场景",
        "owner": "CSM",
        "deadline": "3天内",
        "expectedOutcome": "避免客户停留在泛泛学习，明确第一个业务闭环",
        "materials": ["最小闭环场景模板", "场景价值确认表"],
    },
    "DEFINE_ACCEPTANCE_CRITERIA": {
        "action": "明确上线验收标准",
        "owner": "CSM+客户",
        "deadline": "5天内",
        "expectedOutcome": "让客户知道什么状态才算正式上线成功",
        "materials": ["上线验收准则", "上线SOP"],
    },
    "APPLICATION_ASSET_INVENTORY": {
        "action": "盘点已有应用资产",
        "owner": "CSM+TS",
        "deadline": "7天内",
        "expectedOutcome": "区分生产中、待上线、测试中、废弃、需重构应用",
        "materials": ["应用资产盘点表", "应用治理SOP"],
    },
    "DESIGN_SECOND_SCENARIO": {
        "action": "设计第二个场景上线路径",
        "owner": "CSM",
        "deadline": "15天内",
        "expectedOutcome": "从单场景使用进入多场景扩展",
        "materials": ["第二场景规划模板", "上下游流程扩展清单"],
    },
    "TS_STABILITY_INTERVENTION": {
        "action": "安排TS介入稳定性排查",
        "owner": "TS",
        "deadline": "1-3天内",
        "expectedOutcome": "快速定位影响生产运行的关键技术卡点",
        "materials": ["稳定性排查SOP", "异常应用治理清单"],
    },
    "BUILD_TOP_ISSUE_LIST": {
        "action": "建立TOP异常问题清单",
        "owner": "CSM+TS",
        "deadline": "3天内",
        "expectedOutcome": "明确影响客户上线的主要阻塞点",
        "materials": ["TOP问题复盘模板", "场景卡点排查表"],
    },
    "OPTIMIZE_CORE_SCENARIO_STABILITY": {
        "action": "优化核心场景稳定性",
        "owner": "TS",
        "deadline": "7天内",
        "expectedOutcome": "保障核心场景稳定进入生产运行",
        "materials": ["核心场景稳定性巡检表", "运行监控配置建议"],
    },
    "SINGLE_SCENARIO_VALUE_REVIEW": {
        "action": "做单场景价值复盘",
        "owner": "CSM",
        "deadline": "7天内",
        "expectedOutcome": "将运行数据转化为客户可感知的业务价值",
        "materials": ["单场景ROI测算模板", "价值复盘模板"],
    },
    "STARTUP_VALUE_REVIEW": {
        "action": "做启动期价值复盘",
        "owner": "CSM",
        "deadline": "15天内",
        "expectedOutcome": "总结启动期成果，为扩散和续费埋点",
        "materials": ["启动期价值复盘模板", "ROI证明模板"],
    },
    "CUSTOMER_CASE_STUDY": {
        "action": "沉淀客户案例",
        "owner": "CSM",
        "deadline": "15-30天内",
        "expectedOutcome": "形成可对内复用、对外传播的客户案例",
        "materials": ["客户案例访谈提纲", "标杆案例包装模板"],
    },
    "CROSS_DEPARTMENT_EXPANSION": {
        "action": "推动跨部门/多场景扩散",
        "owner": "CSM",
        "deadline": "30天内",
        "expectedOutcome": "从单部门使用扩展为组织级自动化建设",
        "materials": ["多部门扩散方案模板", "二期扩展机会卡"],
    },
    "SECOND_PHASE_OPPORTUNITY": {
        "action": "识别二期增购或续费机会",
        "owner": "CSM+商务",
        "deadline": "30天内",
        "expectedOutcome": "提前形成二期建设或续费推进线索",
        "materials": ["二期扩展机会卡", "商务机会确认表"],
    },
    "BEST_PRACTICE_SUMMARY": {
        "action": "沉淀启动期最佳实践",
        "owner": "CSM",
        "deadline": "15天内",
        "expectedOutcome": "形成可复制的启动路径、运行配置和客户内部推广素材",
        "materials": ["最佳实践总结模板", "启动期复盘清单"],
    },
}


@dataclass
class ActionHit:
    action_code: str
    strength: int
    reasons: list[str] = field(default_factory=list)
    fallback: bool = False


@dataclass
class NormalizedInput:
    customer_name: str
    signed_days: float | None
    current_stage: str
    startup_health_score: float | None
    health_level: str
    diagnosis_type: str
    startup_rate_score: float | None
    penetration_score: float | None
    stability_score: float | None
    operation_data: dict[str, Any]
    ticket_data: dict[str, Any]
    csm_subjective_risk: bool
    data_gap: list[dict[str, str]]


def recommend_startup_service_actions(payload: dict[str, Any]) -> dict[str, Any]:
    data = _normalize(payload)
    hits: dict[str, ActionHit] = {}

    _apply_total_score_rules(data, hits)
    _apply_startup_rate_rules(data, hits)
    _apply_penetration_rules(data, hits)
    _apply_stability_rules(data, hits)
    _apply_value_rules(data, hits)
    _apply_diagnosis_fallbacks(data, hits)

    scored_actions = [_build_action_output(hit, data) for hit in hits.values()]
    scored_actions.sort(key=lambda item: (-item["actionPriorityScore"], item["actionCode"]))

    csm_actions = [item for item in scored_actions if item["actionCode"] not in TS_ACTION_CODES][:5]
    ts_actions = [item for item in scored_actions if item["actionCode"] in TS_ACTION_CODES][:3]

    return {
        "customerName": data.customer_name,
        "currentStage": data.current_stage,
        "diagnosis": {
            "type": data.diagnosis_type,
            "keyJudgement": _diagnosis_judgement(data),
        },
        "serviceStrategy": {
            "priority": _strategy_priority(data.startup_health_score),
            "strategySummary": _strategy_summary(data, scored_actions),
        },
        "csmPriorityActions": csm_actions,
        "tsSupportActions": ts_actions,
        "recommendedMaterials": _recommended_materials(scored_actions),
        "fifteenDayPlan": _fifteen_day_plan(csm_actions, ts_actions),
        "dataGap": data.data_gap,
    }


def _normalize(payload: dict[str, Any]) -> NormalizedInput:
    customer_profile = payload.get("customerProfile") or {}
    health_result = payload.get("healthScoreResult") or {}
    score_breakdown = health_result.get("scoreBreakdown") or {}
    operation_data = dict(payload.get("operationData") or {})
    ticket_data = dict(payload.get("ticketData") or {})
    csm_inputs = payload.get("csmInputs") or payload.get("csm_inputs") or {}
    data_gap: list[dict[str, str]] = []

    calculation_details = payload.get("calculation_details") or {}
    if calculation_details:
        _fill_operation_from_startup_score(operation_data, calculation_details)

    organization_name = (
        customer_profile.get("organizationName")
        or payload.get("organization_name")
        or payload.get("customer_name")
        or ""
    )
    total_score = _number(health_result.get("startupHealthScore", payload.get("startupHealthScore", payload.get("total_score"))))
    startup_rate_score = _number(
        score_breakdown.get(
            "startupRateScore",
            _nested_number(payload, ["module_scores", "startup_rate", "score"]),
        )
    )
    penetration_score = _number(
        score_breakdown.get(
            "penetrationScore",
            _nested_number(payload, ["module_scores", "penetration", "score"]),
        )
    )
    stability_score = _number(
        score_breakdown.get(
            "stabilityScore",
            _nested_number(payload, ["module_scores", "stability", "score"]),
        )
    )

    for field_name, value in {
        "startupHealthScore": total_score,
        "startupRateScore": startup_rate_score,
        "penetrationScore": penetration_score,
        "stabilityScore": stability_score,
    }.items():
        if value is None:
            data_gap.append({"field": field_name, "impact": "无法触发对应分数阈值动作或计算完整优先级。"})

    return NormalizedInput(
        customer_name=organization_name,
        signed_days=_number(customer_profile.get("signedDays", payload.get("signedDays", payload.get("days_since_contract_start")))),
        current_stage=customer_profile.get("currentStage") or payload.get("customer_stage") or "启动期",
        startup_health_score=total_score,
        health_level=health_result.get("healthLevel") or payload.get("health_level") or "",
        diagnosis_type=health_result.get("diagnosisType") or payload.get("diagnosisType") or _infer_diagnosis(total_score, startup_rate_score, penetration_score, stability_score, operation_data),
        startup_rate_score=startup_rate_score,
        penetration_score=penetration_score,
        stability_score=stability_score,
        operation_data=operation_data,
        ticket_data=ticket_data,
        csm_subjective_risk=bool(csm_inputs.get("csmSubjectiveRisk", csm_inputs.get("csm_subjective_risk", payload.get("csm_subjective_risk", False)))),
        data_gap=data_gap,
    )


def _fill_operation_from_startup_score(operation_data: dict[str, Any], calculation_details: dict[str, Any]) -> None:
    account_details = calculation_details.get("account_details") or {}
    app_details = calculation_details.get("app_details") or {}
    stability_details = calculation_details.get("stability_details") or {}
    app_value_details = app_details.get("app_value_details") or []

    mapping = {
        "totalAdvancedAccountCount": account_details.get("total_advanced_accounts"),
        "activatedAdvancedAccountCount": account_details.get("activated_advanced_accounts"),
        "activeAdvancedAccountCount": account_details.get("active_advanced_accounts"),
        "activeAppCount": app_details.get("active_app_count"),
        "last15DaysAvgRunHours": stability_details.get("recent_15_days_avg_runtime_hours"),
    }
    for key, value in mapping.items():
        if key not in operation_data and value is not None:
            operation_data[key] = value
    if "deepAppCount" not in operation_data and app_value_details:
        operation_data["deepAppCount"] = sum(1 for app in app_value_details if app.get("is_effective_app") is True)
    if "monthlyFormalRunHours" not in operation_data and app_value_details:
        operation_data["monthlyFormalRunHours"] = sum(_number(app.get("monthly_formal_runtime_hours")) or 0 for app in app_value_details)
    if "topAppAccumulatedRunHours" not in operation_data and app_value_details:
        operation_data["topAppAccumulatedRunHours"] = max((_number(app.get("monthly_formal_runtime_hours")) or 0 for app in app_value_details), default=0)


def _apply_total_score_rules(data: NormalizedInput, hits: dict[str, ActionHit]) -> None:
    score = data.startup_health_score
    if score is None:
        return
    if score < 60:
        _add_hit(hits, "RESTART_KICKOFF_MEETING", 30, f"启动健康度总分 {score:g} 分，处于启动预警状态。")
        _add_hit(hits, "CONFIRM_FIRST_MVP_SCENARIO", 30, f"启动健康度总分 {score:g} 分，需要重选MVP场景。")
        _add_hit(hits, "BUILD_7_DAY_STARTUP_PLAN", 20, f"启动健康度总分 {score:g} 分，需要建立短周期启动计划。")
    elif score < 70:
        _add_hit(hits, "FOCUS_MINIMUM_CLOSED_LOOP", 20, f"启动健康度总分 {score:g} 分，处于勉强启动状态。")
        _add_hit(hits, "DEFINE_ACCEPTANCE_CRITERIA", 20, f"启动健康度总分 {score:g} 分，需要推动生产转化。")
    elif score < 80:
        _add_hit(hits, "APPLICATION_ASSET_INVENTORY", 10, f"启动健康度总分 {score:g} 分，适合进入应用治理和扩展准备。")
    elif score < 90:
        _add_hit(hits, "STARTUP_VALUE_REVIEW", 20, f"启动健康度总分 {score:g} 分，已进入健康启动区间。")
        _add_hit(hits, "DESIGN_SECOND_SCENARIO", 10, f"启动健康度总分 {score:g} 分，可设计第二场景。")
    else:
        _add_hit(hits, "STARTUP_VALUE_REVIEW", 20, f"启动健康度总分 {score:g} 分，属于优质启动。")
        _add_hit(hits, "CUSTOMER_CASE_STUDY", 20, f"启动健康度总分 {score:g} 分，存在标杆包装价值。")
        _add_hit(hits, "CROSS_DEPARTMENT_EXPANSION", 10, f"启动健康度总分 {score:g} 分，可推动跨部门扩散。")


def _apply_startup_rate_rules(data: NormalizedInput, hits: dict[str, ActionHit]) -> None:
    score = data.startup_rate_score
    if score is not None:
        if score < 16:
            _add_hit(hits, "RESTART_KICKOFF_MEETING", 30, f"启动率得分仅 {score:g} 分，属于严重未启动。")
        elif score < 24:
            _add_hit(hits, "CONFIRM_FIRST_MVP_SCENARIO", 20, f"启动率得分 {score:g} 分，客户启动偏低。")
            _add_hit(hits, "BUILD_7_DAY_STARTUP_PLAN", 20, f"启动率得分 {score:g} 分，需要7天作战计划。")
        elif score < 32:
            _add_hit(hits, "BUILD_7_DAY_STARTUP_PLAN", 10, f"启动率得分 {score:g} 分，已启动但活跃不足。")

    total_accounts = _number(data.operation_data.get("totalAdvancedAccountCount"))
    activated_accounts = _number(data.operation_data.get("activatedAdvancedAccountCount"))
    active_accounts = _number(data.operation_data.get("activeAdvancedAccountCount"))
    monthly_formal_hours = _number(data.operation_data.get("monthlyFormalRunHours"))
    last15_avg_hours = _number(data.operation_data.get("last15DaysAvgRunHours"))

    activation_rate = _safe_ratio(activated_accounts, total_accounts)
    if activation_rate is not None and activation_rate < 0.3:
        _add_hit(hits, "RESTART_KICKOFF_MEETING", 30, f"高级账号激活率仅 {activation_rate:.0%}，需要重新确认使用负责人和启动小组。")
    active_rate = _safe_ratio(active_accounts, total_accounts)
    if active_rate is not None and active_rate < 0.2:
        _add_hit(hits, "BUILD_7_DAY_STARTUP_PLAN", 20, f"高级账号活跃率仅 {active_rate:.0%}，需要建立正式运行目标。")
    if last15_avg_hours is not None and last15_avg_hours < 1:
        _add_hit(hits, "CONFIRM_FIRST_MVP_SCENARIO", 20, f"近15日平均运行时长仅 {last15_avg_hours:g} 小时，需要重选首个MVP场景。")
        _add_hit(hits, "BUILD_7_DAY_STARTUP_PLAN", 20, f"近15日平均运行时长低于1小时，需要7天跑通计划。")
    if data.signed_days is not None and data.signed_days > 15 and (monthly_formal_hours is not None and monthly_formal_hours <= 0):
        _add_hit(hits, "RESTART_KICKOFF_MEETING", 30, f"签约 {data.signed_days:g} 天但仍无正式运行，升级为冷启动预警。")


def _apply_penetration_rules(data: NormalizedInput, hits: dict[str, ActionHit]) -> None:
    score = data.penetration_score
    if score is not None:
        if score < 14:
            _add_hit(hits, "FOCUS_MINIMUM_CLOSED_LOOP", 30, f"渗透度得分仅 {score:g} 分，场景尚未成型。")
        elif score < 21:
            _add_hit(hits, "DEFINE_ACCEPTANCE_CRITERIA", 20, f"渗透度得分 {score:g} 分，仍处于浅层验证。")
        elif score < 28:
            _add_hit(hits, "APPLICATION_ASSET_INVENTORY", 10, f"渗透度得分 {score:g} 分，有应用但深度不足。")
        else:
            _add_hit(hits, "DESIGN_SECOND_SCENARIO", 10, f"渗透度得分 {score:g} 分，具备扩展路径设计基础。")

    active_app_count = _number(data.operation_data.get("activeAppCount"))
    deep_app_count = _number(data.operation_data.get("deepAppCount"))
    monthly_new_app_count = _number(data.operation_data.get("monthlyNewAppCount"))
    top_app_hours = _number(data.operation_data.get("topAppAccumulatedRunHours"))

    if active_app_count is not None and active_app_count <= 0:
        _add_hit(hits, "FOCUS_MINIMUM_CLOSED_LOOP", 30, "活跃应用数为0，应回到MVP场景选择。")
    if active_app_count is not None and deep_app_count is not None and active_app_count >= 3 and deep_app_count <= 1:
        _add_hit(hits, "APPLICATION_ASSET_INVENTORY", 20, f"活跃应用 {active_app_count:g} 个但深度应用仅 {deep_app_count:g} 个，需要盘点应用资产。")
    if monthly_new_app_count is not None and top_app_hours is not None and monthly_new_app_count >= 3 and top_app_hours < 10:
        _add_hit(hits, "FOCUS_MINIMUM_CLOSED_LOOP", 20, f"本月新增应用 {monthly_new_app_count:g} 个但核心应用运行时长偏低，应暂停盲目扩场景。")
    if active_app_count == 1 and top_app_hours is not None and top_app_hours >= 10:
        _add_hit(hits, "SINGLE_SCENARIO_VALUE_REVIEW", 20, f"已有单个核心场景稳定运行 {top_app_hours:g} 小时，适合做价值复盘。")
        _add_hit(hits, "DESIGN_SECOND_SCENARIO", 10, "已有单个核心场景稳定运行，可设计第二场景。")


def _apply_stability_rules(data: NormalizedInput, hits: dict[str, ActionHit]) -> None:
    score = data.stability_score
    if score is not None:
        if score < 10:
            _add_hit(hits, "TS_STABILITY_INTERVENTION", 30, f"稳定性得分仅 {score:g} 分，TS需要立即介入。")
        elif score < 15:
            _add_hit(hits, "BUILD_TOP_ISSUE_LIST", 20, f"稳定性得分 {score:g} 分，需排查TOP异常问题。")
        elif score < 20:
            _add_hit(hits, "OPTIMIZE_CORE_SCENARIO_STABILITY", 10, f"稳定性得分 {score:g} 分，需要优化调度、异常处理和无人值守配置。")
        else:
            _add_hit(hits, "BEST_PRACTICE_SUMMARY", 10, f"稳定性得分 {score:g} 分，可沉淀稳定性最佳实践。")

    normal_run_count = _number(data.operation_data.get("normalRunCount"))
    total_run_count = _number(data.operation_data.get("totalRunCount"))
    normal_run_hours = _number(data.operation_data.get("normalRunHours"))
    total_run_hours = _number(data.operation_data.get("totalRunHours"))
    high_priority_tickets = _number(data.ticket_data.get("highPriorityTicketCount"))
    overdue_tickets = _number(data.ticket_data.get("overdueTicketCount"))
    issue_types = set(data.ticket_data.get("mainIssueTypes") or [])

    normal_run_ratio = _safe_ratio(normal_run_count, total_run_count)
    if normal_run_ratio is not None and normal_run_ratio < 0.7:
        _add_hit(hits, "BUILD_TOP_ISSUE_LIST", 20, f"正常运行次数占比仅 {normal_run_ratio:.0%}，需要建立TOP异常问题清单。")
    normal_hours_ratio = _safe_ratio(normal_run_hours, total_run_hours)
    if normal_hours_ratio is not None and normal_hours_ratio < 0.7:
        _add_hit(hits, "OPTIMIZE_CORE_SCENARIO_STABILITY", 20, f"正常运行时长占比仅 {normal_hours_ratio:.0%}，需要治理核心应用稳定性。")
    if high_priority_tickets is not None and high_priority_tickets > 0:
        _add_hit(hits, "TS_STABILITY_INTERVENTION", 30, f"存在 {high_priority_tickets:g} 个高优先级工单，TS必须优先介入。")
    if overdue_tickets is not None and overdue_tickets > 0:
        _add_hit(hits, "BUILD_TOP_ISSUE_LIST", 30, f"存在 {overdue_tickets:g} 个超期工单，需要明确责任人与解决时限。")
    matched_issue_types = sorted(issue_types & ISSUE_TYPES_REQUIRING_TS)
    if matched_issue_types:
        _add_hit(hits, "BUILD_TOP_ISSUE_LIST", 20, f"问题类型包含{'、'.join(matched_issue_types)}，需要专项排查建议。")


def _apply_value_rules(data: NormalizedInput, hits: dict[str, ActionHit]) -> None:
    score = data.startup_health_score
    if score is not None and score >= 80:
        _add_hit(hits, "STARTUP_VALUE_REVIEW", 20, "启动健康度大于等于80，必须进入价值动作池。")
    if data.diagnosis_type == "单场景稳定运行型":
        _add_hit(hits, "SINGLE_SCENARIO_VALUE_REVIEW", 20, "诊断类型为单场景稳定运行型，需做单场景价值复盘。")
        _add_hit(hits, "DESIGN_SECOND_SCENARIO", 10, "诊断类型为单场景稳定运行型，需设计第二场景。")
    if data.diagnosis_type == "标杆扩散型":
        for code in ("STARTUP_VALUE_REVIEW", "CUSTOMER_CASE_STUDY", "CROSS_DEPARTMENT_EXPANSION", "SECOND_PHASE_OPPORTUNITY", "BEST_PRACTICE_SUMMARY"):
            _add_hit(hits, code, 20 if code in {"STARTUP_VALUE_REVIEW", "CUSTOMER_CASE_STUDY"} else 10, "诊断类型为标杆扩散型，必须进入价值复盘与扩散动作池。")


def _apply_diagnosis_fallbacks(data: NormalizedInput, hits: dict[str, ActionHit]) -> None:
    for code in DIAGNOSIS_ORDER.get(data.diagnosis_type, [])[:5]:
        if code not in hits:
            _add_hit(hits, code, 5, f"根据诊断类型「{data.diagnosis_type}」补齐默认优先动作。", fallback=True)


def _build_action_output(hit: ActionHit, data: NormalizedInput) -> dict[str, Any]:
    base = ACTION_POOL[hit.action_code]
    return {
        "actionCode": hit.action_code,
        "action": base["action"],
        "actionPriorityScore": _priority_score(hit, data),
        "triggerReason": "；".join(hit.reasons[:3]),
        "owner": base["owner"],
        "suggestedDeadline": base["deadline"],
        "expectedOutcome": base["expectedOutcome"],
        "recommendedMaterials": base["materials"],
    }


def _priority_score(hit: ActionHit, data: NormalizedInput) -> int:
    score = hit.strength
    score += _diagnosis_weight(data.diagnosis_type, hit.action_code)
    if data.csm_subjective_risk:
        score += 15
    if data.startup_health_score is not None and data.startup_health_score < 60:
        score += 20
    monthly_formal_hours = _number(data.operation_data.get("monthlyFormalRunHours"))
    if data.signed_days is not None and data.signed_days > 30 and (monthly_formal_hours is not None and monthly_formal_hours <= 0):
        score += 20
    if data.signed_days is not None and data.signed_days > 60 and _not_stable_production(data):
        score += 30
    if hit.action_code in TS_ACTION_CODES:
        score += _ticket_weight(data.ticket_data)
    score += _deadline_weight(ACTION_POOL[hit.action_code]["deadline"])
    return score


def _diagnosis_weight(diagnosis_type: str, action_code: str) -> int:
    ordered = DIAGNOSIS_ORDER.get(diagnosis_type, [])
    if action_code not in ordered:
        return 0
    return {0: 25, 1: 20, 2: 15, 3: 10, 4: 5}.get(ordered.index(action_code), 0)


def _ticket_weight(ticket_data: dict[str, Any]) -> int:
    weight = 0
    if (_number(ticket_data.get("highPriorityTicketCount")) or 0) > 0:
        weight += 20
    if (_number(ticket_data.get("overdueTicketCount")) or 0) > 0:
        weight += 15
    if (_number(ticket_data.get("openTicketCount")) or 0) >= 5:
        weight += 10
    return weight


def _deadline_weight(deadline: str) -> int:
    if "1-3天内" in deadline or deadline == "3天内":
        return 15
    if "7天内" in deadline or "3-5天内" in deadline or "5天内" in deadline:
        return 10
    if "15天内" in deadline:
        return 5
    return 0


def _recommended_materials(actions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    materials: list[dict[str, Any]] = []
    seen: set[str] = set()
    for action in actions:
        for material in action["recommendedMaterials"]:
            if material in seen:
                continue
            seen.add(material)
            materials.append(
                {
                    "materialName": material,
                    "sourceActionCodes": [action["actionCode"]],
                    "purpose": f"支撑动作：{action['action']}",
                }
            )
            if len(materials) >= 5:
                return materials
    return materials


def _fifteen_day_plan(csm_actions: list[dict[str, Any]], ts_actions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ordered = csm_actions[:3] + ts_actions[:2]
    phase_specs = [
        ("第1阶段", "1-3天", "重建共识与处理关键阻塞"),
        ("第2阶段", "4-7天", "跑通最小闭环与稳定核心场景"),
        ("第3阶段", "8-15天", "复盘价值并设计下一场景"),
    ]
    plan: list[dict[str, Any]] = []
    for index, spec in enumerate(phase_specs):
        phase_actions = [item["action"] for item in ordered[index * 2 : index * 2 + 2]]
        if not phase_actions:
            continue
        plan.append({"phase": spec[0], "days": spec[1], "focus": spec[2], "actions": phase_actions})
    return plan


def _strategy_priority(score: float | None) -> str:
    if score is None:
        return "待补充数据"
    if score < 60:
        return "启动重建"
    if score < 70:
        return "生产转化"
    if score < 80:
        return "应用治理/扩展准备"
    if score < 90:
        return "价值复盘"
    return "标杆扩散"


def _strategy_summary(data: NormalizedInput, actions: list[dict[str, Any]]) -> str:
    if not actions:
        return "当前关键字段不足，建议先补齐启动健康分、三维度分和关键业务指标。"
    top_actions = "、".join(item["action"] for item in actions[:3])
    return f"当前优先策略为「{_strategy_priority(data.startup_health_score)}」，建议先推进：{top_actions}。"


def _diagnosis_judgement(data: NormalizedInput) -> str:
    mapping = {
        "冷启动/低活跃预警型": "客户尚未形成稳定启动，需要重建启动共识、负责人和首个MVP场景。",
        "浅运行/验证未转生产型": "客户已经开始验证产品，但尚未完成从测试应用到生产上线的转化。",
        "多场景分散待治理型": "客户存在多个应用或场景，但核心生产场景不突出，需要先做应用资产治理。",
        "单场景稳定运行型": "客户已有核心场景稳定运行，下一步应表达价值并设计第二场景。",
        "标杆扩散型": "客户启动质量较好，适合沉淀案例、跨部门扩散并识别二期机会。",
    }
    return mapping.get(data.diagnosis_type, "客户诊断类型待确认，请结合总分、维度分和关键指标复核。")


def _infer_diagnosis(
    total_score: float | None,
    startup_rate_score: float | None,
    penetration_score: float | None,
    stability_score: float | None,
    operation_data: dict[str, Any],
) -> str:
    if total_score is not None and total_score >= 90:
        return "标杆扩散型"
    active_app_count = _number(operation_data.get("activeAppCount"))
    top_app_hours = _number(operation_data.get("topAppAccumulatedRunHours"))
    if active_app_count == 1 and top_app_hours is not None and top_app_hours >= 10:
        return "单场景稳定运行型"
    if penetration_score is not None and penetration_score >= 21:
        return "多场景分散待治理型"
    if startup_rate_score is not None and startup_rate_score < 24:
        return "冷启动/低活跃预警型"
    if total_score is not None and total_score < 60:
        return "冷启动/低活跃预警型"
    if stability_score is not None and stability_score >= 20 and total_score is not None and total_score >= 80:
        return "单场景稳定运行型"
    return "浅运行/验证未转生产型"


def _not_stable_production(data: NormalizedInput) -> bool:
    monthly_formal_hours = _number(data.operation_data.get("monthlyFormalRunHours"))
    if monthly_formal_hours is not None and monthly_formal_hours <= 0:
        return True
    return data.stability_score is not None and data.stability_score < 15


def _add_hit(hits: dict[str, ActionHit], code: str, strength: int, reason: str, fallback: bool = False) -> None:
    if code not in ACTION_POOL:
        return
    existing = hits.get(code)
    if existing is None:
        hits[code] = ActionHit(action_code=code, strength=strength, reasons=[reason], fallback=fallback)
        return
    existing.strength = max(existing.strength, strength)
    if reason not in existing.reasons:
        existing.reasons.append(reason)
    existing.fallback = existing.fallback and fallback


def _nested_number(payload: dict[str, Any], keys: list[str]) -> float | None:
    current: Any = payload
    for key in keys:
        if not isinstance(current, dict) or key not in current:
            return None
        current = current[key]
    return _number(current)


def _number(value: Any) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _safe_ratio(numerator: float | None, denominator: float | None) -> float | None:
    if numerator is None or denominator is None or denominator == 0:
        return None
    return numerator / denominator
