---
name: renewal-csm-choice-scoring-skill
description: Deterministically ask, record, and score CSM manual choice-question judgments for the final 10% of renewal-period customer health scoring. Use when Codex needs to collect CSM subjective renewal signals, validate choice answers, calculate csm_choice_score, weighted_score_10, question_scores, risk_tags, missing_fields, and warnings from structured JSON. This skill must not output service recommendations, renewal strategies, action plans, or modify customer data.
---

# 续费 CSM 选择题评分 Skill

Use this skill for the manual CSM judgment layer of renewal health scoring. It converts CSM-selected options into a deterministic `0-100` `csm_choice_score`, then calculates the `0-10` contribution used by the main renewal health scorer.

The project alias requested by the business spec is `renewal_csm_choice_scoring_skill`; the Codex-discoverable skill name is normalized to `renewal-csm-choice-scoring-skill`.

## Workflow

1. If structured JSON already exists, validate and score it with `score_csm_choices(input_data)`.
2. If answers are missing, ask the CSM the seven choice questions from `config/scoring_rules.json`.
3. Record only option keys, not free-form recommendations. Use `unknown` when the CSM cannot judge a single-choice question.
4. Return JSON only: score, weighted score, per-question score details, tags, missing fields, warnings, and validity.
5. Never generate service suggestions, renewal strategies, next actions, or customer handling advice.

## Input Shape

Expected top-level fields:

- `organization_uuid`
- `organization_name`
- `stage`, which must be `renewal`
- `answers`

Expected answer fields:

- `key_person_status`
- `automation_owner_status`
- `app_build_status`
- `business_demand_status`
- `value_recognition_status`
- `sales_relationship_status`
- `upsell_signals`

Use `schemas/input_schema.json` when schema validation is needed.

## Run

From this directory:

```powershell
python -m pytest -q
python -m src.main --input input.json --output output.json
```

Programmatic use:

```python
from src.scorer import score_csm_choices

result = score_csm_choices(input_data)
```

## Scoring Rules

All weights, option scores, labels, question text, tag mappings, and warning messages live in `config/scoring_rules.json`.

Missing answer fields do not stop scoring. Score the missing question as `50`, record the field in `missing_fields`, and add a warning.

Invalid enum values do not stop scoring. Score the invalid question as `50`, add a warning, and set `is_valid` to `false`.

## Output Contract

Return the structure described by `schemas/output_schema.json`, including:

- `dimension: "csm_choice_score"`
- `score_100`
- `weighted_score_10`
- `question_scores`
- `risk_tags`
- `warnings`
- `missing_fields`
- `is_valid`

The main renewal health scoring skill can use `score_100` as its `csm_choice_score` input:

```text
final_health_score =
  account_saturation_score * 0.20
+ production_value_score * 0.25
+ automation_maturity_score * 0.15
+ stability_score * 0.15
+ app_asset_growth_score * 0.15
+ csm_choice_score * 0.10
```
