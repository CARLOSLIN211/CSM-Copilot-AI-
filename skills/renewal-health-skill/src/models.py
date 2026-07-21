"""Input and output contracts for deterministic renewal health scoring."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class LooseModel(BaseModel):
    model_config = ConfigDict(extra="allow")


class CustomerInfo(LooseModel):
    organization_uuid: str | None = None
    organization_name: str | None = None
    customer_short_name: str | None = None
    customer_star_level: str | None = None
    owner_csm: str | None = None
    technical_support: str | None = None
    renewal_stage: str | None = None
    contract_start_date: str | None = None
    contract_end_date: str | None = None
    days_to_expire: int | None = None
    renewal_amount: float | None = None


class AccountMetrics(LooseModel):
    total_advanced_accounts: float | None = Field(default=None, ge=0)
    active_advanced_accounts: float | None = Field(default=None, ge=0)
    active_basic_accounts: float | None = Field(default=None, ge=0)


class RuntimeMetrics(LooseModel):
    monthly_formal_runtime_hours: float | None = Field(default=None, ge=0)
    monthly_non_debug_runtime_hours: float | None = Field(default=None, ge=0)
    monthly_total_runtime_hours: float | None = Field(default=None, ge=0)
    half_year_normal_runtime_hours: float | None = Field(default=None, ge=0)
    half_year_total_runtime_hours: float | None = Field(default=None, ge=0)
    normal_run_count: float | None = Field(default=None, ge=0)
    total_run_count: float | None = Field(default=None, ge=0)
    unattended_runtime_hours: float | None = Field(default=None, ge=0)
    total_runtime_hours: float | None = Field(default=None, ge=0)
    cumulative_total_runtime_hours: float | None = Field(default=None, ge=0)
    unattended_run_count: float | None = Field(default=None, ge=0)
    debug_runtime_hours: float | None = Field(default=None, ge=0)


class AppMetrics(LooseModel):
    monthly_new_apps: float | None = Field(default=None, ge=0)
    half_year_new_apps: float | None = Field(default=None, ge=0)
    active_apps_current_period: float | None = Field(default=None, ge=0)
    top_app_runtime_hours_current_period: float | None = Field(default=None, ge=0)


class ResourceMetrics(LooseModel):
    robot_resource_scheduling_score: float | None = None
    robot_resource_saturation: float | None = None


class JourneyBusinessMetrics(LooseModel):
    customer_journey_count_current_period: float | None = Field(default=None, ge=0)
    customer_journey_content_current_period: str | None = None
    csm_subjective_risk: bool | None = None
    csm_remark: str | None = None
    renewal_risk_reason: str | None = None


class SourcePayloads(LooseModel):
    html_extracted: dict[str, Any] = Field(default_factory=dict)
    excel_extracted: dict[str, Any] = Field(default_factory=dict)


class CustomerInput(LooseModel):
    customer: CustomerInfo = Field(default_factory=CustomerInfo)
    account_metrics: AccountMetrics = Field(default_factory=AccountMetrics)
    runtime_metrics: RuntimeMetrics = Field(default_factory=RuntimeMetrics)
    app_metrics: AppMetrics = Field(default_factory=AppMetrics)
    resource_metrics: ResourceMetrics = Field(default_factory=ResourceMetrics)
    journey_business_metrics: JourneyBusinessMetrics = Field(default_factory=JourneyBusinessMetrics)
    source_payloads: SourcePayloads = Field(default_factory=SourcePayloads)


class DimensionOutput(BaseModel):
    score: Literal[30, 60, 80, 100]
    weight: float
    weighted_score: float
    level: str
    evidence: list[str]
    used_metrics: dict[str, Any]


class HealthScoreOutput(BaseModel):
    organization_uuid: str
    organization_name: str
    customer_short_name: str
    health_score: float
    weighted_total_score: float
    raw_dimension_scores: dict[str, Literal[30, 60, 80, 100]]
    weighted_dimension_scores: dict[str, float]
    customer_health_type: str
    customer_health_type_cn: str
    cap_applied: bool
    cap_reason: list[str]
    dimension_scores: dict[str, DimensionOutput]
    derived_metrics: dict[str, Any]
    risk_signals: list[str]
    missing_fields: list[str]
    conflict_fields: list[dict[str, Any]]
    data_quality_warnings: list[str]
    field_sources: dict[str, str]
    confidence_level: Literal["HIGH", "MEDIUM", "LOW"]
    scoring_version: str = "renewal_health_score_v1.0"
