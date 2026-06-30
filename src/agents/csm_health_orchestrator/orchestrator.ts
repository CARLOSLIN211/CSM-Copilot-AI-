import { access, mkdir, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { CSM_HEALTH_ORCHESTRATOR_CONFIG } from "./config.ts";
import type { CsmHealthOrchestratorConfig } from "./config.ts";
import type {
  CsmHealthOrchestratorInput,
  CsmHealthScoreOutput,
  CustomerHealthContext,
  HealthScoreResult,
  HtmlExtractResult,
  ExcelExtractResult,
  QuestionnaireRunner,
  ResolvedCustomerStage,
  SkillAdapters
} from "./types.ts";
import { extractHtmlReport } from "../../skills/adapters/html_extract_adapter.ts";
import { extractExcelReport } from "../../skills/adapters/excel_extract_adapter.ts";
import { scoreQuestionnaire } from "../../skills/adapters/questionnaire_score_adapter.ts";
import { scoreRenewalHealth } from "../../skills/adapters/health_score_adapter.ts";
import { recommendServiceActions } from "../../skills/adapters/service_action_adapter.ts";
import type { ServiceActionResult } from "../../skills/adapters/service_action_adapter.ts";
import { generateAnnualReviewReport } from "../../skills/adapters/annual_review_report_adapter.ts";
import { generateRenewalQuotation } from "../../skills/adapters/renewal_quotation_adapter.ts";
import { buildCustomerHealthContext } from "../../services/customer_health_context_builder.ts";
import { buildServiceActionContext } from "../../services/service_action_context_builder.ts";
import { serviceActionRecommendationReservation } from "../../services/service_action_policy.ts";
import { getQuestionnaireQuestions } from "../../services/questionnaire_provider.ts";
import { buildAnnualReviewContext } from "../../services/annual_review_context_builder.ts";

const defaultAdapters: SkillAdapters = {
  extractHtmlReport,
  extractExcelReport,
  scoreQuestionnaire,
  scoreHealth: scoreRenewalHealth
};

export interface CsmHealthOrchestratorOptions {
  adapters?: Partial<SkillAdapters>;
  config?: Partial<CsmHealthOrchestratorConfig>;
  questionnaireRunner?: QuestionnaireRunner;
  writeArtifacts?: boolean;
}

export class CsmOrchestratorError extends Error {
  readonly details?: Record<string, unknown>;

  constructor(message: string, details?: Record<string, unknown>) {
    super(message);
    this.name = "CsmOrchestratorError";
    this.details = details;
  }
}

export async function runCsmHealthOrchestrator(
  input: CsmHealthOrchestratorInput,
  options: CsmHealthOrchestratorOptions = {}
): Promise<CsmHealthScoreOutput> {
  const config = { ...CSM_HEALTH_ORCHESTRATOR_CONFIG, ...options.config };
  const adapters = { ...defaultAdapters, ...options.adapters };
  const runId = input.run_id || `csm-health-${new Date().toISOString().replace(/[:.]/g, "-")}`;
  const stage = resolveStage(input.customer_stage);

  await validateInputFiles(input);

  const questionnaireAnswers = await resolveQuestionnaireAnswers(input, stage, options.questionnaireRunner);
  const questionnaire = await adapters.scoreQuestionnaire({
    stage,
    answers: questionnaireAnswers
  });

  if (!questionnaire.is_valid) {
    throw new CsmOrchestratorError("CSM questionnaire is required before extraction and final health scoring.", {
      warnings: questionnaire.warnings,
      missing_fields: questionnaire.missing_fields
    });
  }

  const htmlStep = await runExtractStep<HtmlExtractResult>(() => adapters.extractHtmlReport({
    filePath: input.html_report_file,
    stage
  }));
  const excelStep = await runExtractStep<ExcelExtractResult>(() => adapters.extractExcelReport({
    filePath: input.excel_file,
    stage
  }));

  const customerHealthContext = buildCustomerHealthContext({
    html: htmlStep.result,
    excel: excelStep.result,
    questionnaire
  });

  const healthScoreResult = await scoreHealthOrThrow(adapters, customerHealthContext);
  const serviceActionResult = await resolveServiceActionRecommendation({
    runId,
    stage,
    healthScoreResult,
    customerHealthContext,
    materialTemplateConfig: input.material_template_config,
    enableServiceActionRecommendation: config.enableServiceActionRecommendation,
    serviceActionDryRun: config.serviceActionDryRun
  });
  const annualReviewResult = await resolveAnnualReviewReport({
    runId,
    stage,
    healthScoreResult,
    customerHealthContext,
    serviceActionResult,
    materialTemplateConfig: input.material_template_config,
    enabled: config.enableAnnualReviewReport,
    options: input.annual_review_options
  });
  const quotationResult = await resolveRenewalQuotation({
    runId,
    enabled: config.enableRenewalQuotation || Boolean(input.quotation_input),
    quotationInput: input.quotation_input
  });

  const output: CsmHealthScoreOutput = {
    run_id: runId,
    organization_uuid: healthScoreResult.organization_uuid || customerHealthContext.identity.organization_uuid,
    organization_name: healthScoreResult.organization_name || customerHealthContext.identity.organization_name,
    customer_short_name: healthScoreResult.customer_short_name || customerHealthContext.identity.customer_short_name,
    stage,
    health_score: {
      total_score: healthScoreResult.health_score,
      level: healthScoreResult.customer_health_type_cn ?? healthScoreResult.customer_health_type,
      dimension_scores: healthScoreResult.dimension_scores
    },
    questionnaire: {
      score: questionnaire.questionnaire_score.score,
      summary: questionnaire.questionnaire_score.summary
    },
    validation: {
      missing_fields: dedupe([
        ...customerHealthContext.validation.missing_fields,
        ...healthScoreResult.missing_fields
      ]),
      conflict_fields: [
        ...customerHealthContext.validation.conflict_fields,
        ...healthScoreResult.conflict_fields
      ],
      warnings: dedupe([
        ...customerHealthContext.validation.warnings,
        ...(questionnaire.warnings ?? []),
        ...(healthScoreResult.warnings ?? [])
      ])
    },
    raw_extract_summary: {
      html_extract_success: htmlStep.success,
      excel_extract_success: excelStep.success,
      questionnaire_success: questionnaire.is_valid,
      score_success: true,
      service_action_success: serviceActionResult.generated,
      annual_review_success: annualReviewResult.generated,
      quotation_success: quotationResult.generated
    },
    service_action_recommendation: {
      reserved: false,
      enabled: serviceActionResult.enabled,
      generated: serviceActionResult.generated,
      message: serviceActionResult.summary ?? "",
      result: serviceActionResult.raw_result,
      warnings: serviceActionResult.warnings
    },
    annual_review_report: annualReviewResult,
    renewal_quotation: quotationResult,
    intermediate_results: {
      customer_health_context: customerHealthContext,
      health_score_result: healthScoreResult
    }
  };

  if (options.writeArtifacts) {
    await writeHealthScoreArtifacts(config.outputDir, output);
  }

  return output;
}

async function validateInputFiles(input: CsmHealthOrchestratorInput): Promise<void> {
  await assertReadableFile(input.html_report_file, "HTML report file does not exist.");
  await assertReadableFile(input.excel_file, "Excel file does not exist.");

  if (!/\.(html?|json)$/i.test(input.html_report_file)) {
    throw new CsmOrchestratorError("HTML report file must be .html, .htm, or .json.");
  }
  if (!/\.(xlsx?|json)$/i.test(input.excel_file)) {
    throw new CsmOrchestratorError("Excel file must be .xlsx, .xls, or .json.");
  }
}

async function assertReadableFile(filePath: string, message: string): Promise<void> {
  try {
    await access(filePath);
  } catch {
    throw new CsmOrchestratorError(message, { filePath });
  }
}

function resolveStage(stage: CsmHealthOrchestratorInput["customer_stage"]): ResolvedCustomerStage {
  if (stage === "startup" || stage === "renewal") return stage;
  return "renewal";
}

async function resolveQuestionnaireAnswers(
  input: CsmHealthOrchestratorInput,
  stage: ResolvedCustomerStage,
  questionnaireRunner?: QuestionnaireRunner
): Promise<Record<string, unknown>> {
  if (input.questionnaire_answers && Object.keys(input.questionnaire_answers).length > 0) {
    return input.questionnaire_answers;
  }

  if (questionnaireRunner) {
    const answers = await questionnaireRunner({
      stage,
      questions: getQuestionnaireQuestions(stage)
    });
    if (answers && Object.keys(answers).length > 0) {
      return answers;
    }
  }

  throw new CsmOrchestratorError("CSM questionnaire must be completed before extraction and scoring.", {
    stage,
    required_questions: getQuestionnaireQuestions(stage).map((question) => question.id)
  });
}

async function runExtractStep<T extends { warnings?: string[] }>(
  step: () => Promise<T>
): Promise<{ success: boolean; result: T }> {
  try {
    return { success: true, result: await step() };
  } catch (error) {
    return {
      success: false,
      result: {
        warnings: [error instanceof Error ? error.message : String(error)]
      } as T
    };
  }
}

async function scoreHealthOrThrow(
  adapters: SkillAdapters,
  customerHealthContext: CustomerHealthContext
): Promise<HealthScoreResult> {
  try {
    return await adapters.scoreHealth(customerHealthContext);
  } catch (error) {
    throw new CsmOrchestratorError("Health scoring skill failed; no synthetic score was generated.", {
      cause: error instanceof Error ? error.message : String(error)
    });
  }
}

async function resolveServiceActionRecommendation(input: {
  runId: string;
  stage: ResolvedCustomerStage;
  healthScoreResult: HealthScoreResult;
  customerHealthContext: CustomerHealthContext;
  materialTemplateConfig?: Record<string, string>;
  enableServiceActionRecommendation: boolean;
  serviceActionDryRun: boolean;
}): Promise<ServiceActionResult & { raw_result?: Record<string, unknown> }> {
  if (!input.enableServiceActionRecommendation) {
    const reservation = serviceActionRecommendationReservation({
      enabled: false,
      generated: false
    });
    return {
      enabled: reservation.enabled,
      generated: reservation.generated,
      actions: [],
      warnings: [],
      summary: reservation.message
    };
  }

  return recommendServiceActions(buildServiceActionContext({
    runId: input.runId,
    stage: input.stage,
    healthScoreResult: input.healthScoreResult,
    customerHealthContext: input.customerHealthContext,
    materialTemplateConfig: input.materialTemplateConfig,
    enabled: input.enableServiceActionRecommendation,
    dryRun: input.serviceActionDryRun
  }));
}

async function resolveAnnualReviewReport(input: {
  runId: string;
  stage: ResolvedCustomerStage;
  healthScoreResult: HealthScoreResult;
  customerHealthContext: CustomerHealthContext;
  serviceActionResult?: ServiceActionResult;
  materialTemplateConfig?: Record<string, string>;
  enabled: boolean;
  options?: {
    output_dir?: string;
    product_update_blocks?: unknown[];
    case_reference_links?: string[];
  };
}) {
  if (!input.enabled) {
    return {
      enabled: false,
      generated: false,
      message: "年度复盘报告生成已禁用。",
      warnings: ["Annual review report generation is disabled by orchestrator config."]
    };
  }

  const result = await generateAnnualReviewReport({
    runId: input.runId,
    enabled: input.enabled,
    outputDir: input.options?.output_dir,
    payload: buildAnnualReviewContext({
      runId: input.runId,
      stage: input.stage,
      healthScoreResult: input.healthScoreResult,
      customerHealthContext: input.customerHealthContext,
      serviceActionResult: input.serviceActionResult,
      materialTemplateConfig: input.materialTemplateConfig,
      options: input.options
    })
  });

  return {
    enabled: result.enabled,
    generated: result.generated,
    message: result.summary ?? "",
    result: result.raw_result,
    warnings: result.warnings
  };
}

async function resolveRenewalQuotation(input: {
  runId: string;
  enabled: boolean;
  quotationInput?: Record<string, unknown>;
}) {
  const result = await generateRenewalQuotation({
    runId: input.runId,
    enabled: input.enabled,
    payload: input.quotationInput
  });

  return {
    enabled: result.enabled,
    generated: result.generated,
    skipped: result.skipped,
    message: result.summary ?? "",
    result: result.raw_result,
    warnings: result.warnings
  };
}

async function writeHealthScoreArtifacts(outputDir: string, output: CsmHealthScoreOutput): Promise<void> {
  await mkdir(outputDir, { recursive: true });
  await writeFile(join(outputDir, `${output.run_id}.json`), `${JSON.stringify(output, null, 2)}\n`, "utf8");
  await writeFile(join(outputDir, `${output.run_id}.summary.md`), renderSummary(output), "utf8");
}

function renderSummary(output: CsmHealthScoreOutput): string {
  const dimensions = Object.entries(output.health_score.dimension_scores)
    .map(([name, value]) => `- ${name}: ${JSON.stringify(value)}`)
    .join("\n");

  return [
    `# CSM Health Score - ${output.run_id}`,
    "",
    `Customer: ${output.customer_short_name || output.organization_name}`,
    `Stage: ${output.stage}`,
    `Health score: ${output.health_score.total_score}`,
    `Health level: ${output.health_score.level ?? ""}`,
    "",
    "## Dimension Scores",
    dimensions,
    "",
    "## Validation",
    `Missing fields: ${output.validation.missing_fields.join(", ") || "none"}`,
    `Conflict fields: ${output.validation.conflict_fields.map((item) => item.field).join(", ") || "none"}`,
    `Warnings: ${output.validation.warnings.join("; ") || "none"}`,
    "",
    "Service action recommendation is reserved but disabled in the current MVP.",
    ""
  ].join("\n");
}

function dedupe(values: string[]): string[] {
  return [...new Set(values)];
}
