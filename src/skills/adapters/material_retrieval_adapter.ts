import { randomUUID } from "node:crypto";
import { access, mkdir, readFile, rm, writeFile } from "node:fs/promises";
import { join, resolve } from "node:path";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { resolvePythonExecutable } from "../../services/python_runtime.ts";

const execFileAsync = promisify(execFile);

export interface MaterialRetrievalInput {
  runId: string;
  retrieverInput?: Record<string, unknown>;
  knowledgeBasePath?: string;
  options?: {
    enabled?: boolean;
  };
}

export interface MaterialRetrievalResult {
  enabled: boolean;
  generated: boolean;
  skipped: boolean;
  warnings: string[];
  summary?: string;
  raw_result?: Record<string, unknown>;
  retriever_input?: Record<string, unknown>;
}

export async function retrieveServiceMaterials(input: MaterialRetrievalInput): Promise<MaterialRetrievalResult> {
  if (!input.options?.enabled) {
    return {
      enabled: false,
      generated: false,
      skipped: true,
      warnings: ["Material retrieval is disabled by orchestrator config."],
      summary: "服务资料检索已禁用。",
      retriever_input: input.retrieverInput
    };
  }

  if (!input.knowledgeBasePath) {
    return {
      enabled: true,
      generated: false,
      skipped: true,
      warnings: ["Missing material knowledge base path; material retrieval skipped."],
      summary: "未提供知识库文件，服务资料检索已跳过。",
      retriever_input: input.retrieverInput
    };
  }

  await assertReadableFile(input.knowledgeBasePath);

  if (!input.retrieverInput) {
    return {
      enabled: true,
      generated: false,
      skipped: true,
      warnings: ["Missing retrieverInput for material-retrieval-skill."],
      summary: "服务资料检索输入缺失，未生成资料推荐。"
    };
  }

  const tempDir = resolve("src", "outputs", "csm-service-actions", ".adapter-temp");
  await mkdir(tempDir, { recursive: true });
  const id = input.runId || randomUUID();
  const inputPath = join(tempDir, `${id}-material-retrieval-input.json`);
  const outputPath = join(tempDir, `${id}-material-retrieval-output.json`);

  try {
    await writeFile(inputPath, `${JSON.stringify(input.retrieverInput, null, 2)}\n`, "utf8");
    await execFileAsync(resolvePythonExecutable(), [
      "scripts/material_retriever.py",
      "--input",
      inputPath,
      "--knowledge-base",
      resolve(input.knowledgeBasePath),
      "--output",
      outputPath
    ], {
      cwd: resolve("skills", "material-retrieval-skill"),
      windowsHide: true
    });

    const raw = JSON.parse(await readFile(outputPath, "utf8")) as Record<string, unknown>;
    const summary = readSummary(raw);
    return {
      enabled: true,
      generated: true,
      skipped: false,
      warnings: [],
      summary,
      raw_result: raw,
      retriever_input: input.retrieverInput
    };
  } finally {
    await rm(inputPath, { force: true });
    await rm(outputPath, { force: true });
  }
}

async function assertReadableFile(filePath: string): Promise<void> {
  await access(filePath);
}

function readSummary(raw: Record<string, unknown>): string {
  const summary = raw.material_recommendation_summary;
  if (!summary || typeof summary !== "object" || Array.isArray(summary)) {
    return "服务资料检索已生成。";
  }
  const record = summary as Record<string, unknown>;
  return `服务资料检索已生成：${record.total_actions ?? 0} 个动作，${record.total_materials ?? 0} 个材料。`;
}
