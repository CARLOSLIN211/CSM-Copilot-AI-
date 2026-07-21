import assert from "node:assert/strict";
import test from "node:test";
import { runCsmServiceActionOrchestrator } from "../src/agents/csm_service_action_orchestrator/index.ts";
import { recommendServiceActions } from "../src/skills/adapters/service_action_adapter.ts";
import { retrieveServiceMaterials } from "../src/skills/adapters/material_retrieval_adapter.ts";
import type { CustomerHealthContext, HealthScoreResult } from "../src/agents/csm_health_orchestrator/types.ts";
import { buildServiceResultOutput } from "../src/services/service_result_output_builder.ts";
import { mkdir, rm, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { tmpdir } from "node:os";

test("service action adapter returns disabled result when config disables it", async () => {
  const result = await recommendServiceActions({
    runId: "test-run",
    stage: "renewal",
    healthScoreResult: fakeHealthScoreResult(),
    customerHealthContext: fakeCustomerHealthContext(),
    options: {
      enabled: false,
      dryRun: true
    }
  });

  assert.equal(result.enabled, false);
  assert.equal(result.generated, false);
  assert.deepEqual(result.actions, []);
  assert.match(result.summary ?? "", /禁用|disabled|未生成/);
});

test("service action adapter reports missing recommender input when enabled directly", async () => {
  const result = await recommendServiceActions({
    runId: "test-run",
    stage: "renewal",
    healthScoreResult: fakeHealthScoreResult(),
    customerHealthContext: fakeCustomerHealthContext(),
    options: {
      enabled: true,
      dryRun: true
    }
  });

  assert.equal(result.enabled, true);
  assert.equal(result.generated, false);
  assert.deepEqual(result.actions, []);
  assert.match(result.warnings.join(" "), /recommenderInput/);
});

test("service action orchestrator remains disabled with default config", async () => {
  const result = await runCsmServiceActionOrchestrator({
    runId: "test-run",
    stage: "renewal",
    healthScoreResult: fakeHealthScoreResult(),
    customerHealthContext: fakeCustomerHealthContext()
  });

  assert.equal(result.enabled, false);
  assert.equal(result.generated, false);
  assert.deepEqual(result.actions, []);
});

test("material retrieval adapter skips when knowledge base is missing", async () => {
  const result = await retrieveServiceMaterials({
    runId: "test-run",
    retrieverInput: {
      customer_name: "Example Customer",
      customer_stage: "续费期",
      service_recommendations: [
        {
          action_name: "年度复盘/QBR",
          material_needs: ["PPT"]
        }
      ]
    },
    options: {
      enabled: true
    }
  });

  assert.equal(result.enabled, true);
  assert.equal(result.generated, false);
  assert.equal(result.skipped, true);
  assert.match(result.summary ?? "", /知识库|skipped|跳过/);
});

test("material retrieval adapter generates recommendations from knowledge base", async () => {
  const dir = join(tmpdir(), `material-retrieval-${Date.now()}`);
  await mkdir(dir, { recursive: true });
  const kbPath = join(dir, "kb.md");
  await writeFile(kbPath, [
    "# CSM Agent 资料推送索引库",
    "",
    "## 续费期_年度复盘总结模板_陶陶居｜影刀项目QBR",
    "- ID：csm_material_026",
    "- 适用周期：续费期",
    "- 资料组：年度复盘总结模板",
    "- 资料名称：陶陶居｜影刀项目QBR",
    "- 资料类型：复盘/报告材料",
    "- 服务场景：年度复盘/QBR/高层汇报/续费价值证明",
    "- 推荐触发条件：需要做阶段性复盘；需要向客户展示成果；续费前需要强化价值认知",
    "- 关键词：QBR、年度复盘、年度复盘总结模板、陶陶居、影刀项目QBR",
    "- 资料链接：https://example.com/qbr",
    "- 链接状态：可用",
    "- 优先级：高",
    ""
  ].join("\n"), "utf8");

  try {
    const result = await retrieveServiceMaterials({
      runId: "test-run",
      knowledgeBasePath: kbPath,
      retrieverInput: {
        customer_name: "Example Customer",
        customer_stage: "续费期",
        service_recommendations: [
          {
            action_name: "年度复盘/QBR",
            priority: "高",
            reason: "需要续费价值证明",
            trigger_indicators: ["需要高层汇报"],
            material_needs: ["PPT", "复盘模板"]
          }
        ]
      },
      options: {
        enabled: true
      }
    });

    assert.equal(result.generated, true);
    const actionMaterials = result.raw_result?.action_materials as Array<Record<string, unknown>>;
    assert.equal(actionMaterials.length, 1);
    const matched = actionMaterials[0].matched_materials as Array<Record<string, unknown>>;
    assert.equal(matched[0].material_name, "陶陶居｜影刀项目QBR");
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});

test("service result output combines actions with matched materials", () => {
  const result = buildServiceResultOutput({
    stage: "renewal",
    healthScoreResult: fakeHealthScoreResult(),
    customerHealthContext: fakeCustomerHealthContext(),
    serviceActionResult: {
      enabled: true,
      generated: true,
      actions: [],
      warnings: [],
      raw_result: {
        display_customer_type: "平续客户",
        service_suggestions: [
          {
            action: "年度复盘/QBR",
            priority: "高",
            owner: "CSM",
            reason: "续费前需要强化价值认知。",
            expected_output: "形成QBR材料。",
            source_trigger_indicators: ["需要续费价值证明"]
          }
        ]
      }
    },
    materialRetrievalResult: {
      enabled: true,
      generated: true,
      skipped: false,
      warnings: [],
      raw_result: {
        action_materials: [
          {
            action_name: "年度复盘/QBR",
            matched_materials: [
              {
                material_name: "陶陶居｜影刀项目QBR",
                material_url: "https://example.com/qbr",
                material_type: "复盘/报告材料",
                material_group: "年度复盘总结模板",
                match_level: "强匹配",
                match_score: 100,
                usage_suggestion: "结合客户实际运行数据替换案例内容。"
              }
            ]
          }
        ],
        unmatched_actions: []
      }
    }
  });

  assert.equal(result.summary.total_actions, 1);
  assert.equal(result.summary.total_materials, 1);
  assert.equal(result.organization_uuid, "org-1");
  assert.equal(
    result.boss_detail_url,
    "https://boss.shadow-rpa.net/simple/manage/microApp/boss/busi/enterpriseDetail?organizationUuid=org-1"
  );
  assert.equal(result.service_items[0].action_name, "年度复盘/QBR");
  assert.equal(result.service_items[0].recommended_materials[0].material_name, "陶陶居｜影刀项目QBR");
  assert.match(result.markdown, /BOSS系统：\[打开客户详情\]\(https:\/\/boss\.shadow-rpa\.net\/simple\/manage\/microApp\/boss\/busi\/enterpriseDetail\?organizationUuid=org-1\)/);
  assert.match(result.markdown, /推荐配套材料/);
});

function fakeHealthScoreResult(): HealthScoreResult {
  return {
    organization_uuid: "org-1",
    organization_name: "Example Customer",
    customer_short_name: "Example",
    health_score: 80,
    customer_health_type: "B_STABLE",
    customer_health_type_cn: "stable customer",
    dimension_scores: {},
    missing_fields: [],
    conflict_fields: []
  };
}

function fakeCustomerHealthContext(): CustomerHealthContext {
  return {
    identity: {
      organization_uuid: "org-1",
      organization_name: "Example Customer",
      customer_short_name: "Example"
    },
    contract: {},
    usage: {},
    apps: {},
    operations: {},
    journey_and_business: {
      questionnaire_score: {
        score: 8,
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
        answers: {},
        questionnaire_score: {
          score: 8,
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
