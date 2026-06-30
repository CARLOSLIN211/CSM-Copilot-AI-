import { randomUUID } from "node:crypto";
import { mkdir, readFile, rm, writeFile } from "node:fs/promises";
import { join, resolve } from "node:path";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { resolvePythonExecutable } from "../../services/python_runtime.ts";

const execFileAsync = promisify(execFile);

export interface AnnualReviewReportInput {
  runId: string;
  payload: Record<string, unknown>;
  outputDir?: string;
  enabled?: boolean;
}

export interface AnnualReviewReportResult {
  enabled: boolean;
  generated: boolean;
  warnings: string[];
  summary?: string;
  raw_result?: Record<string, unknown>;
}

export async function generateAnnualReviewReport(
  input: AnnualReviewReportInput
): Promise<AnnualReviewReportResult> {
  if (!input.enabled) {
    return {
      enabled: false,
      generated: false,
      warnings: ["Annual review report generation is disabled by orchestrator config."],
      summary: "年度复盘报告生成已禁用。"
    };
  }

  const tempDir = resolve("src", "outputs", "csm-health-score", ".adapter-temp");
  await mkdir(tempDir, { recursive: true });
  const inputPath = join(tempDir, `${input.runId || randomUUID()}-annual-review-input.json`);
  const outputPath = join(tempDir, `${input.runId || randomUUID()}-annual-review-output.json`);

  try {
    await writeFile(inputPath, `${JSON.stringify(input.payload, null, 2)}\n`, "utf8");
    const args = ["main.py", "--input", inputPath, "--output", outputPath];
    if (input.outputDir) {
      args.push("--report-output-dir", resolve(input.outputDir));
    }
    await execFileAsync(resolvePythonExecutable(), args, {
      cwd: resolve("renewal-annual-review-report-generator"),
      windowsHide: true
    });
    const raw = JSON.parse(await readFile(outputPath, "utf8")) as Record<string, unknown>;
    return {
      enabled: true,
      generated: Boolean(raw.success),
      warnings: Array.isArray(raw.warnings) ? raw.warnings.map(String) : [],
      summary: "年度复盘报告已生成。",
      raw_result: raw
    };
  } finally {
    await rm(inputPath, { force: true });
    await rm(outputPath, { force: true });
  }
}
