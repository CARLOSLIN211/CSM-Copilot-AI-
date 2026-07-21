---
name: startup-service-action-recommender
description: Deterministically recommend startup-period CSM and TS service actions from startup health-score output plus customer operation and ticket indicators. Use when Codex needs to consume structured startup customer JSON, including startupHealthScore or total_score, startupRateScore, penetrationScore, stabilityScore, operationData, ticketData, and diagnosisType, then output prioritized CSM actions, TS support actions, recommended materials, and a 15-day execution plan without recalculating health score.
---

# 启动期服务动作推荐 Skill

Use this skill after the upstream startup health scoring skill or orchestration layer has produced structured JSON. Do not parse raw HTML or Excel here, and do not recalculate startup health score.

## Run

From this directory:

```powershell
python -m src.main --input <startup-health-or-context.json> --output <service-actions.json>
```

The input may be one customer object or an array of customer objects. The output is JSON only.

## Input Contract

Validate incoming data against `schemas/input_schema.json` when a schema is needed. The recommender accepts either:

- A startup health score result from `startup-health-score`, with `total_score`, `health_level`, `module_scores`, and `calculation_details`.
- A service-action context object with `customerProfile`, `healthScoreResult`, `operationData`, `ticketData`, and optional `csmInputs`.

Missing fields must not be invented. If a rule depends on a missing field, skip the exact metric trigger where needed and record `dataGap`.

## Rule Workflow

1. Read startup health total score.
2. Read startup rate, penetration, and stability dimension scores.
3. Read key operation and ticket indicators.
4. Trigger actions from score bands and metric thresholds.
5. Calculate `actionPriorityScore` for every hit from trigger strength, diagnosis-type weight, risk weight, ticket weight, and deadline weight.
6. Sort by priority score, then output up to five CSM priority actions, up to three TS support actions, up to five recommended materials, and up to three 15-day plan phases.

Diagnosis type does not directly decide all actions; it only adds sorting weight and fallback actions.

## Output Contract

Return the structure defined in `schemas/output_schema.json`:

- `diagnosis.type`
- `diagnosis.keyJudgement`
- `serviceStrategy.priority`
- `serviceStrategy.strategySummary`
- `csmPriorityActions`
- `tsSupportActions`
- `recommendedMaterials`
- `fifteenDayPlan`
- `dataGap`

Each action must include `actionCode`, `action`, `actionPriorityScore`, `triggerReason`, `owner`, `suggestedDeadline`, `expectedOutcome`, and `recommendedMaterials`.

## Implementation Map

- `src/recommender.py`: deterministic recommendation engine
- `src/main.py`: CLI entry point
- `schemas/input_schema.json`: accepted input shape
- `schemas/output_schema.json`: output shape
- `tests/test_recommender.py`: required sample coverage

Run tests before handoff:

```powershell
python -m unittest discover -s tests
```
