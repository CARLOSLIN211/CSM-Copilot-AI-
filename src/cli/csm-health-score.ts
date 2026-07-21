import { readFile } from "node:fs/promises";
import { runCsmHealthOrchestrator } from "../agents/csm_health_orchestrator/index.ts";
import type { CustomerStage } from "../agents/csm_health_orchestrator/types.ts";
import { runCliQuestionnaire } from "../services/questionnaire_runner.ts";

async function main(): Promise<void> {
  const args = parseArgs(process.argv.slice(2));
  if (!args.html || !args.excel) {
    throw new Error("Usage: node src/cli/csm-health-score.ts --html <file> --excel <file> --stage renewal --answers <answers.json> --material-knowledge-base <kb.md>");
  }

  const questionnaireAnswers = args.answers
    ? JSON.parse(await readFile(args.answers, "utf8"))
    : args.answersJson
      ? JSON.parse(args.answersJson)
      : undefined;
  const materialTemplateConfig = args.materialTemplateConfig
    ? JSON.parse(await readFile(args.materialTemplateConfig, "utf8"))
    : undefined;
  const quotationInput = args.quotationInput
    ? JSON.parse(await readFile(args.quotationInput, "utf8"))
    : undefined;

  const result = await runCsmHealthOrchestrator({
    html_report_file: args.html,
    excel_file: args.excel,
    customer_stage: (args.stage ?? "renewal") as CustomerStage,
    csm_user: args.csmUser,
    run_id: args.runId,
    questionnaire_answers: questionnaireAnswers,
    material_template_config: materialTemplateConfig,
    material_knowledge_base_file: args.materialKnowledgeBase,
    annual_review_options: {
      output_dir: args.annualReviewOutputDir
    },
    quotation_input: quotationInput
  }, {
    questionnaireRunner: runCliQuestionnaire,
    config: {
      enableServiceActionRecommendation: args.disableActions !== "true",
      enableMaterialRetrieval: args.disableMaterialRetrieval !== "true",
      enableServiceResultOutput: args.disableServiceResultOutput !== "true",
      enableAnnualReviewReport: args.disableAnnualReview !== "true",
      enableRenewalQuotation: args.enableQuotation === "true" || Boolean(quotationInput)
    },
    writeArtifacts: true
  });

  console.log(JSON.stringify({
    run_id: result.run_id,
    organization_name: result.organization_name,
    customer_short_name: result.customer_short_name,
    stage: result.stage,
    health_score: result.health_score,
    validation: result.validation,
    service_action_recommendation: result.service_action_recommendation,
    material_recommendation: result.material_recommendation,
    service_result_output: result.service_result_output,
    annual_review_report: result.annual_review_report,
    renewal_quotation: result.renewal_quotation
  }, null, 2));
}

function parseArgs(argv: string[]): Record<string, string | undefined> {
  const result: Record<string, string | undefined> = {};
  for (let index = 0; index < argv.length; index += 1) {
    const arg = argv[index];
    if (!arg.startsWith("--")) continue;
    const key = toCamelCase(arg.slice(2));
    const next = argv[index + 1];
    if (!next || next.startsWith("--")) {
      result[key] = "true";
    } else {
      result[key] = next;
      index += 1;
    }
  }
  return result;
}

function toCamelCase(value: string): string {
  return value.replace(/-([a-z])/g, (_, letter: string) => letter.toUpperCase());
}

main().catch((error) => {
  console.error(error instanceof Error ? error.message : String(error));
  process.exitCode = 1;
});
