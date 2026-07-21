---
name: renewal-health-score
description: Deterministically score renewal-period customer health from structured JSON produced by upstream HTML and Excel extractor skills. Use when Codex needs to calculate renewal health scores, six dimension scores, evidence, risk signals, missing fields, conflict fields, field sources, confidence level, and customer health type. This skill must not generate service recommendations, operational actions, follow-up plans, or renewal suggestions.
---

# 续费健康度评分 Skill

Use this skill only after upstream HTML/Excel extraction has produced structured customer JSON. Do not parse raw HTML or Excel here.

## Run

From this directory:

```powershell
python -m src.main --input <customers.json> --output <health_scores.json>
```

The input may be one customer object or an array of customer objects. The output is JSON only.

## Input Contract

Validate incoming data against `schemas/input_schema.json` when a schema is needed. The scorer accepts these sections:

- `customer`
- `account_metrics`
- `runtime_metrics`
- `app_metrics`
- `resource_metrics`
- `journey_business_metrics`
- `source_payloads.html_extracted`
- `source_payloads.excel_extracted`

Fields may be incomplete. Missing fields must not stop scoring; record them in `missing_fields`, lower `confidence_level`, and use the dimension default score where required.

## Output Contract

Return the structure defined in `schemas/output_schema.json`:

- `health_score`
- `weighted_total_score`: weighted total before risk caps
- `raw_dimension_scores`: flat map of each dimension's pre-weight raw score
- `weighted_dimension_scores`: flat map of each dimension's weighted contribution
- `customer_health_type` and `customer_health_type_cn`
- six `dimension_scores`, each with score, weight, weighted score, level, evidence, and used metrics
- `derived_metrics`
- `risk_signals`
- `missing_fields`
- `conflict_fields`
- `data_quality_warnings`
- `field_sources`
- `confidence_level`
- `scoring_version`

Never include service recommendations, next-step actions, playbooks, follow-up plans, summaries that advise CSM behavior, or opportunity recommendations.

## Scoring Rules

Score each dimension as exactly `100`, `80`, `60`, or `30`, then calculate the weighted total to one decimal place. Keep both the flat pre-weight scores and the flat weighted contributions in the output for downstream skills. `weighted_total_score` is the weighted score before risk caps; `health_score` is the final score after risk caps and is used for classification.

Weights:

- Account saturation: `20%`
- Production dependency: `25%`
- Automation maturity: `15%`
- Runtime stability: `15%`
- App asset growth: `15%`
- Journey and business certainty: `10%`

Derived metrics:

- `advanced_account_saturation = active_advanced_accounts / total_advanced_accounts`
- Prefer `monthly_formal_runtime_hours`; otherwise use `monthly_non_debug_runtime_hours`
- Prefer `half_year_normal_runtime_hours`; otherwise use `half_year_total_runtime_hours`
- `formal_runtime_ratio = monthly_formal_runtime_hours / monthly_total_runtime_hours`; never divide a monthly numerator by cumulative total runtime
- Prefer `unattended_runtime_hours / monthly_total_runtime_hours`; if monthly total runtime is missing, legacy cumulative fallback must be recorded in evidence and `data_quality_warnings`; otherwise use `unattended_run_count / total_run_count`
- `normal_finish_rate = normal_run_count / total_run_count`
- `abnormal_finish_rate = 1 - normal_finish_rate`

Runtime field口径:

- `monthly_total_runtime_hours`: monthly denominator for runtime ratios.
- `cumulative_total_runtime_hours`: lifetime total runtime, not valid for `formal_runtime_ratio`.
- `total_runtime_hours`: legacy compatibility field; treat as potentially cumulative and avoid using it for formal monthly ratios.

Conflict handling:

- If HTML and Excel numeric values differ by more than 5%, record `conflict_fields`.
- Runtime and application metrics prefer HTML report values.
- Customer, contract, renewal stage, CSM, account, journey, remark, and subjective-risk fields prefer Excel/manual values.
- Differences within 5% may be silently resolved and traced in `field_sources`.

Risk caps:

- Any strong risk caps total score at `70`.
- Three or more strong risks cap total score at `60`.
- Business certainty score `30` plus production dependency score `<= 60` caps total score at `60`.
- Set `cap_applied = true` and populate `cap_reason` whenever a cap changes the score.

Classification:

- `>= 85`: `A_HEALTHY_HIGH_VALUE`, 高健康高价值客户
- `70-84.9`: `B_STABLE`, 稳定健康客户
- `50-69.9`: `C_ATTENTION_REQUIRED`, 需关注客户
- `< 50`: `D_HIGH_RISK`, 高风险客户

## Implementation Map

Core logic lives in `src/scorer.py`:

- `normalizeInput`
- `resolveFieldConflicts`
- `calculateDerivedMetrics`
- `scoreAccountSaturation`
- `scoreProductionDependency`
- `scoreAutomationMaturity`
- `scoreRuntimeStability`
- `scoreAppAssetGrowth`
- `scoreBusinessCertainty`
- `applyRiskCaps`
- `calculateFinalScore`
- `classifyCustomer`
- `buildOutput`

Run `python -m pytest -q` before handing off changes.
