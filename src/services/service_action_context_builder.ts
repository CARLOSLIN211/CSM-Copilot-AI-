import type { CustomerHealthContext, HealthScoreResult } from "../agents/csm_health_orchestrator/types.ts";
import type { ServiceActionInput } from "../skills/adapters/service_action_adapter.ts";

export function buildServiceActionContext(input: {
  runId: string;
  stage: "startup" | "renewal";
  healthScoreResult: HealthScoreResult;
  customerHealthContext: CustomerHealthContext;
  materialTemplateConfig?: Record<string, string>;
  enabled?: boolean;
  dryRun?: boolean;
}): ServiceActionInput {
  return {
    runId: input.runId,
    stage: input.stage,
    healthScoreResult: input.healthScoreResult,
    customerHealthContext: input.customerHealthContext,
    recommenderInput: buildRenewalServiceActionPayload(input),
    options: {
      enabled: input.enabled,
      dryRun: input.dryRun
    }
  };
}

export function buildRenewalServiceActionPayload(input: {
  stage: "startup" | "renewal";
  healthScoreResult: HealthScoreResult;
  customerHealthContext: CustomerHealthContext;
  materialTemplateConfig?: Record<string, string>;
}): Record<string, unknown> {
  const raw = input.healthScoreResult.raw_result ?? {};
  const derived = readRecord(raw.derived_metrics) ?? {};
  const questionnaireRaw = input.customerHealthContext.source_payloads.questionnaire.raw_result ?? {};
  const questionScores = readRecord(questionnaireRaw.question_scores) ?? {};
  const answers = input.customerHealthContext.source_payloads.questionnaire.answers ?? {};
  const metrics = buildMetrics(input.customerHealthContext, derived);
  const csmInputs = buildCsmInputs(input.customerHealthContext, answers, questionScores);

  return {
    customer_name: input.customerHealthContext.identity.organization_name || input.healthScoreResult.organization_name,
    customer_stage: input.stage === "renewal" ? "续费期" : "启动期",
    days_to_expire: input.customerHealthContext.contract.days_to_expire,
    health_score: input.healthScoreResult.health_score,
    customer_type: mapCustomerType(input.healthScoreResult, csmInputs),
    score_basis: buildScoreBasis(input.healthScoreResult),
    metrics,
    csm_inputs: csmInputs,
    material_template_config: input.materialTemplateConfig ?? {}
  };
}

function buildMetrics(context: CustomerHealthContext, derived: Record<string, unknown>): Record<string, unknown> {
  const normalEndRate = numberValue(derived.normal_finish_rate);
  return compactRecord({
    advanced_account_saturation: numberValue(derived.advanced_account_saturation),
    monthly_formal_run_hours: numberValue(derived.monthly_formal_runtime_hours) ?? context.usage.current_month_non_debug_hours,
    half_year_formal_run_hours: numberValue(derived.half_year_formal_runtime_hours) ?? context.usage.half_year_normal_run_hours,
    half_year_total_runtime_hours: context.usage.half_year_total_run_hours,
    total_runtime_hours: context.usage.total_run_hours,
    formal_run_ratio: numberValue(derived.formal_runtime_ratio),
    unattended_ratio: numberValue(derived.unattended_ratio),
    normal_end_rate: normalEndRate,
    abnormal_or_cancel_ratio: numberValue(derived.abnormal_finish_rate),
    active_app_count: context.apps.active_apps_current_period,
    new_app_count: context.apps.current_month_new_apps,
    long_term_new_app_count_low: typeof context.apps.half_year_new_apps === "number" ? context.apps.half_year_new_apps <= 2 : undefined,
    max_single_app_run_hours: context.apps.top_apps_accumulated_hours,
    robot_resource_saturation: readNumber(context.operations.robot_resource_scheduling_score),
    scheduled_robot_account_count: context.usage.active_advanced_accounts,
    total_advanced_account_count: context.usage.total_advanced_accounts,
    monthly_formal_run_hours_trend: "unknown",
    new_app_count_trend: "unknown",
    active_app_business_coverage: "unknown",
    normal_run_count: context.usage.normal_run_count,
    total_run_count: context.usage.total_run_count,
    unattended_runtime_hours: context.usage.unattended_run_hours
  });
}

function buildCsmInputs(
  context: CustomerHealthContext,
  answers: Record<string, unknown>,
  questionScores: Record<string, unknown>
): Record<string, unknown> {
  const upsellSignals = Array.isArray(answers.upsell_signals) ? answers.upsell_signals.map(String) : [];
  const keyPersonStatus = String(answers.key_person_status ?? "");
  const salesStatus = String(answers.sales_relationship_status ?? "");
  const automationOwnerStatus = String(answers.automation_owner_status ?? "");
  const appBuildStatus = String(answers.app_build_status ?? "");
  const businessDemandStatus = String(answers.business_demand_status ?? "");
  const valueRecognitionStatus = String(answers.value_recognition_status ?? "");

  const hasExpansionSignal = upsellSignals.some((value) => !["no_opportunity", "unknown"].includes(value));
  return {
    has_expansion_signal: hasExpansionSignal,
    has_budget_risk: ["risky", "bad"].includes(salesStatus),
    has_key_person_change: ["changed_not_reconnected", "unclear_key_person"].includes(keyPersonStatus),
    has_new_department_interest: upsellSignals.includes("new_department_expansion"),
    has_new_scenario_interest: upsellSignals.includes("new_scenario"),
    has_new_function_interest: upsellSignals.includes("account_expansion") || upsellSignals.includes("robot_resource_expansion"),
    has_ai_interest: upsellSignals.includes("ai_workos_opportunity"),
    has_customer_complaint: salesStatus === "bad" || valueRecognitionStatus === "no_recognition",
    has_stable_visit_record: typeof context.journey_and_business.customer_journey_count === "number"
      ? context.journey_and_business.customer_journey_count > 0
      : false,
    has_training_record: appBuildStatus === "continuous_building",
    has_project_record: ["continuous_building", "occasional_building"].includes(appBuildStatus),
    has_qbr_record: false,
    has_clear_renewal_contact: ["stable", "changed_reconnected"].includes(keyPersonStatus),
    has_clear_procurement_process: Boolean(context.contract.rpa_renewal_stage),
    has_clear_business_package: businessDemandStatus === "continuous_demand",
    has_clear_expire_timeline: typeof context.contract.days_to_expire === "number",
    has_industry_tag: false,
    has_clear_application_scope: ["continuous_building", "occasional_building"].includes(appBuildStatus),
    has_stable_roi_proof: valueRecognitionStatus === "clear_recognition",
    sales_feedback_poor_response: salesStatus === "risky",
    sales_feedback_bad_relationship: salesStatus === "bad",
    csm_note: [
      context.journey_and_business.csm_notes,
      context.journey_and_business.questionnaire_score.summary,
      JSON.stringify(questionScores)
    ].filter(Boolean).join("\n")
  };
}

function mapCustomerType(
  healthScoreResult: HealthScoreResult,
  csmInputs: Record<string, unknown>
): "风险客户" | "平续客户" | "增购客户" {
  const type = healthScoreResult.customer_health_type;
  if (type === "D_HIGH_RISK" || type === "C_ATTENTION_REQUIRED") return "风险客户";
  if (type === "A_HEALTHY_HIGH_VALUE") return "增购客户";
  if (healthScoreResult.health_score < 70) return "风险客户";
  if (healthScoreResult.health_score >= 85 || csmInputs.has_expansion_signal === true) return "增购客户";
  return "平续客户";
}

function buildScoreBasis(healthScoreResult: HealthScoreResult): string[] {
  const rawDimensionScores = readRecord(healthScoreResult.dimension_scores) ?? {};
  const evidence = Object.entries(rawDimensionScores)
    .flatMap(([dimension, value]) => {
      const record = readRecord(value);
      const items = Array.isArray(record?.evidence) ? record.evidence.map(String) : [];
      return items.map((item) => `${dimension}: ${item}`);
    });
  return [
    ...evidence,
    ...(healthScoreResult.risk_signals ?? [])
  ];
}

function readRecord(value: unknown): Record<string, unknown> | undefined {
  return value && typeof value === "object" && !Array.isArray(value) ? value as Record<string, unknown> : undefined;
}

function numberValue(value: unknown): number | undefined {
  return typeof value === "number" && Number.isFinite(value) ? value : undefined;
}

function readNumber(value: unknown): number | undefined {
  if (typeof value !== "number" || !Number.isFinite(value)) return undefined;
  return value > 1 ? value / 100 : value;
}

function compactRecord(record: Record<string, unknown>): Record<string, unknown> {
  return Object.fromEntries(
    Object.entries(record).filter(([, value]) => value !== undefined && value !== null && value !== "")
  );
}
