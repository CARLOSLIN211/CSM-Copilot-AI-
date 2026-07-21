"""Deterministic startup health scoring from structured customer data."""

from __future__ import annotations

from dataclasses import dataclass, field
from math import sqrt
from typing import Any

from .config import MODEL_VERSION, STARTUP_HEALTH_SCORE_CONFIG
from .models import (
    AccountDetails,
    AppDetails,
    AppUsageDetail,
    AppValueDetail,
    CalculationDetails,
    ModuleScores,
    PenetrationScore,
    StabilityDetails,
    StabilityScore,
    StartupHealthInput,
    StartupHealthScoreResult,
    StartupRateScore,
)


@dataclass
class ScoreContext:
    warnings: list[str] = field(default_factory=list)
    missing_critical_fields: set[str] = field(default_factory=set)

    def warn(self, message: str) -> None:
        if message not in self.warnings:
            self.warnings.append(message)

    def missing(self, field_name: str, message: str) -> None:
        self.missing_critical_fields.add(field_name)
        self.warn(message)


@dataclass
class SubScore:
    score: float
    reason: str
    values: dict[str, Any] = field(default_factory=dict)


class StartupHealthScorer:
    """Scores structured startup customer records without external calls."""

    def score_customer(self, payload: StartupHealthInput | dict[str, Any]) -> StartupHealthScoreResult:
        return calculateStartupHealthScore(payload)


def calculateStartupHealthScore(payload: StartupHealthInput | dict[str, Any]) -> StartupHealthScoreResult:
    customer = normalizeInput(payload)
    context = ScoreContext()

    activation = calculateActivationScore(customer, context)
    active_account = calculateActiveAccountScore(customer, context)
    active_app = calculateActiveAppScore(customer, context)
    deep_app = calculateDeepAppValueScore(customer, context)
    production_success = calculateProductionSuccessScore(customer, context)
    volatility = calculateRuntimeVolatilityScore(customer, context)

    startup_rate_score = round_score(activation.score + active_account.score)
    penetration_score = round_score(active_app.score + deep_app.score)
    stability_score = round_score(production_success.score + volatility.score)
    total_score = clampScore(round_score(startup_rate_score + penetration_score + stability_score), 0, 100)
    health_level = classifyStartupHealthLevel(total_score)

    module_scores = ModuleScores(
        startup_rate=StartupRateScore(
            score=startup_rate_score,
            activation_score=activation.score,
            active_account_score=active_account.score,
            activation_rate=activation.values.get("activation_rate"),
            active_account_rate=active_account.values.get("active_account_rate"),
            reason="；".join([activation.reason, active_account.reason]),
        ),
        penetration=PenetrationScore(
            score=penetration_score,
            active_app_score=active_app.score,
            deep_app_score=deep_app.score,
            active_app_rate=active_app.values.get("active_app_rate"),
            value_index_vi=deep_app.values.get("value_index_vi"),
            reason="；".join([active_app.reason, deep_app.reason]),
        ),
        stability=StabilityScore(
            score=stability_score,
            production_success_score=production_success.score,
            volatility_score=volatility.score,
            production_success_rate=production_success.values.get("production_success_rate"),
            runtime_volatility=volatility.values.get("runtime_volatility"),
            reason="；".join([production_success.reason, volatility.reason]),
        ),
    )

    details = CalculationDetails(
        account_details=AccountDetails(
            total_advanced_accounts=activation.values.get("total_advanced_accounts"),
            activated_advanced_accounts=activation.values.get("activated_advanced_accounts"),
            active_advanced_accounts=active_account.values.get("active_advanced_accounts"),
            activation_rate=activation.values.get("activation_rate"),
            active_account_rate=active_account.values.get("active_account_rate"),
        ),
        app_details=AppDetails(
            total_app_count=active_app.values.get("total_app_count"),
            active_app_count=active_app.values.get("active_app_count"),
            active_app_rate=active_app.values.get("active_app_rate"),
            value_index_vi=deep_app.values.get("value_index_vi"),
            app_value_details=deep_app.values.get("app_value_details"),
        ),
        stability_details=StabilityDetails(
            production_success_rate=production_success.values.get("production_success_rate"),
            runtime_volatility=volatility.values.get("runtime_volatility"),
            recent_15_days_avg_runtime_hours=volatility.values.get("recent_15_days_avg_runtime_hours"),
            recent_15_days_std_runtime_hours=volatility.values.get("recent_15_days_std_runtime_hours"),
        ),
    )

    diagnosis = generateStartupDiagnosis(
        health_level=health_level,
        total_score=total_score,
        activation=activation,
        active_account=active_account,
        active_app=active_app,
        deep_app=deep_app,
        production_success=production_success,
        volatility=volatility,
    )

    return StartupHealthScoreResult(
        organization_uuid=customer.organization_uuid,
        organization_name=customer.organization_name,
        customer_short_name=customer.customer_short_name,
        model_version=MODEL_VERSION,
        total_score=total_score,
        health_level=health_level,
        module_scores=module_scores,
        key_findings=diagnosis["key_findings"],
        risk_points=diagnosis["risk_points"],
        opportunity_points=diagnosis["opportunity_points"],
        suggested_csm_actions=diagnosis["suggested_csm_actions"],
        calculation_details=details,
        confidence=confidenceLevel(context),
        warnings=context.warnings,
    )


def normalizeInput(payload: StartupHealthInput | dict[str, Any]) -> StartupHealthInput:
    if isinstance(payload, StartupHealthInput):
        return payload
    return StartupHealthInput.model_validate(payload)


def calculateActivationScore(customer: StartupHealthInput, context: ScoreContext) -> SubScore:
    total = _resolve_total_advanced_accounts(customer)
    if customer.account_usage_details:
        activated = float(
            sum(
                1
                for item in customer.account_usage_details
                if _number_or_zero(item.recent_15_workday_avg_formal_runtime_hours) > 1
            )
        )
    else:
        activated = customer.activated_advanced_accounts
        if activated is None:
            context.missing(
                "activated_advanced_accounts_or_account_usage_details",
                "缺少 activated_advanced_accounts 或 account_usage_details，无法计算账号激活度。",
            )
            return SubScore(0, "账号激活度缺少可用字段，得 0 分。", {"total_advanced_accounts": total})

    if total is None:
        context.missing("total_advanced_accounts", "缺少 total_advanced_accounts，无法计算账号激活率。")
        return SubScore(0, "账号总数缺失，账号激活度得 0 分。", {"activated_advanced_accounts": activated})

    rate = safeDivide(activated, total)
    if rate is None:
        context.missing("total_advanced_accounts", "total_advanced_accounts 为 0，账号激活度得 0 分。")
        return SubScore(0, "高级账号总数为 0，账号激活度得 0 分。", _account_values(total, activated, "activation_rate", None))

    score = score_by_min_threshold(rate, "activationRate")
    return SubScore(
        score,
        f"账号激活率 {format_percent(rate)}，账号激活度得 {score:g} 分。",
        _account_values(total, activated, "activation_rate", rate),
    )


def calculateActiveAccountScore(customer: StartupHealthInput, context: ScoreContext) -> SubScore:
    total = _resolve_total_advanced_accounts(customer)
    if customer.account_usage_details:
        active = float(
            sum(
                1
                for item in customer.account_usage_details
                if _number_or_zero(item.recent_15_workday_avg_formal_runtime_hours) > 2
            )
        )
    else:
        active = customer.active_advanced_accounts
        if active is None:
            context.missing(
                "active_advanced_accounts_or_account_usage_details",
                "缺少 active_advanced_accounts 或 account_usage_details，无法计算账号活跃度。",
            )
            return SubScore(0, "账号活跃度缺少可用字段，得 0 分。", {"total_advanced_accounts": total})

    if total is None:
        context.missing("total_advanced_accounts", "缺少 total_advanced_accounts，无法计算账号活跃率。")
        return SubScore(0, "账号总数缺失，账号活跃度得 0 分。", {"active_advanced_accounts": active})

    rate = safeDivide(active, total)
    if rate is None:
        context.missing("total_advanced_accounts", "total_advanced_accounts 为 0，账号活跃度得 0 分。")
        return SubScore(0, "高级账号总数为 0，账号活跃度得 0 分。", _account_values(total, active, "active_account_rate", None, active_key=True))

    score = score_by_min_threshold(rate, "activeAccountRate")
    return SubScore(
        score,
        f"账号活跃率 {format_percent(rate)}，账号活跃度得 {score:g} 分。",
        _account_values(total, active, "active_account_rate", rate, active_key=True),
    )


def calculateActiveAppScore(customer: StartupHealthInput, context: ScoreContext) -> SubScore:
    total = _resolve_total_app_count(customer)
    if customer.app_usage_details:
        active = float(sum(1 for item in customer.app_usage_details if isEffectiveApp(item)))
    else:
        active = customer.active_app_count
        if active is None:
            context.missing(
                "active_app_count_or_app_usage_details",
                "缺少 active_app_count 或 app_usage_details，无法计算活跃应用占比。",
            )
            return SubScore(0, "活跃应用占比缺少可用字段，得 0 分。", {"total_app_count": total})

    if total is None:
        context.missing("total_app_count", "缺少 total_app_count，无法计算活跃应用占比。")
        return SubScore(0, "应用总数缺失，活跃应用占比得 0 分。", {"active_app_count": active})

    rate = safeDivide(active, total)
    if rate is None:
        context.missing("total_app_count", "total_app_count 为 0，活跃应用占比得 0 分。")
        return SubScore(0, "应用总数为 0，活跃应用占比得 0 分。", _app_values(total, active, None))

    score = score_by_min_threshold(rate, "activeAppRate")
    return SubScore(
        score,
        f"活跃应用占比 {format_percent(rate)}，活跃应用得 {score:g} 分。",
        _app_values(total, active, rate),
    )


def calculateDeepAppValueScore(customer: StartupHealthInput, context: ScoreContext) -> SubScore:
    if not customer.app_usage_details:
        context.missing("app_usage_details", "缺少应用明细，无法计算深度应用价值指数。")
        return SubScore(0, "缺少应用明细，深度应用价值指数得 0 分。", {"value_index_vi": 0.0, "app_value_details": []})

    app_value_details: list[AppValueDetail] = []
    weighted_total = 0.0
    active_count = 0
    for app in customer.app_usage_details:
        is_effective = isEffectiveApp(app)
        complexity_weight = complexityWeight(app.command_line_count)
        runtime = _number_or_zero(app.monthly_formal_runtime_hours)
        weighted_runtime_value = round_score(runtime * complexity_weight)
        if is_effective:
            active_count += 1
            weighted_total += weighted_runtime_value
        app_value_details.append(
            AppValueDetail(
                app_id=app.app_id,
                app_name=app.app_name,
                monthly_formal_runtime_hours=app.monthly_formal_runtime_hours,
                command_line_count=app.command_line_count,
                complexity_weight=complexity_weight,
                weighted_runtime_value=weighted_runtime_value,
                is_effective_app=is_effective,
            )
        )

    vi = round_ratio(weighted_total / active_count) if active_count else 0.0
    score = score_by_min_threshold(vi, "valueIndexVI")
    if active_count == 0:
        reason = "本月无有效应用，深度应用价值指数为 0，得 0 分。"
    else:
        reason = f"深度应用价值指数 VI={vi:g} 小时/个，得 {score:g} 分。"
    return SubScore(score, reason, {"value_index_vi": vi, "app_value_details": app_value_details})


def calculateProductionSuccessScore(customer: StartupHealthInput, context: ScoreContext) -> SubScore:
    normal_count = customer.current_month_normal_finish_count
    total_count = customer.current_month_total_formal_run_count
    if normal_count is None:
        context.missing("current_month_normal_finish_count", "缺少 current_month_normal_finish_count，无法计算生产成功率。")
        return SubScore(0, "生产正常结束次数缺失，生产成功率得 0 分。", {})

    if total_count is None:
        if customer.current_month_total_run_count is None:
            context.missing("current_month_total_formal_run_count", "缺少 current_month_total_formal_run_count，无法计算生产成功率。")
            return SubScore(0, "本月正式运行总次数缺失，生产成功率得 0 分。", {"current_month_normal_finish_count": normal_count})
        total_count = customer.current_month_total_run_count
        context.missing_critical_fields.add("current_month_total_formal_run_count")
        context.warn("缺少 current_month_total_formal_run_count，已兼容使用 current_month_total_run_count，字段口径可能存在偏差。")

    rate = safeDivide(normal_count, total_count)
    if rate is None:
        context.missing("current_month_total_formal_run_count", "current_month_total_formal_run_count 为 0，生产成功率得 0 分。")
        return SubScore(0, "本月正式运行总次数为 0，生产成功率得 0 分。", _production_values(normal_count, total_count, None))

    score = score_by_min_threshold(rate, "productionSuccessRate")
    return SubScore(
        score,
        f"生产成功率 {format_percent(rate)}，生产成功率得 {score:g} 分。",
        _production_values(normal_count, total_count, rate),
    )


def calculateRuntimeVolatilityScore(customer: StartupHealthInput, context: ScoreContext) -> SubScore:
    values = customer.recent_15_days_runtime_hours
    if values is None or len(values) == 0:
        context.missing("recent_15_days_runtime_hours", "缺少近15日运行时长数据，无法计算运行波动率。")
        return SubScore(0, "近15日运行时长数据缺失，运行波动率得 0 分。", {})

    clean_values = [float(value) for value in values if value is not None]
    if len(clean_values) == 0:
        context.missing("recent_15_days_runtime_hours", "缺少近15日运行时长数据，无法计算运行波动率。")
        return SubScore(0, "近15日运行时长数据缺失，运行波动率得 0 分。", {})
    if len(clean_values) < 5:
        context.missing_critical_fields.add("recent_15_days_runtime_hours_insufficient")
        context.warn("近15日运行时长数据少于 5 天，运行波动率可信度降低。")

    avg = mean(clean_values)
    std = standardDeviation(clean_values)
    if avg == 0:
        volatility = 999.0
        score = 0
        reason = "近15日平均运行时长为 0，运行波动率记为 999，得 0 分。"
    else:
        volatility = round_ratio(std / avg)
        score = score_by_max_threshold(volatility, "runtimeVolatility")
        reason = f"运行波动率 {volatility:g}，波动率得 {score:g} 分。"
    return SubScore(
        score,
        reason,
        {
            "runtime_volatility": volatility,
            "recent_15_days_avg_runtime_hours": round_ratio(avg),
            "recent_15_days_std_runtime_hours": round_ratio(std),
        },
    )


def classifyStartupHealthLevel(totalScore: float) -> str:
    for item in STARTUP_HEALTH_SCORE_CONFIG["healthLevels"]:
        if totalScore >= item["min"]:
            return item["level"]
    return "预警"


def generateStartupDiagnosis(
    health_level: str,
    total_score: float,
    activation: SubScore,
    active_account: SubScore,
    active_app: SubScore,
    deep_app: SubScore,
    production_success: SubScore,
    volatility: SubScore,
) -> dict[str, list[str]]:
    strengths: list[tuple[float, str]] = [
        (activation.score / 25 if 25 else 0, "账号激活度较高，客户已开始使用高级账号。"),
        (active_account.score / 15 if 15 else 0, "账号活跃度较好，关键用户正在形成持续使用习惯。"),
        (active_app.score / 20 if 20 else 0, "活跃应用占比较高，应用已进入生产运行。"),
        (deep_app.score / 15 if 15 else 0, "深度应用价值指数较高，已有应用切入复杂或高频流程。"),
        (production_success.score / 15 if 15 else 0, "生产成功率较高，运行稳定性基础较好。"),
        (volatility.score / 10 if 10 else 0, "近15日运行节奏稳定，客户已形成规律使用。"),
    ]
    risks: list[tuple[float, str]] = [
        (activation.score / 25 if 25 else 0, "账号激活不足，启动范围可能仍停留在少数账号。"),
        (active_account.score / 15 if 15 else 0, "账号活跃不足，客户尚未形成持续使用习惯。"),
        (active_app.score / 20 if 20 else 0, "活跃应用占比偏低，存在高搭建低使用风险。"),
        (deep_app.score / 15 if 15 else 0, "深度应用价值指数偏低，应用可能仍以轻量工具为主。"),
        (production_success.score / 15 if 15 else 0, "生产成功率偏低，需要排查脚本稳定性和异常原因。"),
        (volatility.score / 10 if 10 else 0, "运行波动较大，客户可能还没有稳定业务依赖。"),
    ]

    key_findings = [f"客户当前启动健康度为【{health_level}】，总分 {total_score:g} 分。"]
    key_findings.extend(text for _, text in sorted([item for item in strengths if item[0] >= 0.8], reverse=True)[:2])

    risk_points = [text for _, text in sorted([item for item in risks if item[0] < 0.6])[:3]]
    opportunity_points = _opportunities(activation, active_account, active_app, deep_app, production_success, volatility)
    suggested_actions = _suggested_actions(health_level, risk_points, deep_app, production_success, active_account, volatility)

    return {
        "key_findings": key_findings[:3],
        "risk_points": risk_points[:3],
        "opportunity_points": opportunity_points[:3],
        "suggested_csm_actions": suggested_actions[:5],
    }


def safeDivide(numerator: Any, denominator: Any) -> float | None:
    num = _as_number(numerator)
    den = _as_number(denominator)
    if num is None or den is None or den == 0:
        return None
    return round_ratio(num / den)


def clampScore(score: float, min_score: float, max_score: float) -> float:
    return round_score(max(min_score, min(max_score, score)))


def mean(values: list[float]) -> float:
    return sum(values) / len(values)


def standardDeviation(values: list[float]) -> float:
    avg = mean(values)
    return sqrt(sum((value - avg) ** 2 for value in values) / len(values))


def isEffectiveApp(app: AppUsageDetail) -> bool:
    return _number_or_zero(app.monthly_formal_runtime_hours) > 2 and _number_or_zero(app.command_line_count) > 100


def complexityWeight(command_line_count: float | None) -> float:
    lines = _number_or_zero(command_line_count)
    if lines < 300:
        return 0.1
    if lines <= 500:
        return 1.0
    return 1.5


def confidenceLevel(context: ScoreContext) -> str:
    missing_count = len(context.missing_critical_fields)
    if missing_count == 0:
        return "高"
    if missing_count <= 2:
        return "中"
    return "低"


def score_by_min_threshold(value: float, threshold_key: str) -> float:
    for item in STARTUP_HEALTH_SCORE_CONFIG["thresholds"][threshold_key]:
        if value >= item["min"]:
            return float(item["score"])
    return 0.0


def score_by_max_threshold(value: float, threshold_key: str) -> float:
    for item in STARTUP_HEALTH_SCORE_CONFIG["thresholds"][threshold_key]:
        if value <= item["max"]:
            return float(item["score"])
    return 0.0


def round_ratio(value: float) -> float:
    return round(float(value), 4)


def round_score(value: float) -> float:
    return round(float(value), 1)


def format_percent(value: float | None) -> str:
    if value is None:
        return "不可计算"
    return f"{value:.1%}"


def _resolve_total_advanced_accounts(customer: StartupHealthInput) -> float | None:
    if customer.total_advanced_accounts is not None:
        return customer.total_advanced_accounts
    if customer.account_usage_details:
        return float(len(customer.account_usage_details))
    return None


def _resolve_total_app_count(customer: StartupHealthInput) -> float | None:
    if customer.total_app_count is not None:
        return customer.total_app_count
    if customer.app_usage_details:
        return float(len(customer.app_usage_details))
    return None


def _account_values(total: float | None, count: float | None, rate_key: str, rate: float | None, active_key: bool = False) -> dict[str, Any]:
    values = {"total_advanced_accounts": total, rate_key: rate}
    values["active_advanced_accounts" if active_key else "activated_advanced_accounts"] = count
    return values


def _app_values(total: float | None, count: float | None, rate: float | None) -> dict[str, Any]:
    return {"total_app_count": total, "active_app_count": count, "active_app_rate": rate}


def _production_values(normal_count: float | None, total_count: float | None, rate: float | None) -> dict[str, Any]:
    return {
        "current_month_normal_finish_count": normal_count,
        "current_month_total_formal_run_count": total_count,
        "production_success_rate": rate,
    }


def _opportunities(
    activation: SubScore,
    active_account: SubScore,
    active_app: SubScore,
    deep_app: SubScore,
    production_success: SubScore,
    volatility: SubScore,
) -> list[str]:
    items: list[str] = []
    if activation.score >= 20 and active_account.score < 12:
        items.append("已启动账号可转化为稳定活跃账号，适合围绕关键用户做使用习惯固化。")
    if active_app.score >= 10 and deep_app.score < 12:
        items.append("已有应用基础，可选择 1-2 个高频场景做深度重构。")
    if production_success.score < 12:
        items.append("提升脚本成功率可直接改善客户生产化信心。")
    if volatility.score < 8:
        items.append("通过固定调度和日常运行节奏治理，可提升业务依赖稳定性。")
    if not items:
        items.append("当前启动质量较好，可沉淀样板流程并推动横向复制。")
    return items


def _suggested_actions(
    health_level: str,
    risk_points: list[str],
    deep_app: SubScore,
    production_success: SubScore,
    active_account: SubScore,
    volatility: SubScore,
) -> list[str]:
    if health_level == "健康":
        return [
            "进行价值萃取，把成熟流程沉淀为客户内部样板。",
            "推动稳定场景横向复制到其他部门或相邻业务线。",
            "提炼可复用行业方案，为后续续费、增购和 QBR 积累价值证据。",
        ]

    actions: list[str] = []
    if deep_app.score < 12:
        actions.append("选出 1-2 个最具潜力的高频场景做深度重构，提高运行频次和业务嵌入程度。")
    if production_success.score < 12:
        actions.append("联合 TS 或服务商优先排查失败脚本，提升生产成功率。")
    if active_account.score < 12:
        actions.append("围绕关键用户开展启用辅导，推动账号从激活转为稳定活跃。")
    if volatility.score < 8:
        actions.append("梳理固定调度任务，降低近15日运行波动。")
    if health_level == "预警" or risk_points:
        actions.append("重新对齐客户需求，回溯速赢场景并重建启动期成功标准。")
    return actions or ["持续跟踪双周指标变化，保持当前启动节奏。"]


def _as_number(value: Any) -> float | None:
    if value is None or value == "" or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            stripped = value.strip()
            return float(stripped.strip("%")) / (100 if stripped.endswith("%") else 1)
        except ValueError:
            return None
    return None


def _number_or_zero(value: Any) -> float:
    return _as_number(value) or 0.0
