import { randomUUID } from "node:crypto";
import { mkdir, readFile, rm } from "node:fs/promises";
import { join, resolve } from "node:path";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import type { ExcelExtractResult, ResolvedCustomerStage } from "../../agents/csm_health_orchestrator/types.ts";
import { resolvePythonExecutable } from "../../services/python_runtime.ts";

const execFileAsync = promisify(execFile);

export async function extractExcelReport(input: {
  filePath: string;
  stage?: ResolvedCustomerStage;
}): Promise<ExcelExtractResult> {
  if (input.filePath.toLowerCase().endsWith(".json")) {
    return normalizeExcelExtract(JSON.parse(await readFile(input.filePath, "utf8")));
  }

  const tempDir = resolve("src", "outputs", "csm-health-score", ".adapter-temp");
  await mkdir(tempDir, { recursive: true });
  const outputPath = join(tempDir, `${randomUUID()}-excel.json`);
  const scenario = input.stage === "startup" ? "onboarding" : "renewal";

  try {
    await execFileAsync(resolvePythonExecutable(), [
      "-m",
      "automation_excel_report_extractor.extractor",
      "--input",
      input.filePath,
      "--scenario",
      scenario,
      "--output",
      outputPath
    ], {
      cwd: resolve("skills", "automation-excel-report-extractor"),
      windowsHide: true
    });
    return normalizeExcelExtract(JSON.parse(await readFile(outputPath, "utf8")));
  } finally {
    await rm(outputPath, { force: true });
  }
}

function normalizeExcelExtract(raw: Record<string, unknown>): ExcelExtractResult {
  const phase = readRecord(raw.renewal_phase) ?? readRecord(raw.startup_phase) ?? raw;
  return {
    organization_uuid: text(phase.organization_uuid ?? raw.organization_uuid),
    organization_name: text(phase.organization_name ?? raw.organization_name),
    customer_short_name: text(phase.customer_short_name ?? raw.customer_short_name),
    customer_star_level: text(phase.customer_level ?? raw.customer_level),
    customer_success: text(phase.owner_csm ?? raw.owner_csm),
    technical_support: text(phase.technical_support ?? raw.technical_support),
    rpa_renewal_stage: text(phase.rpa_renewal_stage ?? raw.rpa_renewal_stage),
    contract_start_date: text(phase.contract_start_date ?? raw.contract_start_date),
    days_to_expire: numberValue(phase.days_to_expire ?? raw.days_to_expire),
    renewal_amount: numberValue(phase.renewal_amount ?? raw.renewal_amount),
    customer_journey_count: numberValue(phase.period_customer_journey_count ?? raw.period_customer_journey_count),
    customer_journey_content: text(phase.period_customer_journey_content ?? raw.period_customer_journey_content),
    csm_subjective_risk: phase.csm_subjective_risk as string | boolean | undefined,
    csm_notes: text(phase.csm_remark ?? raw.csm_remark),
    ticket_summary: readRecord(raw.ticket_summary),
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
