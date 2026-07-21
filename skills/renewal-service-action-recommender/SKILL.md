---
name: renewal-service-action-recommender
description: Deterministically generate traceable CSM, TS, and sales service action recommendations from upstream renewal health-score output. Use when Codex needs to consume renewal-period scoring JSON with customer_type, health_score, metrics, csm_inputs, days_to_expire, and material_template_config, then produce trigger_action_items, service_suggestions, materials_to_prepare, data_gap, service_mode, and next_step without recalculating health score or inventing actions.
---

# 续费客户服务动作推荐 Skill

Use this skill after the upstream renewal health scoring skill has produced structured JSON. Do not recalculate health score or customer classification here.

## Run

From this directory:

```powershell
python -m src.main --input <health-score-output.json> --output <service-actions.json>
```

The input may be one customer object or an array of customer objects. The output is JSON only.

## Input Contract

Validate incoming data against `schemas/input_schema.json` when a schema is needed. The recommender expects:

- `customer_name`, `customer_stage`, `days_to_expire`, `health_score`
- `customer_type`: one of `风险客户`, `平续客户`, `增购客户`
- `metrics`: upstream scoring metrics as decimals for percentages
- `csm_inputs`: CSM, TS, and sales supplemental signals
- `material_template_config`: optional material names or canonical keys mapped to template links

Missing fields must not be invented. If a rule depends on a missing field, skip that rule and record `data_gap`.

## Rule Workflow

1. Select the rule set from `config/rules.json` by `customer_type`.
2. Evaluate every rule row in the selected rule set.
3. For each hit, output exactly one `trigger_action_item`.
4. Preserve traceability: `source_rule_id`, `trigger_indicator`, `actual_value`, `customer_situation`, `recommended_action`, `owner`, `priority`, and `materials`.
5. Summarize matched items into up to five `service_suggestions`; suggestions may merge identical actions but must preserve `source_rule_ids` and `source_trigger_indicators`.
6. Build `materials_to_prepare` from matched rule materials and resolve template links from `material_template_config`.

## Service Mode

- `风险客户` -> `价值恢复`
- `平续客户` -> `稳定平续`
- `增购客户` with any explicit expansion signal -> `增购推进`
- `增购客户` without explicit expansion signal -> display as `增购潜力客户` and use `增购孵化`

Expansion signals are `has_expansion_signal`, `has_new_department_interest`, `has_new_scenario_interest`, `has_new_function_interest`, and `has_ai_interest`.

## Expiry Rhythm

`days_to_expire` affects sorting, priority, notes, and `next_step`; it must not change whether a rule hits. For customers expiring within 30 days, prioritize renewal contact, procurement process, budget approval, key-person confirmation, and risk closure.

## Implementation Map

- `src/recommender.py`: deterministic recommendation engine
- `src/main.py`: CLI entry point
- `config/rules.json`: maintainable business rule table
- `schemas/input_schema.json`: accepted input structure
- `schemas/output_schema.json`: output structure
- `tests/test_recommender.py`: required sample coverage

Run tests before handoff:

```powershell
python -m unittest discover -s tests
```
