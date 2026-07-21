import assert from "node:assert/strict";
import { mkdir, rm, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { tmpdir } from "node:os";
import test from "node:test";
import {
  CsmOrchestratorError,
  runCsmHealthOrchestrator
} from "../src/agents/csm_health_orchestrator/index.ts";
import type { CustomerHealthContext, SkillAdapters } from "../src/agents/csm_health_orchestrator/types.ts";
import { buildAnnualReviewContext } from "../src/services/annual_review_context_builder.ts";
import { buildRenewalServiceActionPayload } from "../src/services/service_action_context_builder.ts";
import { generateAnnualReviewReport } from "../src/skills/adapters/annual_review_report_adapter.ts";
import { generateRenewalQuotation } from "../src/skills/adapters/renewal_quotation_adapter.ts";

test("health orchestrator can stop after health score when downstream stages are disabled", async () => {
  const dir = join(tmpdir(), `csm-health-orchestrator-${Date.now()}`);
  await mkdir(dir, { recursive: true });
  const htmlPath = join(dir, "report.html");
  const excelPath = join(dir, "report.xlsx");
  await writeFile(htmlPath, "<html></html>", "utf8");
  await writeFile(excelPath, "placeholder", "utf8");

  let healthContextSeen: CustomerHealthContext | undefined;
  const adapters: Partial<SkillAdapters> = {
    extractHtmlReport: async () => ({
      organization_uuid: "org-1",
      organization_name: "Example Customer",
      customer_short_name: "Example",
      total_advanced_accounts: 10,
      active_advanced_accounts: 8
    }),
    extractExcelReport: async () => ({
      organization_uuid: "org-1",
      organization_name: "Example Customer",
      customer_short_name: "Example",
      days_to_expire: 60,
      renewal_amount: 100000
    }),
    scoreQuestionnaire: async () => ({
      stage: "renewal",
      answers: { key_person_status: "stable" },
      questionnaire_score: {
        score: 8,
        max_score: 10,
        confidence: "high",
        summary: "Questionnaire complete."
      },
      warnings: [],
      missing_fields: [],
      is_valid: true
    }),
    scoreHealth: async (context) => {
      healthContextSeen = context;
      return {
        organization_uuid: context.identity.organization_uuid,
        organization_name: context.identity.organization_name,
        customer_short_name: context.identity.customer_short_name,
        health_score: 82.5,
        customer_health_type: "B_STABLE",
        customer_health_type_cn: "stable customer",
        dimension_scores: {
          account_saturation: {
            score: 80,
            weight: 0.2,
            evidence: ["active account coverage is healthy"]
          }
        },
        missing_fields: [],
        conflict_fields: []
      };
    }
  };

  try {
    const output = await runCsmHealthOrchestrator({
      html_report_file: htmlPath,
      excel_file: excelPath,
      customer_stage: "renewal",
      run_id: "test-run",
      questionnaire_answers: { key_person_status: "stable" }
    }, {
      adapters,
      config: {
        enableServiceActionRecommendation: false,
        serviceActionDryRun: true,
        enableAnnualReviewReport: false,
        enableRenewalQuotation: false
      }
    });

    assert.equal(output.service_action_recommendation.reserved, false);
    assert.equal(output.service_action_recommendation.enabled, false);
    assert.equal(output.service_action_recommendation.generated, false);
    assert.equal(output.material_recommendation.generated, false);
    assert.equal(output.material_recommendation.skipped, true);
    assert.equal(output.service_result_output.generated, false);
    assert.equal(output.service_result_output.skipped, true);
    assert.equal(output.annual_review_report.generated, false);
    assert.equal(output.renewal_quotation.skipped, true);
    assert.equal(output.health_score.total_score, 82.5);
    assert.equal(healthContextSeen?.identity.organization_uuid, "org-1");
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});

test("health orchestrator rejects incomplete questionnaire before extraction", async () => {
  const dir = join(tmpdir(), `csm-health-orchestrator-${Date.now()}-missing-questionnaire`);
  await mkdir(dir, { recursive: true });
  const htmlPath = join(dir, "report.html");
  const excelPath = join(dir, "report.xlsx");
  await writeFile(htmlPath, "<html></html>", "utf8");
  await writeFile(excelPath, "placeholder", "utf8");

  let htmlExtractCalled = false;
  let excelExtractCalled = false;

  try {
    await assert.rejects(
      () => runCsmHealthOrchestrator({
        html_report_file: htmlPath,
        excel_file: excelPath,
        customer_stage: "renewal",
        questionnaire_answers: {}
      }, {
        config: {
          enableServiceActionRecommendation: false,
          enableAnnualReviewReport: false,
          enableRenewalQuotation: false
        },
        adapters: {
          extractHtmlReport: async () => {
            htmlExtractCalled = true;
            return {};
          },
          extractExcelReport: async () => {
            excelExtractCalled = true;
            return {};
          },
          scoreQuestionnaire: async () => ({
            stage: "renewal",
            answers: {},
            questionnaire_score: {
              score: 0,
              max_score: 10,
              confidence: "low",
              summary: "missing"
            },
            warnings: ["missing answers"],
            missing_fields: ["answers"],
            is_valid: false
          }),
          scoreHealth: async () => {
            throw new Error("should not score");
          }
        }
      }),
      CsmOrchestratorError
    );
    assert.equal(htmlExtractCalled, false);
    assert.equal(excelExtractCalled, false);
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});

test("health orchestrator collects questionnaire answers before extraction through runner", async () => {
  const dir = join(tmpdir(), `csm-health-orchestrator-${Date.now()}-runner`);
  await mkdir(dir, { recursive: true });
  const htmlPath = join(dir, "report.html");
  const excelPath = join(dir, "report.xlsx");
  await writeFile(htmlPath, "<html></html>", "utf8");
  await writeFile(excelPath, "placeholder", "utf8");

  const callOrder: string[] = [];

  try {
    const output = await runCsmHealthOrchestrator({
      html_report_file: htmlPath,
      excel_file: excelPath,
      customer_stage: "renewal"
    }, {
      config: {
        enableServiceActionRecommendation: false,
        enableAnnualReviewReport: false,
        enableRenewalQuotation: false
      },
      questionnaireRunner: async ({ questions }) => {
        callOrder.push("questionnaire_runner");
        assert.ok(questions.length > 0);
        return { key_person_status: "stable" };
      },
      adapters: {
        scoreQuestionnaire: async ({ answers }) => {
          callOrder.push("score_questionnaire");
          assert.equal(answers.key_person_status, "stable");
          return {
            stage: "renewal",
            answers,
            questionnaire_score: {
              score: 9,
              max_score: 10,
              confidence: "high",
              summary: "collected"
            },
            warnings: [],
            missing_fields: [],
            is_valid: true
          };
        },
        extractHtmlReport: async () => {
          callOrder.push("extract_html");
          return {
            organization_uuid: "org-1",
            organization_name: "Example Customer"
          };
        },
        extractExcelReport: async () => {
          callOrder.push("extract_excel");
          return {
            organization_uuid: "org-1",
            organization_name: "Example Customer"
          };
        },
        scoreHealth: async (context) => {
          callOrder.push("score_health");
          return {
            organization_uuid: context.identity.organization_uuid,
            organization_name: context.identity.organization_name,
            customer_short_name: context.identity.customer_short_name,
            health_score: 75,
            dimension_scores: {},
            missing_fields: [],
            conflict_fields: []
          };
        }
      }
    });

    assert.deepEqual(callOrder, [
      "questionnaire_runner",
      "score_questionnaire",
      "extract_html",
      "extract_excel",
      "score_health"
    ]);
    assert.equal(output.questionnaire.score, 9);
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});

test("service action context maps health score and questionnaire into recommender input", () => {
  const payload = buildRenewalServiceActionPayload({
    stage: "renewal",
    healthScoreResult: {
      organization_uuid: "org-1",
      organization_name: "Example Customer",
      customer_short_name: "Example",
      health_score: 90,
      customer_health_type: "A_HEALTHY_HIGH_VALUE",
      dimension_scores: {
        account_saturation: {
          evidence: ["high usage"]
        }
      },
      missing_fields: [],
      conflict_fields: [],
      raw_result: {
        derived_metrics: {
          advanced_account_saturation: 0.95,
          monthly_formal_runtime_hours: 320,
          formal_runtime_ratio: 0.82
        }
      }
    },
    customerHealthContext: fakeCustomerHealthContext()
  });

  assert.equal(payload.customer_type, "增购客户");
  assert.equal((payload.metrics as Record<string, unknown>).advanced_account_saturation, 0.95);
  assert.equal((payload.csm_inputs as Record<string, unknown>).has_expansion_signal, true);
});

test("annual review context keeps suggestion observations aligned with suggestions", () => {
  const payload = buildAnnualReviewContext({
    runId: "test-run",
    stage: "renewal",
    healthScoreResult: {
      organization_uuid: "org-1",
      organization_name: "Example Customer",
      customer_short_name: "Example",
      health_score: 79,
      customer_health_type: "B_STABLE",
      customer_health_type_cn: "平续客户",
      dimension_scores: {},
      missing_fields: [],
      conflict_fields: [],
      raw_result: {
        derived_metrics: {
          advanced_account_saturation: 1.625
        }
      }
    },
    customerHealthContext: fakeCustomerHealthContext(),
    serviceActionResult: {
      enabled: true,
      generated: true,
      actions: [],
      warnings: [],
      raw_result: {
        display_customer_type: "增购客户",
        trigger_action_items: [
          {
            trigger_indicator: "机器人资源限度月度高频，调度账号数目达到或超过总高级账号数",
            recommended_action: "分析机器人资源限度和饱和度。"
          },
          {
            trigger_indicator: "现场 / IM 中出现新功能、新场景、新部门需求",
            recommended_action: "记录客户原话和具体需求。"
          }
        ],
        service_suggestions: [
          {
            action: "记录客户原话和具体需求。",
            source_trigger_indicators: ["现场 / IM 中出现新功能、新场景、新部门需求"],
            reason: "客户已经表达扩张意愿。",
            expected_output: "形成增购机会卡。"
          },
          {
            action: "分析机器人资源限度和饱和度。",
            source_trigger_indicators: ["机器人资源限度月度高频，调度账号数目达到或超过总高级账号数"],
            reason: "机器人资源被持续占用。",
            expected_output: "形成调度优化方案。"
          }
        ],
        materials_to_prepare: []
      }
    }
  });

  assert.deepEqual(payload.trigger_indicators, [
    "现场 / IM 中出现新功能、新场景、新部门需求",
    "机器人资源限度月度高频，调度账号数目达到或超过总高级账号数"
  ]);
  assert.equal((payload.recommended_actions as Record<string, unknown>[])[0].action, "记录客户原话和具体需求。");
});

test("automation value report adapter returns html text for direct display", async () => {
  const dir = join(tmpdir(), `automation-value-display-${Date.now()}`);
  await mkdir(dir, { recursive: true });

  try {
    const result = await generateAnnualReviewReport({
      runId: "annual-review-display-test",
      enabled: true,
      outputDir: dir,
      payload: {
        customer_name: "Example Customer",
        customer_short_name: "Example",
        health_score: 82,
        customer_category: "平续客户",
        total_runtime_hours: 120,
        formal_runtime_hours: 120,
        recommended_actions: ["组织年度复盘沟通，确认续费推进节奏。"],
        required_materials: ["年度复盘总结报告"],
        product_update_blocks: ["- 产品更新内容示例"]
      }
    });

    assert.equal(result.generated, true);
    assert.match(result.displayText ?? "", /<html lang="zh-CN">/);
    assert.match(result.displayText ?? "", /Customer Application Value Report/);
    assert.match(result.displayText ?? "", /Example Customer<br>自动化应用价值报告/);
    assert.match(result.displayText ?? "", /¥15,000/);
    assert.equal(result.displayText, result.raw_result?.display_text);
    assert.equal(result.displayText, result.raw_result?.html_text);
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});

test("quotation adapter skips generation without commercial input", async () => {
  const result = await generateRenewalQuotation({
    runId: "test-run",
    enabled: true
  });

  assert.equal(result.skipped, true);
  assert.equal(result.generated, false);
  assert.match(result.summary ?? "", /未提供|quotation_input/);
});

function fakeCustomerHealthContext(): CustomerHealthContext {
  return {
    identity: {
      organization_uuid: "org-1",
      organization_name: "Example Customer",
      customer_short_name: "Example"
    },
    contract: {
      days_to_expire: 60
    },
    usage: {
      total_advanced_accounts: 10,
      active_advanced_accounts: 9,
      total_run_count: 100,
      normal_run_count: 90
    },
    apps: {
      current_month_new_apps: 3,
      active_apps_current_period: 10
    },
    operations: {},
    journey_and_business: {
      questionnaire_score: {
        score: 10,
        max_score: 10,
        confidence: "high",
        summary: "complete"
      }
    },
    validation: {
      missing_fields: [],
      conflict_fields: [],
      warnings: []
    },
    source_payloads: {
      html_extracted: {},
      excel_extracted: {},
      questionnaire: {
        stage: "renewal",
        answers: {
          key_person_status: "stable",
          app_build_status: "continuous_building",
          business_demand_status: "continuous_demand",
          value_recognition_status: "clear_recognition",
          sales_relationship_status: "good",
          upsell_signals: ["account_expansion", "new_scenario"]
        },
        questionnaire_score: {
          score: 10,
          max_score: 10,
          confidence: "high",
          summary: "complete"
        },
        warnings: [],
        missing_fields: [],
        is_valid: true
      }
    }
  };
}
