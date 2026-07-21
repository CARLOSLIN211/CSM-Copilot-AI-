"""Deterministic renewal health scoring from structured extractor output."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .models import CustomerInput, DimensionOutput, HealthScoreOutput


SCORING_VERSION = "renewal_health_score_v1.0"

WEIGHTS = {
    "account_saturation": 0.20,
    "production_dependency": 0.25,
    "automation_maturity": 0.15,
    "runtime_stability": 0.15,
    "app_asset_growth": 0.15,
    "business_certainty": 0.10,
}

FIELD_GROUPS = {
    "customer": [
        "organization_uuid",
        "organization_name",
        "customer_short_name",
        "customer_star_level",
        "owner_csm",
        "technical_support",
        "renewal_stage",
        "contract_start_date",
        "contract_end_date",
        "days_to_expire",
        "renewal_amount",
    ],
    "account_metrics": [
        "total_advanced_accounts",
        "active_advanced_accounts",
        "active_basic_accounts",
    ],
    "runtime_metrics": [
        "monthly_formal_runtime_hours",
        "monthly_non_debug_runtime_hours",
        "monthly_total_runtime_hours",
        "half_year_normal_runtime_hours",
        "half_year_total_runtime_hours",
        "normal_run_count",
        "total_run_count",
        "unattended_runtime_hours",
        "total_runtime_hours",
        "cumulative_total_runtime_hours",
        "unattended_run_count",
        "debug_runtime_hours",
    ],
    "app_metrics": [
        "monthly_new_apps",
        "half_year_new_apps",
        "active_apps_current_period",
        "top_app_runtime_hours_current_period",
    ],
    "resource_metrics": [
        "robot_resource_scheduling_score",
        "robot_resource_saturation",
    ],
    "journey_business_metrics": [
        "customer_journey_count_current_period",
        "customer_journey_content_current_period",
        "csm_subjective_risk",
        "csm_remark",
        "renewal_risk_reason",
    ],
}

RUNTIME_FIELDS = set(FIELD_GROUPS["runtime_metrics"]) | set(FIELD_GROUPS["app_metrics"])
EXCEL_PRIORITY_FIELDS = (
    set(FIELD_GROUPS["customer"])
    | set(FIELD_GROUPS["account_metrics"])
    | set(FIELD_GROUPS["journey_business_metrics"])
)

RISK_KEYWORDS = {
    "无响应": "客户无响应",
    "停滞": "项目推进停滞",
    "未确认": "续费方案未确认",
    "人员变动": "存在人员变动",
    "负责人不明": "负责人不明",
    "预算不明": "预算不明",
    "竞品": "出现竞品风险",
    "不续费": "存在不续费信号",
}


@dataclass
class ScoringContext:
    normalized: CustomerInput
    field_sources: dict[str, str] = field(default_factory=dict)
    conflict_fields: list[dict[str, Any]] = field(default_factory=list)
    missing_fields: set[str] = field(default_factory=set)
    missing_dimensions: set[str] = field(default_factory=set)
    risk_signals: list[str] = field(default_factory=list)
    derived_metrics: dict[str, Any] = field(default_factory=dict)
    derived_metric_notes: dict[str, list[str]] = field(default_factory=dict)
    data_quality_warnings: list[str] = field(default_factory=list)

    def add_missing(self, dimension: str, fields: list[str]) -> None:
        self.missing_dimensions.add(dimension)
        self.missing_fields.update(fields)

    def add_risk(self, message: str) -> None:
        if message not in self.risk_signals:
            self.risk_signals.append(message)

    def add_note(self, metric: str, message: str) -> None:
        self.derived_metric_notes.setdefault(metric, [])
        if message not in self.derived_metric_notes[metric]:
            self.derived_metric_notes[metric].append(message)

    def add_warning(self, message: str) -> None:
        if message not in self.data_quality_warnings:
            self.data_quality_warnings.append(message)


class RenewalHealthScorer:
    """Scores structured customer records without LLM calls or service recommendations."""

    def score_customer(self, payload: CustomerInput | dict[str, Any]) -> HealthScoreOutput:
        normalized = normalizeInput(payload)
        context = resolveFieldConflicts(normalized)
        calculateDerivedMetrics(context)

        dimension_scores = {
            "account_saturation": scoreAccountSaturation(context),
            "production_dependency": scoreProductionDependency(context),
            "automation_maturity": scoreAutomationMaturity(context),
            "runtime_stability": scoreRuntimeStability(context),
            "app_asset_growth": scoreAppAssetGrowth(context),
            "business_certainty": scoreBusinessCertainty(context),
        }
        raw_score = calculateFinalScore(dimension_scores)
        capped_score, cap_applied, cap_reason = applyRiskCaps(raw_score, context, dimension_scores)
        customer_type, customer_type_cn = classifyCustomer(capped_score)
        return buildOutput(
            context=context,
            dimension_scores=dimension_scores,
            weighted_total_score=raw_score,
            health_score=capped_score,
            customer_health_type=customer_type,
            customer_health_type_cn=customer_type_cn,
            cap_applied=cap_applied,
            cap_reason=cap_reason,
        )


def normalizeInput(payload: CustomerInput | dict[str, Any]) -> CustomerInput:
    """Validate a customer payload while preserving unknown upstream fields."""
    if isinstance(payload, CustomerInput):
        return payload
    return CustomerInput.model_validate(payload)


def resolveFieldConflicts(customer: CustomerInput) -> ScoringContext:
    """Merge HTML and Excel source payload values into canonical nested fields."""
    context = ScoringContext(normalized=customer)
    html = _flatten(customer.source_payloads.html_extracted)
    excel = _flatten(customer.source_payloads.excel_extracted)

    for group, fields in FIELD_GROUPS.items():
        model = getattr(customer, group)
        for field_name in fields:
            canonical = f"{group}.{field_name}"
            current = getattr(model, field_name, None)
            html_value = html.get(field_name)
            excel_value = excel.get(field_name)
            chosen_value = current
            source = "input"

            if _is_missing(chosen_value):
                chosen_value, source = _choose_source_value(field_name, html_value, excel_value)
                if not _is_missing(chosen_value):
                    setattr(model, field_name, chosen_value)

            conflict = _detect_conflict(field_name, html_value, excel_value)
            if conflict:
                context.conflict_fields.append({"field": canonical, **conflict})
                if _is_missing(current):
                    preferred_value, preferred_source = _preferred_conflict_value(field_name, html_value, excel_value)
                    setattr(model, field_name, preferred_value)
                    chosen_value, source = preferred_value, preferred_source

            if not _is_missing(chosen_value):
                context.field_sources[canonical] = source

    return context


def calculateDerivedMetrics(context: ScoringContext) -> dict[str, Any]:
    """Calculate all reusable derived metrics and source notes."""
    c = context.normalized
    a = c.account_metrics
    r = c.runtime_metrics
    derived: dict[str, Any] = {
        "advanced_account_saturation": _safe_ratio(a.active_advanced_accounts, a.total_advanced_accounts),
        "monthly_formal_runtime_hours": _first_present(
            r.monthly_formal_runtime_hours,
            r.monthly_non_debug_runtime_hours,
        ),
        "half_year_formal_runtime_hours": _first_present(
            r.half_year_normal_runtime_hours,
            r.half_year_total_runtime_hours,
        ),
        "formal_runtime_ratio": None,
        "unattended_ratio": None,
        "normal_finish_rate": _safe_ratio(r.normal_run_count, r.total_run_count),
        "abnormal_finish_rate": None,
    }

    monthly_runtime = derived["monthly_formal_runtime_hours"]
    monthly_total_runtime = r.monthly_total_runtime_hours
    cumulative_total_runtime = _first_present(r.cumulative_total_runtime_hours, r.total_runtime_hours)

    if monthly_runtime is not None and monthly_total_runtime is not None:
        derived["formal_runtime_ratio"] = _safe_ratio(monthly_runtime, monthly_total_runtime)
        if derived["formal_runtime_ratio"] is None:
            context.add_warning("formal_runtime_ratio 未计算：monthly_total_runtime_hours 为 0。")
            context.add_note(
                "formal_runtime_ratio",
                "formal_runtime_ratio 未计算：monthly_total_runtime_hours 为 0，改用月度或半年度绝对时长评分。",
            )
        else:
            context.add_note(
                "formal_runtime_ratio",
                "formal_runtime_ratio 使用同口径字段计算：monthly_formal_runtime_hours / monthly_total_runtime_hours。",
            )
            if derived["formal_runtime_ratio"] > 1:
                context.add_warning(
                    "口径异常：monthly_formal_runtime_hours 大于 monthly_total_runtime_hours，formal_runtime_ratio 超过 1。"
                )
    elif monthly_runtime is not None:
        context.add_missing("production_dependency", ["runtime_metrics.monthly_total_runtime_hours"])
        context.add_note(
            "formal_runtime_ratio",
            "formal_runtime_ratio 未计算：缺少 runtime_metrics.monthly_total_runtime_hours，避免月度值除以累计值。",
        )

    if monthly_runtime is not None and cumulative_total_runtime is not None and monthly_runtime > cumulative_total_runtime:
        context.add_warning(
            "口径异常：monthly_formal_runtime_hours 大于累计总运行时长，请检查 runtime_metrics.cumulative_total_runtime_hours 或 legacy total_runtime_hours。"
        )
    if monthly_total_runtime is not None and cumulative_total_runtime is not None and monthly_total_runtime > cumulative_total_runtime:
        context.add_warning(
            "口径异常：monthly_total_runtime_hours 大于累计总运行时长，请检查月度/累计字段来源。"
        )

    derived["unattended_ratio"] = _safe_ratio(r.unattended_runtime_hours, monthly_total_runtime)
    if derived["unattended_ratio"] is not None:
        context.add_note(
            "unattended_ratio",
            "unattended_ratio 使用同口径字段计算：unattended_runtime_hours / monthly_total_runtime_hours。",
        )
        if derived["unattended_ratio"] > 1:
            context.add_warning(
                "口径异常：unattended_runtime_hours 大于 monthly_total_runtime_hours，unattended_ratio 超过 1。"
            )
    elif r.unattended_runtime_hours is not None and monthly_total_runtime is None:
        context.add_missing("automation_maturity", ["runtime_metrics.monthly_total_runtime_hours"])
        context.add_note(
            "unattended_ratio",
            "unattended_ratio 未按时长计算：缺少 runtime_metrics.monthly_total_runtime_hours。",
        )
        if cumulative_total_runtime is not None:
            derived["unattended_ratio"] = _safe_ratio(r.unattended_runtime_hours, cumulative_total_runtime)
            context.add_warning(
                "unattended_ratio 降级使用累计总运行时长作为分母，可能存在月度/累计口径混用。"
            )
            context.add_note(
                "unattended_ratio",
                "unattended_ratio 降级计算：unattended_runtime_hours / cumulative_total_runtime_hours 或 legacy total_runtime_hours。",
            )
    if derived["unattended_ratio"] is None:
        derived["unattended_ratio"] = _safe_ratio(r.unattended_run_count, r.total_run_count)
        if derived["unattended_ratio"] is not None:
            context.add_note(
                "unattended_ratio",
                "unattended_ratio 降级按次数计算：unattended_run_count / total_run_count。",
            )

    if derived["normal_finish_rate"] is not None:
        derived["abnormal_finish_rate"] = round(1 - derived["normal_finish_rate"], 6)

    context.derived_metrics = derived
    return derived


def scoreAccountSaturation(context: ScoringContext) -> DimensionOutput:
    ratio = context.derived_metrics["advanced_account_saturation"]
    evidence: list[str] = []
    if ratio is None:
        context.add_missing("account_saturation", ["account_metrics.total_advanced_accounts", "account_metrics.active_advanced_accounts"])
        return _dimension("account_saturation", 60, ["高级账号饱和度不可计算，按缺失字段默认 60 分。"], {})

    evidence.append(f"高级账号饱和度={ratio:.1%}。")
    if ratio < 0.5:
        context.add_risk("高级账号饱和度偏低")
        score = 30
    elif ratio < 0.8:
        score = 60
    elif ratio < 0.9:
        score = 80
    else:
        score = 100
    return _dimension("account_saturation", score, evidence, {"advanced_account_saturation": ratio})


def scoreProductionDependency(context: ScoringContext) -> DimensionOutput:
    d = context.derived_metrics
    evidence: list[str] = []
    used: dict[str, Any] = {}
    monthly = d["monthly_formal_runtime_hours"]
    half_year = d["half_year_formal_runtime_hours"]
    ratio = d["formal_runtime_ratio"]

    if ratio is not None:
        used["formal_runtime_ratio"] = ratio
        evidence.append(f"正式运行占比={ratio:.1%}，优先用于生产依赖判断。")
        score = 100 if ratio > 0.95 else 30 if ratio < 0.5 else 80 if ratio >= 0.7 else 60
    elif monthly is not None:
        used["monthly_formal_runtime_hours"] = monthly
        evidence.append(f"月正式运行时长={monthly:g} 小时。")
        score = 100 if monthly > 300 else 80 if monthly >= 100 else 60 if monthly >= 30 else 30
    elif half_year is not None:
        used["half_year_formal_runtime_hours"] = half_year
        evidence.append(f"半年正式运行时长={half_year:g} 小时。")
        score = 100 if half_year >= 1800 else 80 if half_year >= 600 else 60 if half_year >= 300 else 30
    else:
        context.add_missing(
            "production_dependency",
            [
                "runtime_metrics.monthly_formal_runtime_hours",
                "runtime_metrics.monthly_non_debug_runtime_hours",
                "runtime_metrics.half_year_normal_runtime_hours",
                "runtime_metrics.half_year_total_runtime_hours",
            ],
        )
        return _dimension("production_dependency", 60, ["生产依赖核心运行字段缺失，默认 60 分。"], {})

    evidence.extend(context.derived_metric_notes.get("formal_runtime_ratio", []))
    if context.normalized.runtime_metrics.monthly_formal_runtime_hours is None and context.normalized.runtime_metrics.monthly_non_debug_runtime_hours is not None:
        evidence.append("monthly_formal_runtime_hours 缺失，使用 monthly_non_debug_runtime_hours 作为近似值。")
    if context.normalized.runtime_metrics.half_year_normal_runtime_hours is None and context.normalized.runtime_metrics.half_year_total_runtime_hours is not None:
        evidence.append("half_year_normal_runtime_hours 缺失，使用 half_year_total_runtime_hours 作为近似值。")

    if monthly is not None and monthly < 30:
        context.add_risk("月正式运行时长过低")
    if half_year is not None and half_year < 300:
        context.add_risk("半年累计正式运行时长过低")
    if ratio is not None and ratio < 0.5:
        context.add_risk("正式运行占比偏低，可能仍停留在调试或验证阶段")

    return _dimension("production_dependency", score, evidence, used)


def scoreAutomationMaturity(context: ScoringContext) -> DimensionOutput:
    ratio = context.derived_metrics["unattended_ratio"]
    if ratio is None:
        r = context.normalized.runtime_metrics
        missing = [
            field_path
            for field_path, value in [
                ("runtime_metrics.unattended_runtime_hours", r.unattended_runtime_hours),
                ("runtime_metrics.monthly_total_runtime_hours", r.monthly_total_runtime_hours),
                ("runtime_metrics.unattended_run_count", r.unattended_run_count),
                ("runtime_metrics.total_run_count", r.total_run_count),
            ]
            if _is_missing(value)
        ]
        context.add_missing("automation_maturity", missing)
        evidence = ["无人值守占比不可计算，默认 60 分。"]
        evidence.extend(context.derived_metric_notes.get("unattended_ratio", []))
        return _dimension("automation_maturity", 60, evidence, {})

    evidence = [f"无人值守占比={ratio:.1%}。"]
    evidence.extend(context.derived_metric_notes.get("unattended_ratio", []))
    if ratio < 0.3:
        context.add_risk("无人值守占比偏低，自动化成熟度不足")
        score = 30
    elif ratio < 0.6:
        score = 60
    elif ratio <= 0.7:
        score = 80
    else:
        score = 100
    return _dimension("automation_maturity", score, evidence, {"unattended_ratio": ratio})


def scoreRuntimeStability(context: ScoringContext) -> DimensionOutput:
    normal_rate = context.derived_metrics["normal_finish_rate"]
    abnormal_rate = context.derived_metrics["abnormal_finish_rate"]
    if normal_rate is None:
        context.add_missing("runtime_stability", ["runtime_metrics.normal_run_count", "runtime_metrics.total_run_count"])
        return _dimension("runtime_stability", 60, ["正常结束率不可计算，默认 60 分。"], {})

    evidence = [f"正常结束率={normal_rate:.1%}。"]
    if abnormal_rate is not None:
        evidence.append(f"异常结束率={abnormal_rate:.1%}。")

    if normal_rate < 0.4:
        context.add_risk("正常结束率偏低")
        score = 30
    elif normal_rate < 0.6:
        score = 60
    elif normal_rate <= 0.7:
        score = 80
    else:
        score = 100

    if abnormal_rate is not None and abnormal_rate >= 0.6:
        context.add_risk("异常、报错或取消比例过高")
        score = min(score, 30)

    return _dimension("runtime_stability", score, evidence, {"normal_finish_rate": normal_rate, "abnormal_finish_rate": abnormal_rate})


def scoreAppAssetGrowth(context: ScoringContext) -> DimensionOutput:
    app = context.normalized.app_metrics
    metrics = {
        "monthly_new_apps": app.monthly_new_apps,
        "half_year_new_apps": app.half_year_new_apps,
        "active_apps_current_period": app.active_apps_current_period,
        "top_app_runtime_hours_current_period": app.top_app_runtime_hours_current_period,
    }
    present = {key: value for key, value in metrics.items() if not _is_missing(value)}
    if not present:
        context.add_missing("app_asset_growth", [f"app_metrics.{key}" for key in metrics])
        return _dimension("app_asset_growth", 60, ["应用资产增长字段缺失，默认 60 分。"], {})

    evidence = [f"{key}={value:g}" for key, value in present.items()]
    missing = [f"app_metrics.{key}" for key, value in metrics.items() if _is_missing(value)]
    if missing:
        context.add_missing("app_asset_growth", missing)
        evidence.append("应用字段不完整，基于已有字段保守评分。")

    monthly = app.monthly_new_apps
    half_year = app.half_year_new_apps
    active = app.active_apps_current_period
    top_runtime = app.top_app_runtime_hours_current_period

    if (monthly == 0 and half_year == 0) or active == 0 or (top_runtime is not None and top_runtime < 20):
        score = 30
    elif ((monthly is not None and monthly > 10) or (half_year is not None and half_year > 50)) and (active is None or active >= 5):
        score = 100
    elif (
        (monthly is not None and monthly >= 3)
        or (half_year is not None and half_year >= 10)
        or (active is not None and active >= 3)
        or (top_runtime is not None and top_runtime > 50)
    ):
        score = 80
    else:
        score = 60

    if monthly == 0 and half_year == 0:
        context.add_risk("应用资产增长停滞")
    if top_runtime is not None and top_runtime < 20:
        context.add_risk("未形成核心生产场景")
    if active == 0:
        context.add_risk("活跃应用不足")

    return _dimension("app_asset_growth", score, evidence, present)


def scoreBusinessCertainty(context: ScoringContext) -> DimensionOutput:
    c = context.normalized
    customer = c.customer
    journey = c.journey_business_metrics
    text = " ".join(
        value or ""
        for value in [
            journey.customer_journey_content_current_period,
            journey.csm_remark,
            journey.renewal_risk_reason,
            customer.renewal_stage,
        ]
    )
    used = {
        "customer_journey_count_current_period": journey.customer_journey_count_current_period,
        "csm_subjective_risk": journey.csm_subjective_risk,
        "renewal_stage": customer.renewal_stage,
        "has_renewal_risk_reason": bool(journey.renewal_risk_reason),
    }
    evidence: list[str] = []

    missing = []
    for field_name in [
        "journey_business_metrics.customer_journey_count_current_period",
        "journey_business_metrics.customer_journey_content_current_period",
        "journey_business_metrics.csm_subjective_risk",
        "journey_business_metrics.csm_remark",
        "journey_business_metrics.renewal_risk_reason",
        "customer.renewal_stage",
    ]:
        group, name = field_name.split(".")
        if _is_missing(getattr(getattr(c, group), name)):
            missing.append(field_name)
    if missing:
        context.add_missing("business_certainty", missing)
        evidence.append("商务确定度字段不完整，基于已有 journey/备注/阶段保守评分。")

    keyword_hits = [message for keyword, message in RISK_KEYWORDS.items() if keyword in text]
    for message in keyword_hits:
        context.add_risk(message)
    if journey.csm_subjective_risk is True:
        context.add_risk("CSM 主观判断存在风险")
    if journey.renewal_risk_reason:
        context.add_risk("存在续费风险原因")

    if journey.renewal_risk_reason or ("无响应" in text) or ("负责人不明" in text) or ("不续费" in text) or (journey.csm_subjective_risk is True and keyword_hits):
        score = 30
        evidence.append("命中明确商务或续费风险信号。")
    elif any(keyword in text for keyword in ["人员变动", "停滞", "路径不清晰", "预算不明", "未确认"]):
        score = 60
        evidence.append("续费路径或商务确定度存在不清晰信号。")
    elif any(keyword in text for keyword in ["已建立联系", "已联系", "待最终确认", "方案未最终确认"]):
        score = 80
        evidence.append("已建立联系，但续费方案尚未最终确认。")
    elif (
        journey.csm_subjective_risk is False
        and any(keyword in text for keyword in ["路径清晰", "关键人清晰", "方案清晰", "客情清晰", "明确"])
    ):
        score = 100
        evidence.append("续费路径、关键人或方案信息清晰，且未识别主观风险。")
    else:
        score = 60
        evidence.append("未识别强风险，但商务确定度证据不足。")

    return _dimension("business_certainty", score, evidence, {k: v for k, v in used.items() if not _is_missing(v)})


def calculateFinalScore(dimension_scores: dict[str, DimensionOutput]) -> float:
    return round(sum(item.weighted_score for item in dimension_scores.values()), 1)


def applyRiskCaps(
    raw_score: float,
    context: ScoringContext,
    dimension_scores: dict[str, DimensionOutput],
) -> tuple[float, bool, list[str]]:
    strong_risks: list[str] = []
    d = context.derived_metrics
    app = context.normalized.app_metrics
    journey = context.normalized.journey_business_metrics

    checks = [
        (d["advanced_account_saturation"] is not None and d["advanced_account_saturation"] < 0.5, "advanced_account_saturation < 0.5"),
        (d["monthly_formal_runtime_hours"] is not None and d["monthly_formal_runtime_hours"] < 30, "monthly_formal_runtime_hours < 30"),
        (d["half_year_formal_runtime_hours"] is not None and d["half_year_formal_runtime_hours"] < 300, "half_year_formal_runtime_hours < 300"),
        (d["unattended_ratio"] is not None and d["unattended_ratio"] < 0.3, "unattended_ratio < 0.3"),
        (d["normal_finish_rate"] is not None and d["normal_finish_rate"] < 0.4, "normal_finish_rate < 0.4"),
        (app.active_apps_current_period == 0, "active_apps_current_period == 0"),
        (journey.csm_subjective_risk is True, "csm_subjective_risk == true"),
    ]
    strong_risks.extend(reason for hit, reason in checks if hit)

    cap = 100.0
    cap_reason: list[str] = []
    if strong_risks:
        cap = min(cap, 70.0)
        cap_reason.append("命中强风险信号，最高分不超过 70：" + "；".join(strong_risks))
    if len(strong_risks) >= 3:
        cap = min(cap, 60.0)
        cap_reason.append("同时命中 3 个及以上强风险信号，最高分不超过 60。")
    if dimension_scores["business_certainty"].score == 30 and dimension_scores["production_dependency"].score <= 60:
        cap = min(cap, 60.0)
        cap_reason.append("商务确定度为 30 且生产依赖不高，最高分不超过 60。")

    capped_score = round(min(raw_score, cap), 1)
    return capped_score, bool(cap_reason), cap_reason


def classifyCustomer(health_score: float) -> tuple[str, str]:
    if health_score >= 85:
        return "A_HEALTHY_HIGH_VALUE", "高健康高价值客户"
    if health_score >= 70:
        return "B_STABLE", "稳定健康客户"
    if health_score >= 50:
        return "C_ATTENTION_REQUIRED", "需关注客户"
    return "D_HIGH_RISK", "高风险客户"


def buildOutput(
    context: ScoringContext,
    dimension_scores: dict[str, DimensionOutput],
    weighted_total_score: float,
    health_score: float,
    customer_health_type: str,
    customer_health_type_cn: str,
    cap_applied: bool,
    cap_reason: list[str],
) -> HealthScoreOutput:
    customer = context.normalized.customer
    return HealthScoreOutput(
        organization_uuid=customer.organization_uuid or "",
        organization_name=customer.organization_name or "",
        customer_short_name=customer.customer_short_name or "",
        health_score=health_score,
        weighted_total_score=weighted_total_score,
        raw_dimension_scores={key: item.score for key, item in dimension_scores.items()},
        weighted_dimension_scores={key: item.weighted_score for key, item in dimension_scores.items()},
        customer_health_type=customer_health_type,
        customer_health_type_cn=customer_health_type_cn,
        cap_applied=cap_applied,
        cap_reason=cap_reason,
        dimension_scores=dimension_scores,
        derived_metrics=context.derived_metrics,
        risk_signals=context.risk_signals,
        missing_fields=sorted(context.missing_fields),
        conflict_fields=context.conflict_fields,
        data_quality_warnings=context.data_quality_warnings,
        field_sources=context.field_sources,
        confidence_level=_confidence_level(context),
        scoring_version=SCORING_VERSION,
    )


def _dimension(name: str, score: int, evidence: list[str], used_metrics: dict[str, Any]) -> DimensionOutput:
    return DimensionOutput(
        score=score,
        weight=WEIGHTS[name],
        weighted_score=round(score * WEIGHTS[name], 1),
        level={100: "excellent", 80: "good", 60: "watch", 30: "risk"}[score],
        evidence=evidence,
        used_metrics=used_metrics,
    )


def _confidence_level(context: ScoringContext) -> str:
    if len(context.missing_dimensions) >= 3 or context.conflict_fields:
        return "LOW"
    if len(context.missing_dimensions) >= 1:
        return "MEDIUM"
    return "HIGH"


def _flatten(payload: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    flattened: dict[str, Any] = {}
    for key, value in payload.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            flattened.update(_flatten(value, path))
        else:
            flattened[key] = value
            flattened[path] = value
    return flattened


def _choose_source_value(field_name: str, html_value: Any, excel_value: Any) -> tuple[Any, str]:
    if field_name in RUNTIME_FIELDS:
        if not _is_missing(html_value):
            return html_value, "html_extracted"
        if not _is_missing(excel_value):
            return excel_value, "excel_extracted"
    else:
        if not _is_missing(excel_value):
            return excel_value, "excel_extracted"
        if not _is_missing(html_value):
            return html_value, "html_extracted"
    return None, ""


def _preferred_conflict_value(field_name: str, html_value: Any, excel_value: Any) -> tuple[Any, str]:
    if field_name in RUNTIME_FIELDS:
        return html_value, "html_extracted"
    if field_name in EXCEL_PRIORITY_FIELDS:
        return excel_value, "excel_extracted"
    return _choose_source_value(field_name, html_value, excel_value)


def _detect_conflict(field_name: str, html_value: Any, excel_value: Any) -> dict[str, Any] | None:
    if _is_missing(html_value) or _is_missing(excel_value):
        return None
    if html_value == excel_value:
        return None
    html_number = _as_number(html_value)
    excel_number = _as_number(excel_value)
    if html_number is not None and excel_number is not None:
        denominator = max(abs(html_number), abs(excel_number), 1)
        diff_ratio = abs(html_number - excel_number) / denominator
        if diff_ratio <= 0.05:
            return None
        return {
            "html_value": html_value,
            "excel_value": excel_value,
            "difference_ratio": round(diff_ratio, 4),
            "resolution": "runtime/app fields prefer HTML; customer/account/journey fields prefer Excel",
        }
    return {
        "html_value": html_value,
        "excel_value": excel_value,
        "resolution": "text conflict recorded; Excel/manual fields preferred unless runtime field",
    }


def _first_present(*values: Any) -> Any:
    for value in values:
        if not _is_missing(value):
            return value
    return None


def _safe_ratio(numerator: Any, denominator: Any) -> float | None:
    num = _as_number(numerator)
    den = _as_number(denominator)
    if num is None or den is None or den == 0:
        return None
    return round(num / den, 6)


def _as_number(value: Any) -> float | None:
    if isinstance(value, bool) or _is_missing(value):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip().strip("%")) / (100 if "%" in value else 1)
        except ValueError:
            return None
    return None


def _is_missing(value: Any) -> bool:
    return value is None or value == ""
