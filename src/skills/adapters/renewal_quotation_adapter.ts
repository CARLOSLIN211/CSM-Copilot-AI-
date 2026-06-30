import { randomUUID } from "node:crypto";
import { mkdir, readFile, rm, writeFile } from "node:fs/promises";
import { join, resolve } from "node:path";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { resolvePythonExecutable } from "../../services/python_runtime.ts";

const execFileAsync = promisify(execFile);

export interface RenewalQuotationInput {
  runId: string;
  payload?: Record<string, unknown>;
  enabled?: boolean;
}

export interface RenewalQuotationResult {
  enabled: boolean;
  generated: boolean;
  skipped: boolean;
  warnings: string[];
  summary?: string;
  raw_result?: Record<string, unknown>;
}

export async function generateRenewalQuotation(
  input: RenewalQuotationInput
): Promise<RenewalQuotationResult> {
  if (!input.enabled) {
    return {
      enabled: false,
      generated: false,
      skipped: true,
      warnings: ["Renewal quotation generation is disabled by orchestrator config."],
      summary: "报价单生成已禁用。"
    };
  }

  if (!input.payload) {
    return {
      enabled: true,
      generated: false,
      skipped: true,
      warnings: ["quotation_input is required to generate renewal quotation."],
      summary: "未提供商业报价输入，报价单未生成。"
    };
  }

  const tempDir = resolve("src", "outputs", "csm-health-score", ".adapter-temp");
  await mkdir(tempDir, { recursive: true });
  const inputPath = join(tempDir, `${input.runId || randomUUID()}-quotation-input.json`);
  const outputPath = join(tempDir, `${input.runId || randomUUID()}-quotation-output.json`);

  try {
    await writeFile(inputPath, `${JSON.stringify(input.payload, null, 2)}\n`, "utf8");
    await execFileAsync(resolvePythonExecutable(), [
      "main.py",
      "--input",
      inputPath,
      "--output-json",
      outputPath
    ], {
      cwd: resolve("skills", "renewal-quotation-generator"),
      windowsHide: true
    });
    const raw = JSON.parse(await readFile(outputPath, "utf8")) as Record<string, unknown>;
    return {
      enabled: true,
      generated: Boolean(raw.success),
      skipped: false,
      warnings: Array.isArray(raw.warnings) ? raw.warnings.map(String) : [],
      summary: Boolean(raw.success) ? "报价单已生成。" : "报价单生成失败，请检查缺失字段。",
      raw_result: raw
    };
  } finally {
    await rm(inputPath, { force: true });
    await rm(outputPath, { force: true });
  }
}
