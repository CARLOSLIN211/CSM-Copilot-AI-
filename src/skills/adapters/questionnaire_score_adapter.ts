import { randomUUID } from "node:crypto";
import { mkdir, readFile, rm, writeFile } from "node:fs/promises";
import { join, resolve } from "node:path";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import type { QuestionnaireScoreResult, ResolvedCustomerStage } from "../../agents/csm_health_orchestrator/types.ts";
import { resolvePythonExecutable } from "../../services/python_runtime.ts";

const execFileAsync = promisify(execFile);

export async function scoreQuestionnaire(input: {
  stage: ResolvedCustomerStage;
  answers: Record<string, unknown>;
  organization_uuid?: string;
  organization_name?: string;
}): Promise<QuestionnaireScoreResult> {
  if (!input.answers || Object.keys(input.answers).length === 0) {
    return {
      stage: input.stage,
      answers: input.answers ?? {},
      questionnaire_score: {
        score: 0,
        max_score: 10,
        confidence: "low",
        summary: "CSM questionnaire has not been completed."
      },
      warnings: ["CSM questionnaire answers are required before health scoring."],
      missing_fields: ["answers"],
      is_valid: false
    };
  }

  if (input.stage !== "renewal") {
    return {
      stage: input.stage,
      answers: input.answers,
      questionnaire_score: {
        score: 0,
        max_score: 10,
        confidence: "medium",
        summary: "Startup questionnaire scoring skill is reserved; answers were accepted but not scored."
      },
      warnings: ["Startup questionnaire scoring adapter is reserved for a future skill."],
      missing_fields: [],
      is_valid: true
    };
  }

  const tempDir = resolve("src", "outputs", "csm-health-score", ".adapter-temp");
  await mkdir(tempDir, { recursive: true });
  const inputPath = join(tempDir, `${randomUUID()}-questionnaire-input.json`);
  const outputPath = join(tempDir, `${randomUUID()}-questionnaire-output.json`);

  try {
    await writeFile(inputPath, JSON.stringify({
      organization_uuid: input.organization_uuid ?? "pending_extract",
      organization_name: input.organization_name ?? "pending_extract",
      stage: input.stage,
      answers: input.answers
    }, null, 2), "utf8");

    await execFileAsync(resolvePythonExecutable(), [
      "-m",
      "src.main",
      "--input",
      inputPath,
      "--output",
      outputPath
    ], {
      cwd: resolve("skills", "renewal-csm-choice-scoring-skill"),
      windowsHide: true
    });

    const raw = JSON.parse(await readFile(outputPath, "utf8"));
    return {
      stage: input.stage,
      answers: input.answers,
      questionnaire_score: {
        score: Number(raw.weighted_score_10 ?? 0),
        max_score: 10,
        confidence: confidenceFromScore(raw.weighted_score_10),
        summary: `Questionnaire weighted score: ${raw.weighted_score_10 ?? 0}/10.`
      },
      warnings: Array.isArray(raw.warnings) ? raw.warnings.map(String) : [],
      missing_fields: Array.isArray(raw.missing_fields) ? raw.missing_fields.map(String) : [],
      is_valid: Boolean(raw.is_valid),
      raw_result: raw
    };
  } finally {
    await rm(inputPath, { force: true });
    await rm(outputPath, { force: true });
  }
}

function confidenceFromScore(value: unknown): "low" | "medium" | "high" {
  const score = Number(value ?? 0);
  if (score >= 8) return "high";
  if (score >= 5) return "medium";
  return "low";
}
