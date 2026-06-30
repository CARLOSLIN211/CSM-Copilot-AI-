import { CSM_SERVICE_ACTION_ORCHESTRATOR_CONFIG } from "./config.ts";
import type { ServiceActionInput, ServiceActionResult } from "./types.ts";
import { recommendServiceActions } from "../../skills/adapters/service_action_adapter.ts";

export async function runCsmServiceActionOrchestrator(
  input: ServiceActionInput,
  config: Partial<typeof CSM_SERVICE_ACTION_ORCHESTRATOR_CONFIG> = {}
): Promise<ServiceActionResult> {
  const resolvedConfig = { ...CSM_SERVICE_ACTION_ORCHESTRATOR_CONFIG, ...config };

  if (!resolvedConfig.enabled) {
    return {
      enabled: false,
      generated: false,
      actions: [],
      warnings: [
        "Service action orchestrator is reserved but disabled in current MVP."
      ],
      summary: "服务推荐动作模块已预留，当前 MVP 不生成服务建议。"
    };
  }

  return recommendServiceActions({
    ...input,
    options: {
      ...input.options,
      enabled: resolvedConfig.enabled,
      dryRun: resolvedConfig.dryRun
    }
  });
}
