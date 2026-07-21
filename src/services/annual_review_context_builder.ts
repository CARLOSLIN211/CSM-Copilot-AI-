import type { CustomerHealthContext, HealthScoreResult } from "../agents/csm_health_orchestrator/types.ts";
import type { ServiceActionResult } from "../skills/adapters/service_action_adapter.ts";

export function buildAnnualReviewContext(input: {
  runId: string;
  stage: "startup" | "renewal";
  healthScoreResult: HealthScoreResult;
  customerHealthContext: CustomerHealthContext;
  serviceActionResult?: ServiceActionResult;
  materialTemplateConfig?: Record<string, string>;
  options?: {
    output_dir?: string;
    product_update_blocks?: unknown[];
    case_reference_links?: string[];
  };
}): Record<string, unknown> {
  const context = input.customerHealthContext;
  const raw = input.healthScoreResult.raw_result ?? {};
  const derived = readRecord(raw.derived_metrics) ?? {};
  const serviceRaw = input.serviceActionResult?.raw_result ?? {};

  const serviceSuggestions = readArray(serviceRaw.service_suggestions);

  return {
    customer_name: context.identity.organization_name || input.healthScoreResult.organization_name,
    customer_short_name: context.identity.customer_short_name || input.healthScoreResult.customer_short_name,
    organization_uuid: context.identity.organization_uuid || input.healthScoreResult.organization_uuid,
    customer_level: context.contract.customer_star_level,
    csm_name: context.contract.customer_success,
    technical_support_name: context.contract.technical_support,
    contract_start_date: context.contract.contract_start_date,
    days_to_expire: context.contract.days_to_expire,
    renewal_stage: context.contract.rpa_renewal_stage ?? (input.stage === "renewal" ? "续费期" : "启动期"),
    total_advanced_accounts: context.usage.total_advanced_accounts,
    active_advanced_accounts: context.usage.active_advanced_accounts,
    active_basic_accounts: context.usage.active_basic_accounts,
    advanced_account_saturation: derived.advanced_account_saturation,
    monthly_avg_formal_runtime_hours: derived.monthly_formal_runtime_hours,
    half_year_formal_runtime_hours: derived.half_year_formal_runtime_hours,
    half_year_total_runtime_hours: context.usage.half_year_total_run_hours,
    formal_runtime_ratio: derived.formal_runtime_ratio,
    unattended_runtime_hours: context.usage.unattended_run_hours,
    total_runtime_hours: context.usage.total_run_hours,
    unattended_ratio: derived.unattended_ratio,
    normal_run_count: context.usage.normal_run_count,
    total_run_count: context.usage.total_run_count,
    normal_end_rate: derived.normal_finish_rate,
    active_app_count: context.apps.active_apps_current_period,
    new_app_count: context.apps.current_month_new_apps,
    half_year_new_app_count: context.apps.half_year_new_apps,
    top_app_runtime_hours: context.apps.top_apps_accumulated_hours,
    health_score: input.healthScoreResult.health_score,
    customer_category: readCustomerCategory(input.serviceActionResult, input.healthScoreResult),
    dimension_scores: input.healthScoreResult.dimension_scores,
    scoring_reasons: buildScoringReasons(input.healthScoreResult),
    risk_points: input.healthScoreResult.risk_signals ?? [],
    opportunity_points: readArray(serviceRaw.risk_or_opportunity_notes),
    customer_current_status: readRecord(serviceRaw.current_situation)?.summary,
    trigger_indicators: serviceSuggestions.map((item) => suggestionObservation(item)).filter(Boolean),
    recommended_actions: serviceSuggestions,
    required_materials: readArray(serviceRaw.materials_to_prepare),
    action_priority: firstSuggestionPriority(serviceRaw),
    csm_follow_up_items: serviceSuggestions.map((item) => readRecord(item)?.expected_output).filter(Boolean),
    customer_journeys: context.journey_and_business.customer_journey_content,
    ticket_summary: context.operations.ticket_summary,
    open_ticket_count: context.operations.ticket_summary?.open_ticket_count,
    overdue_ticket_count: context.operations.ticket_summary?.overdue_ticket_count,
    high_priority_ticket_count: context.operations.ticket_summary?.high_priority_ticket_count,
    material_template_links: input.materialTemplateConfig ?? {},
    product_update_blocks: input.options?.product_update_blocks ?? [],
    case_reference_links: input.options?.case_reference_links ?? [],
    output_dir: input.options?.output_dir ?? "src/outputs/csm-health-score/automation-value-reports"
  };
}

function readCustomerCategory(serviceActionResult: ServiceActionResult | undefined, healthScoreResult: HealthScoreResult): string {
  const raw = serviceActionResult?.raw_result ?? {};
  return String(raw.display_customer_type ?? raw.original_customer_type ?? healthScoreResult.customer_health_type_cn ?? healthScoreResult.customer_health_type ?? "");
}

function buildScoringReasons(healthScoreResult: HealthScoreResult): string[] {
  const dimensions = readRecord(healthScoreResult.dimension_scores) ?? {};
  return Object.entries(dimensions).flatMap(([dimension, value]) => {
    const evidence = readRecord(value)?.evidence;
    return Array.isArray(evidence) ? evidence.map((item) => `${dimension}: ${String(item)}`) : [];
  });
}

function firstSuggestionPriority(serviceRaw: Record<string, unknown>): unknown {
  return readRecord(readArray(serviceRaw.service_suggestions)[0])?.priority;
}

function suggestionObservation(value: unknown): string | undefined {
  const suggestion = readRecord(value);
  if (!suggestion) {
    return undefined;
  }
  const indicators = readArray(suggestion.source_trigger_indicators).map(String).filter(Boolean);
  if (indicators.length > 0) {
    return indicators.join("；");
  }
  const reason = suggestion.reason;
  return reason ? String(reason) : undefined;
}

function readRecord(value: unknown): Record<string, unknown> | undefined {
  return value && typeof value === "object" && !Array.isArray(value) ? value as Record<string, unknown> : undefined;
}

function readArray(value: unknown): unknown[] {
  return Array.isArray(value) ? value : [];
}
