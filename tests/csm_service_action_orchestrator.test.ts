import assert from "node:assert/strict";
import test from "node:test";
import { runCsmServiceActionOrchestrator } from "../src/agents/csm_service_action_orchestrator/index.ts";
import { recommendServiceActions } from "../src/skills/adapters/service_action_adapter.ts";
import type { CustomerHealthContext, HealthScoreResult } from "../src/agents/csm_health_orchestrator/types.ts";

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
