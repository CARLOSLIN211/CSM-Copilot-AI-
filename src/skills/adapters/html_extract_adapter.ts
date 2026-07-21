import { randomUUID } from "node:crypto";
import { mkdir, readFile, rm, writeFile } from "node:fs/promises";
import { join, resolve } from "node:path";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import type { HtmlExtractResult, ResolvedCustomerStage } from "../../agents/csm_health_orchestrator/types.ts";
import { resolvePythonExecutable } from "../../services/python_runtime.ts";

const execFileAsync = promisify(execFile);

export async function extractHtmlReport(input: {
  filePath: string;
  stage?: ResolvedCustomerStage;
}): Promise<HtmlExtractResult> {
  if (input.filePath.toLowerCase().endsWith(".json")) {
    return normalizeHtmlExtract(JSON.parse(await readFile(input.filePath, "utf8")));
  }

  const tempDir = resolve("src", "outputs", "csm-health-score", ".adapter-temp");
  await mkdir(tempDir, { recursive: true });
  const outputPath = join(tempDir, `${randomUUID()}-html.json`);

  try {
    await execFileAsync(resolvePythonExecutable(), [
      "-m",
      "automation_productivity_report_extractor.extractor",
      "--input",
      input.filePath,
      "--output",
      outputPath
    ], {
      cwd: resolve("skills", "automation-productivity-report-extractor"),
      windowsHide: true
    });
    return normalizeHtmlExtract(JSON.parse(await readFile(outputPath, "utf8")));
  } finally {
    await rm(outputPath, { force: true });
  }
}

function normalizeHtmlExtract(raw: Record<string, unknown>): HtmlExtractResult {
  const phase = readRecord(raw.renewal_phase) ?? raw;
  return {
    organization_uuid: text(phase.organization_uuid ?? raw.organization_uuid),
    organization_name: text(phase.organization_name ?? raw.organization_name),
    customer_short_name: text(phase.customer_short_name ?? raw.customer_short_name),
    total_advanced_accounts: numberValue(phase.total_advanced_account_count ?? raw.total_advanced_account_count),
    active_advanced_accounts: numberValue(phase.active_advanced_account_count ?? raw.active_advanced_account_count),
    active_basic_accounts: numberValue(phase.active_basic_account_count ?? raw.active_basic_account_count),
    current_month_non_debug_hours: numberValue(phase.current_month_non_debug_duration_hours ?? raw.current_month_non_debug_duration_hours),
    half_year_normal_run_hours: numberValue(phase.half_year_normal_duration_hours ?? raw.half_year_normal_duration_hours),
    half_year_total_run_hours: numberValue(phase.half_year_total_duration_hours ?? raw.half_year_total_duration_hours),
    normal_run_count: numberValue(phase.normal_run_count ?? raw.normal_run_count),
    total_run_count: numberValue(phase.total_run_count ?? raw.total_run_count),
    unattended_run_hours: numberValue(phase.unattended_duration_hours ?? raw.unattended_duration_hours),
    total_run_hours: numberValue(phase.total_duration_hours ?? raw.total_duration_hours),
    current_month_new_apps: numberValue(phase.current_month_new_app_count ?? raw.current_month_new_app_count),
    half_year_new_apps: numberValue(phase.half_year_new_app_count ?? raw.half_year_new_app_count),
    active_apps_current_period: numberValue(phase.current_active_app_count ?? raw.current_active_app_count),
    top_apps_accumulated_hours: numberValue(phase.period_top_app_duration_hours ?? raw.period_top_app_duration_hours),
    robot_resource_scheduling_score: numberValue(phase.robot_resource_scheduling_score ?? raw.robot_resource_scheduling_score),
    raw_evidence: raw,
    warnings: Array.isArray(raw.warnings) ? raw.warnings.map(String) : []
  };
}

function readRecord(value: unknown): Record<string, unknown> | undefined {
  return value && typeof value === "object" && !Array.isArray(value) ? value as Record<string, unknown> : undefined;
}

function text(value: unknown): string | undefined {
  return typeof value === "string" ? value : undefined;
}

function numberValue(value: unknown): number | null | undefined {
  if (value === null) return null;
  if (typeof value === "number") return value;
  if (typeof value === "string" && value.trim() !== "") {
    const parsed = Number(value.replace(/,/g, ""));
    return Number.isFinite(parsed) ? parsed : undefined;
  }
  return undefined;
}
