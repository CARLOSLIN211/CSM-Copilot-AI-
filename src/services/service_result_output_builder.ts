import type { CustomerHealthContext, HealthScoreResult } from "../agents/csm_health_orchestrator/types.ts";
import type { MaterialRetrievalResult } from "../skills/adapters/material_retrieval_adapter.ts";
import type { ServiceAction, ServiceActionResult } from "../skills/adapters/service_action_adapter.ts";

export interface ServiceResultOutput {
  organization_uuid: string;
  customer_name: string;
  customer_short_name: string;
  customer_stage: "启动期" | "续费期";
  customer_type: string;
  health_score: number;
  boss_detail_url: string;
  summary: {
    total_actions: number;
    total_materials: number;
    unmatched_action_count: number;
  };
  service_items: ServiceResultItem[];
  unmatched_actions: unknown[];
  markdown: string;
}

export interface ServiceResultItem {
  action_name: string;
  action_type: string;
  priority: string;
  owner: string;
  reason: string;
  expected_output: string;
  trigger_indicators: string[];
  recommended_materials: ServiceResultMaterial[];
}

export interface ServiceResultMaterial {
  material_name: string;
  material_url: string;
  material_type: string;
  material_group: string;
  match_level: string;
  match_score: number | null;
  usage_suggestion: string;
}

export function buildServiceResultOutput(input: {
  stage: "startup" | "renewal";
  healthScoreResult: HealthScoreResult;
  customerHealthContext: CustomerHealthContext;
  serviceActionResult: ServiceActionResult;
  materialRetrievalResult: MaterialRetrievalResult;
}): ServiceResultOutput {
  const serviceRaw = input.serviceActionResult.raw_result ?? {};
  const materialRaw = input.materialRetrievalResult.raw_result ?? {};
  const suggestions = readArray(serviceRaw.service_suggestions);
  const actionMaterials = readArray(materialRaw.action_materials);

  const serviceItems = suggestions.length > 0
    ? suggestions.map((suggestion, index) => buildItemFromSuggestion(suggestion, actionMaterials, input.serviceActionResult.actions[index]))
    : input.serviceActionResult.actions.map((action) => buildItemFromNormalizedAction(action, actionMaterials));

  const unmatchedActions = readArray(materialRaw.unmatched_actions);
  const output: Omit<ServiceResultOutput, "markdown"> = {
    organization_uuid: input.customerHealthContext.identity.organization_uuid || input.healthScoreResult.organization_uuid,
    customer_name: input.customerHealthContext.identity.organization_name || input.healthScoreResult.organization_name,
    customer_short_name: input.customerHealthContext.identity.customer_short_name || input.healthScoreResult.customer_short_name,
    customer_stage: input.stage === "renewal" ? "续费期" : "启动期",
    customer_type: readCustomerType(serviceRaw, input.healthScoreResult),
    health_score: input.healthScoreResult.health_score,
    boss_detail_url: buildBossDetailUrl(input.customerHealthContext.identity.organization_uuid || input.healthScoreResult.organization_uuid),
    summary: {
      total_actions: serviceItems.length,
      total_materials: serviceItems.reduce((sum, item) => sum + item.recommended_materials.length, 0),
      unmatched_action_count: unmatchedActions.length
    },
    service_items: serviceItems,
    unmatched_actions: unmatchedActions
  };

  return {
    ...output,
    markdown: renderMarkdown(output)
  };
}

function buildItemFromSuggestion(
  value: unknown,
  actionMaterials: unknown[],
  fallbackAction?: ServiceAction
): ServiceResultItem {
  const suggestion = readRecord(value) ?? {};
  const actionName = String(suggestion.action ?? suggestion.recommended_action ?? fallbackAction?.title ?? "");
  const matchedMaterials = findMatchedMaterials(actionName, actionMaterials);
  return {
    action_name: actionName,
    action_type: inferActionType(actionName),
    priority: String(suggestion.priority ?? fallbackAction?.priority ?? ""),
    owner: String(suggestion.owner ?? fallbackAction?.suggestedOwner ?? ""),
    reason: String(suggestion.reason ?? fallbackAction?.reason ?? ""),
    expected_output: String(suggestion.expected_output ?? ""),
    trigger_indicators: readArray(suggestion.source_trigger_indicators).map(String).filter(Boolean),
    recommended_materials: matchedMaterials
  };
}

function buildItemFromNormalizedAction(action: ServiceAction, actionMaterials: unknown[]): ServiceResultItem {
  return {
    action_name: action.title,
    action_type: action.actionType,
    priority: action.priority,
    owner: action.suggestedOwner ?? "",
    reason: action.reason,
    expected_output: "",
    trigger_indicators: action.evidence ?? [],
    recommended_materials: findMatchedMaterials(action.title, actionMaterials)
  };
}

function findMatchedMaterials(actionName: string, actionMaterials: unknown[]): ServiceResultMaterial[] {
  const matchedAction = actionMaterials
    .map(readRecord)
    .find((item) => item && String(item.action_name ?? "") === actionName);
  return readArray(matchedAction?.matched_materials).map((item) => {
    const material = readRecord(item) ?? {};
    return {
      material_name: String(material.material_name ?? ""),
      material_url: String(material.material_url ?? ""),
      material_type: String(material.material_type ?? ""),
      material_group: String(material.material_group ?? ""),
      match_level: String(material.match_level ?? ""),
      match_score: typeof material.match_score === "number" ? material.match_score : null,
      usage_suggestion: String(material.usage_suggestion ?? "")
    };
  });
}

function readCustomerType(serviceRaw: Record<string, unknown>, healthScoreResult: HealthScoreResult): string {
  return String(
    serviceRaw.display_customer_type
      ?? serviceRaw.original_customer_type
      ?? healthScoreResult.customer_health_type_cn
      ?? healthScoreResult.customer_health_type
      ?? ""
  );
}

function renderMarkdown(output: Omit<ServiceResultOutput, "markdown">): string {
  const lines = [
    "# CSM 服务结果输出",
    "",
    `客户名称：${output.customer_name}`,
    `BOSS系统：[打开客户详情](${output.boss_detail_url || "待补充"})`,
    `客户阶段：${output.customer_stage}`,
    `客户分类：${output.customer_type || "待补充"}`,
    `健康分：${output.health_score}`,
    "",
    "## 服务动作与材料",
    ""
  ];

  output.service_items.forEach((item, index) => {
    lines.push(`### ${index + 1}. ${item.action_name || "待补充"}`);
    lines.push(`- 优先级：${item.priority || "待补充"}`);
    lines.push(`- 建议负责人：${item.owner || "待补充"}`);
    lines.push(`- 推荐原因：${item.reason || "待补充"}`);
    if (item.expected_output) lines.push(`- 预期产出：${item.expected_output}`);
    if (item.trigger_indicators.length > 0) lines.push(`- 触发依据：${item.trigger_indicators.join("；")}`);
    lines.push("- 推荐配套材料：");
    if (item.recommended_materials.length === 0) {
      lines.push("  - 待补充");
    } else {
      item.recommended_materials.forEach((material) => {
        lines.push(`  - ${material.material_name}：${material.material_url}`);
      });
    }
    lines.push("");
  });

  if (output.unmatched_actions.length > 0) {
    lines.push("## 未匹配材料的动作");
    for (const item of output.unmatched_actions) {
      const record = readRecord(item) ?? {};
      lines.push(`- ${record.action_name ?? "待补充"}：${record.reason ?? "知识库中未找到足够匹配且带链接的材料"}`);
    }
    lines.push("");
  }

  return lines.join("\n");
}

function buildBossDetailUrl(organizationUuid: string): string {
  if (!organizationUuid) return "";
  return `https://boss.shadow-rpa.net/simple/manage/microApp/boss/busi/enterpriseDetail?organizationUuid=${encodeURIComponent(organizationUuid)}`;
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
