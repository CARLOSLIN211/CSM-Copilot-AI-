import { randomUUID } from "node:crypto";
import { mkdir, readFile, rm, writeFile } from "node:fs/promises";
import { join, resolve } from "node:path";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import type { CustomerHealthContext, HealthScoreResult } from "../../agents/csm_health_orchestrator/types.ts";
import { resolvePythonExecutable } from "../../services/python_runtime.ts";

const execFileAsync = promisify(execFile);

export async function scoreRenewalHealth(input: CustomerHealthContext): Promise<HealthScoreResult> {
  const tempDir = resolve("src", "outputs", "csm-health-score", ".adapter-temp");
  await mkdir(tempDir, { recursive: true });
  const inputPath = join(tempDir, `${randomUUID()}-health-input.json`);
  const outputPath = join(tempDir, `${randomUUID()}-health-output.json`);

  try {
    await writeFile(inputPath, JSON.stringify(toRenewalHealthSkillInput(input), null, 2), "utf8");
    await execFileAsync(resolvePythonExecutable(), [
      "-m",
      "src.main",
      "--input",
      inputPath,
      "--output",
      outputPath
    ], {
      cwd: resolve("skills", "renewal-health-skill"),
      windowsHide: true
    });
    const raw = JSON.parse(await readFile(outputPath, "utf8"));
    return normalizeHealthScore(raw);
  } finally {
    await rm(inputPath, { force: true });
    await rm(outputPath, { force: true });
  }
}

function toRenewalHealthSkillInput(context: CustomerHealthContext) {
  return {
    customer: {
      organization_uuid: context.identity.organization_uuid,
      organization_name: context.identity.organization_name,
      customer_short_name: context.identity.customer_short_name,
      customer_star_level: context.contract.customer_star_level,
      owner_csm: context.contract.customer_success,
      technical_support: context.contract.technical_support,
      renewal_stage: context.contract.rpa_renewal_stage,
      contract_start_date: context.contract.contract_start_date,
      days_to_expire: context.contract.days_to_expire,
      renewal_amount: context.contract.renewal_amount
    },
    account_metrics: {
      total_advanced_accounts: context.usage.total_advanced_accounts,
      active_advanced_accounts: context.usage.active_advanced_accounts,
      active_basic_accounts: context.usage.active_basic_accounts
    },
    runtime_metrics: {
      monthly_non_debug_runtime_hours: context.usage.current_month_non_debug_hours,
      half_year_normal_runtime_hours: context.usage.half_year_normal_run_hours,
      half_year_total_runtime_hours: context.usage.half_year_total_run_hours,
      normal_run_count: context.usage.normal_run_count,
      total_run_count: context.usage.total_run_count,
      unattended_runtime_hours: context.usage.unattended_run_hours,
      total_runtime_hours: context.usage.total_run_hours
    },
    app_metrics: {
      monthly_new_apps: context.apps.current_month_new_apps,
      half_year_new_apps: context.apps.half_year_new_apps,
      active_apps_current_period: context.apps.active_apps_current_period,
      top_app_runtime_hours_current_period: context.apps.top_apps_accumulated_hours
    },
    resource_metrics: {
      robot_resource_scheduling_score: context.operations.robot_resource_scheduling_score
    },
    journey_business_metrics: {
      customer_journey_count_current_period: context.journey_and_business.customer_journey_count,
      customer_journey_content_current_period: context.journey_and_business.customer_journey_content,
      csm_subjective_risk: context.journey_and_business.csm_subjective_risk,
      csm_remark: context.journey_and_business.csm_notes,
      renewal_risk_reason: context.journey_and_business.questionnaire_score.summary
    },
    source_payloads: {
      html_extracted: context.source_payloads.html_extracted,
      excel_extracted: context.source_payloads.excel_extracted
    }
  };
}

function normalizeHealthScore(raw: Record<string, unknown>): HealthScoreResult {
  return {
    organization_uuid: String(raw.organization_uuid ?? ""),
    organization_name: String(raw.organization_name ?? ""),
    customer_short_name: String(raw.customer_short_name ?? ""),
    health_score: Number(raw.health_score ?? 0),
    customer_health_type: raw.customer_health_type ? String(raw.customer_health_type) : undefined,
    customer_health_type_cn: raw.customer_health_type_cn ? String(raw.customer_health_type_cn) : undefined,
    dimension_scores: readRecord(raw.dimension_scores) ?? {},
    risk_signals: Array.isArray(raw.risk_signals) ? raw.risk_signals.map(String) : [],
    missing_fields: Array.isArray(raw.missing_fields) ? raw.missing_fields.map(String) : [],
    conflict_fields: Array.isArray(raw.conflict_fields) ? raw.conflict_fields as Array<Record<string, unknown>> : [],
    warnings: [],
    confidence_level: raw.confidence_level ? String(raw.confidence_level) : undefined,
    raw_result: raw
  };
}

function readRecord(value: unknown): Record<string, unknown> | undefined {
  return value && typeof value === "object" && !Array.isArray(value) ? value as Record<string, unknown> : undefined;
}
