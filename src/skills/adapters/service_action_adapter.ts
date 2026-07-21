import { randomUUID } from "node:crypto";
import { mkdir, readFile, rm, writeFile } from "node:fs/promises";
import { join, resolve } from "node:path";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import type { CustomerHealthContext, HealthScoreResult } from "../../agents/csm_health_orchestrator/types.ts";
import { resolvePythonExecutable } from "../../services/python_runtime.ts";

const execFileAsync = promisify(execFile);

export interface ServiceActionInput {
  runId: string;
  stage: "startup" | "renewal";
  healthScoreResult?: HealthScoreResult;
  customerHealthContext?: CustomerHealthContext;
  recommenderInput?: Record<string, unknown>;
  options?: {
    enabled?: boolean;
    dryRun?: boolean;
  };
}

export interface ServiceActionResult {
  enabled: boolean;
  generated: boolean;
  actions: ServiceAction[];
  warnings: string[];
  summary?: string;
  raw_result?: Record<string, unknown>;
  recommender_input?: Record<string, unknown>;
}

export interface ServiceAction {
  actionId: string;
  actionType:
    | "csm_follow_up"
    | "ts_support"
    | "automation_optimization"
    | "business_review"
    | "training_enablement"
    | "renewal_risk_intervention"
    | "other";
  priority: "low" | "medium" | "high";
  title: string;
  reason: string;
  suggestedOwner?: "CSM" | "TS" | "Sales" | "Customer" | "Other";
  evidence?: string[];
}

export async function recommendServiceActions(
  input: ServiceActionInput
): Promise<ServiceActionResult> {
  if (!input.options?.enabled) {
    return {
      enabled: false,
      generated: false,
      actions: [],
      warnings: [
        "Service action recommendation is disabled by orchestrator config."
      ],
      summary: "服务动作推荐已禁用，当前未生成服务建议。",
      recommender_input: input.recommenderInput
    };
  }

  if (!input.recommenderInput) {
    return {
      enabled: true,
      generated: false,
      actions: [],
      warnings: ["Missing recommenderInput for renewal-service-action-recommender."],
      summary: "服务动作推荐输入缺失，未生成服务建议。"
    };
  }

  const tempDir = resolve("src", "outputs", "csm-service-actions", ".adapter-temp");
  await mkdir(tempDir, { recursive: true });
  const inputPath = join(tempDir, `${input.runId || randomUUID()}-service-action-input.json`);
  const outputPath = join(tempDir, `${input.runId || randomUUID()}-service-action-output.json`);

  try {
    await writeFile(inputPath, `${JSON.stringify(input.recommenderInput, null, 2)}\n`, "utf8");
    await execFileAsync(resolvePythonExecutable(), [
      "-m",
      "src.main",
      "--input",
      inputPath,
      "--output",
      outputPath
    ], {
      cwd: resolve("skills", "renewal-service-action-recommender"),
      windowsHide: true
    });

    const raw = JSON.parse(await readFile(outputPath, "utf8")) as Record<string, unknown>;
    return {
      enabled: true,
      generated: true,
      actions: normalizeActions(raw),
      warnings: [],
      summary: typeof raw.next_step === "string" ? raw.next_step : "服务动作推荐已生成。",
      raw_result: raw,
      recommender_input: input.recommenderInput
    };
  } finally {
    await rm(inputPath, { force: true });
    await rm(outputPath, { force: true });
  }
}

function normalizeActions(raw: Record<string, unknown>): ServiceAction[] {
  const suggestions = Array.isArray(raw.service_suggestions) ? raw.service_suggestions : [];
  return suggestions.map((item, index) => {
    const record = item && typeof item === "object" ? item as Record<string, unknown> : {};
    return {
      actionId: String((record.source_rule_ids as unknown[] | undefined)?.[0] ?? `service-action-${index + 1}`),
      actionType: inferActionType(String(record.action ?? "")),
      priority: normalizePriority(record.priority),
      title: String(record.action ?? `Service action ${index + 1}`),
      reason: String(record.reason ?? ""),
      suggestedOwner: normalizeOwner(record.owner),
      evidence: Array.isArray(record.source_trigger_indicators)
        ? record.source_trigger_indicators.map(String)
        : []
    };
  });
}

function inferActionType(text: string): ServiceAction["actionType"] {
  if (/TS|技术|异常|稳定|治理/.test(text)) return "ts_support";
  if (/培训|赋能|教练/.test(text)) return "training_enablement";
  if (/QBR|复盘|ROI|价值/.test(text)) return "business_review";
  if (/续费|风险|挽回/.test(text)) return "renewal_risk_intervention";
  if (/自动化|调度|应用/.test(text)) return "automation_optimization";
  return "csm_follow_up";
}

function normalizePriority(value: unknown): ServiceAction["priority"] {
  const text = String(value ?? "");
  if (text.includes("高")) return "high";
  if (text.includes("低")) return "low";
  return "medium";
}

function normalizeOwner(value: unknown): ServiceAction["suggestedOwner"] {
  const text = String(value ?? "");
  if (/TS|技术/.test(text)) return "TS";
  if (/销售|Sales/i.test(text)) return "Sales";
  if (/客户|Customer/i.test(text)) return "Customer";
  if (/CSM|客户成功/i.test(text)) return "CSM";
  return "Other";
}
