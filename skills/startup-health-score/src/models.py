"""Input and output contracts for startup health scoring."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class LooseModel(BaseModel):
    model_config = ConfigDict(extra="allow")


class AccountUsageDetail(LooseModel):
    account_id: str | None = None
    account_name: str | None = None
    recent_15_workday_avg_formal_runtime_hours: float | None = Field(default=None, ge=0)


class AppUsageDetail(LooseModel):
    app_id: str | None = None
    app_name: str | None = None
    monthly_formal_runtime_hours: float | None = Field(default=None, ge=0)
    command_line_count: float | None = Field(default=None, ge=0)


class StartupHealthInput(LooseModel):
    organization_uuid: str | None = None
    organization_name: str = ""
    customer_short_name: str | None = None
    customer_star_level: str | None = None
    csm_owner: str | None = None
    technical_support: str | None = None
    rpa_stage: str | None = None
    contract_start_date: str | None = None
    contract_end_date: str | None = None
    days_since_contract_start: int | None = Field(default=None, ge=0)
    days_to_expire: int | None = None

    total_advanced_accounts: float | None = Field(default=None, ge=0)
    activated_advanced_accounts: float | None = Field(default=None, ge=0)
    active_advanced_accounts: float | None = Field(default=None, ge=0)
    account_usage_details: list[AccountUsageDetail] | None = None

    total_app_count: float | None = Field(default=None, ge=0)
    active_app_count: float | None = Field(default=None, ge=0)
    app_usage_details: list[AppUsageDetail] | None = None

    current_month_formal_runtime_hours: float | None = Field(default=None, ge=0)
    current_month_total_runtime_hours: float | None = Field(default=None, ge=0)
    current_month_normal_finish_count: float | None = Field(default=None, ge=0)
    current_month_total_formal_run_count: float | None = Field(default=None, ge=0)
    current_month_total_run_count: float | None = Field(default=None, ge=0)
    recent_15_days_runtime_hours: list[float] | None = None
    recent_15_workday_avg_runtime_hours: float | None = Field(default=None, ge=0)

    monthly_new_app_count: float | None = Field(default=None, ge=0)
    half_year_new_app_count: float | None = Field(default=None, ge=0)
    active_basic_accounts: float | None = Field(default=None, ge=0)
    unattended_runtime_hours: float | None = Field(default=None, ge=0)
    total_runtime_hours: float | None = Field(default=None, ge=0)
    customer_journey_count: float | None = Field(default=None, ge=0)
    customer_journey_content: str | None = None
    csm_subjective_risk: str | None = None
    csm_notes: str | None = None


class StartupRateScore(BaseModel):
    score: float
    max_score: Literal[40] = 40
    activation_score: float
    active_account_score: float
    activation_rate: float | None = None
    active_account_rate: float | None = None
    reason: str


class PenetrationScore(BaseModel):
    score: float
    max_score: Literal[35] = 35
    active_app_score: float
    deep_app_score: float
    active_app_rate: float | None = None
    value_index_vi: float | None = None
    reason: str


class StabilityScore(BaseModel):
    score: float
    max_score: Literal[25] = 25
    production_success_score: float
    volatility_score: float
    production_success_rate: float | None = None
    runtime_volatility: float | None = None
    reason: str


class ModuleScores(BaseModel):
    startup_rate: StartupRateScore
    penetration: PenetrationScore
    stability: StabilityScore


class AccountDetails(BaseModel):
    total_advanced_accounts: float | None = None
    activated_advanced_accounts: float | None = None
    active_advanced_accounts: float | None = None
    activation_rate: float | None = None
    active_account_rate: float | None = None


class AppValueDetail(BaseModel):
    app_id: str | None = None
    app_name: str | None = None
    monthly_formal_runtime_hours: float | None = None
    command_line_count: float | None = None
    complexity_weight: float | None = None
    weighted_runtime_value: float | None = None
    is_effective_app: bool


class AppDetails(BaseModel):
    total_app_count: float | None = None
    active_app_count: float | None = None
    active_app_rate: float | None = None
    value_index_vi: float | None = None
    app_value_details: list[AppValueDetail] | None = None


class StabilityDetails(BaseModel):
    production_success_rate: float | None = None
    runtime_volatility: float | None = None
    recent_15_days_avg_runtime_hours: float | None = None
    recent_15_days_std_runtime_hours: float | None = None


class CalculationDetails(BaseModel):
    account_details: AccountDetails
    app_details: AppDetails
    stability_details: StabilityDetails


class StartupHealthScoreResult(BaseModel):
    organization_uuid: str | None = None
    organization_name: str
    customer_short_name: str | None = None
    model_version: Literal["startup-health-score-v3"] = "startup-health-score-v3"
    total_score: float
    health_level: Literal["健康", "合格", "预警"]
    module_scores: ModuleScores
    key_findings: list[str]
    risk_points: list[str]
    opportunity_points: list[str]
    suggested_csm_actions: list[str]
    calculation_details: CalculationDetails
    confidence: Literal["高", "中", "低"]
    warnings: list[str]
