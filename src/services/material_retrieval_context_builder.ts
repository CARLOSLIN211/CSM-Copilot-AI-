import type { CustomerHealthContext, HealthScoreResult } from "../agents/csm_health_orchestrator/types.ts";
import type { ServiceActionResult } from "../skills/adapters/service_action_adapter.ts";

export function buildMaterialRetrievalContext(input: {
  stage: "startup" | "renewal";
  healthScoreResult: HealthScoreResult;
  customerHealthContext: CustomerHealthContext;
  serviceActionResult: ServiceActionResult;
}): Record<string, unknown> {
  const raw = input.serviceActionResult.raw_result ?? {};
  const serviceSuggestions = readArray(raw.service_suggestions);
  const triggerItems = readArray(raw.trigger_action_items);

  return {
    customer_name: input.customerHealthContext.identity.organization_name || input.healthScoreResult.organization_name,
    customer_stage: input.stage === "renewal" ? "续费期" : "启动期",
    customer_type: String(
      raw.display_customer_type
        ?? raw.original_customer_type
        ?? input.healthScoreResult.customer_health_type_cn
        ?? input.healthScoreResult.customer_health_type
        ?? ""
    ),
    service_recommendations: serviceSuggestions.map((suggestion, index) => normalizeSuggestion(
      suggestion,
      triggerItems,
      index
    ))
  };
}

function normalizeSuggestion(
  suggestion: unknown,
  triggerItems: unknown[],
  index: number
): Record<string, unknown> {
  const record = readRecord(suggestion) ?? {};
  const actionName = String(record.action ?? record.recommended_action ?? record.action_name ?? `服务动作${index + 1}`);
  const sourceIndicators = readArray(record.source_trigger_indicators).map(String).filter(Boolean);

  return {
    action_name: actionName,
    action_type: inferActionType(actionName),
    priority: record.priority ?? "",
    reason: record.reason ?? "",
    trigger_indicators: sourceIndicators.length > 0
      ? sourceIndicators
      : triggerItems.map((item) => readRecord(item)?.trigger_indicator).filter(Boolean),
    expected_goal: record.expected_output ?? "",
    material_needs: [
      ...readArray(record.materials).map(String),
      ...readArray(record.materials_to_prepare).map(String)
    ].filter(Boolean)
  };
}

function inferActionType(actionName: string): string {
  if (/QBR|复盘|Review|ROI|高层/.test(actionName)) return "年度复盘/QBR";
  if (/报价|商务|续费/.test(actionName)) return "续费报价/商务方案";
  if (/降价|减购|异议|风险/.test(actionName)) return "续费风险处理";
  if (/异常|稳定|治理|运维/.test(actionName)) return "异常治理/稳定性优化";
  if (/增购|扩容|新场景|新部门/.test(actionName)) return "增购推进/场景拓展";
  return "";
}

function readRecord(value: unknown): Record<string, unknown> | undefined {
  return value && typeof value === "object" && !Array.isArray(value) ? value as Record<string, unknown> : undefined;
}

function readArray(value: unknown): unknown[] {
  return Array.isArray(value) ? value : [];
}
