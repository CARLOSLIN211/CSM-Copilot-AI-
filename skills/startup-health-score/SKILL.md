---
name: startup-health-score
description: Deterministically score startup-period customer health from structured upstream customer data. Use when Codex needs to calculate startup health for signed RPA customers within the first three months, including startup rate, penetration, stability, account activation, active account usage, active app ratio, deep app value index, production success rate, runtime volatility, confidence, warnings, and short diagnostic findings. This skill must not parse raw HTML or Excel, call external APIs, retrieve materials, generate long reports, or run full service-action orchestration.
---

# 启动健康度评分 Skill

Use this skill only after upstream extraction or orchestration has produced a structured startup customer JSON object. Do not parse raw HTML or Excel here.

## Run

From this directory:

```powershell
python -m src.main --input <customers.json> --output <startup_scores.json>
```

The input may be one customer object or an array of customer objects. The output is JSON only.

## Input Contract

Validate incoming data against `schemas/input_schema.json` when a schema is needed. The scorer accepts a flat customer object with these field groups:

- Customer identity and contract fields: `organization_uuid`, `organization_name`, `customer_short_name`, `customer_star_level`, `csm_owner`, `technical_support`, `rpa_stage`, `contract_start_date`, `contract_end_date`, `days_since_contract_start`, `days_to_expire`
- Account fields: `total_advanced_accounts`, `activated_advanced_accounts`, `active_advanced_accounts`, `account_usage_details`
- App fields: `total_app_count`, `active_app_count`, `app_usage_details`
- Runtime fields: `current_month_normal_finish_count`, `current_month_total_formal_run_count`, `current_month_total_run_count`, `recent_15_days_runtime_hours`
- Optional context fields: `monthly_new_app_count`, `half_year_new_app_count`, `active_basic_accounts`, `unattended_runtime_hours`, `total_runtime_hours`, `customer_journey_count`, `customer_journey_content`, `csm_subjective_risk`, `csm_notes`

Prefer account/app detail arrays when present:

- Account activation: `recent_15_workday_avg_formal_runtime_hours > 1`
- Account activity: `recent_15_workday_avg_formal_runtime_hours > 2`
- Effective app: `monthly_formal_runtime_hours > 2` and `command_line_count > 100`

Never use organization-level runtime to infer account-level usage, and never use aggregate app runtime to infer the deep app value index.

## Output Contract

Return the structure defined in `schemas/output_schema.json`:

- `model_version = "startup-health-score-v3"`
- `total_score`
- `health_level`: `健康`, `合格`, or `预警`
- `module_scores.startup_rate`
- `module_scores.penetration`
- `module_scores.stability`
- `key_findings`
- `risk_points`
- `opportunity_points`
- `suggested_csm_actions`
- `calculation_details`
- `confidence`
- `warnings`

Keep diagnosis concise. Do not generate long reports, material recommendations, external links, renewal recommendations, or a full service playbook.

## Scoring Rules

Total score is a direct sum of six sub-scores:

- Account activation: 25 points
- Active account usage: 15 points
- Active app ratio: 20 points
- Deep app value index VI: 15 points
- Production success rate: 15 points
- Runtime volatility: 10 points

Score thresholds live in `src/config.py`.

### Startup Rate: 40 Points

Account activation rate:

- `activated_advanced_accounts / total_advanced_accounts`
- If `account_usage_details` exists, calculate activated accounts from account details.
- Score: `>=80%:25`, `>=60%:20`, `>=40%:15`, `>=20%:8`, otherwise `0`.

Active account rate:

- `active_advanced_accounts / total_advanced_accounts`
- If `account_usage_details` exists, calculate active accounts from account details.
- Score: `>=70%:15`, `>=50%:12`, `>=30%:8`, `>=10%:4`, otherwise `0`.

### Penetration: 35 Points

Active app ratio:

- `active_app_count / total_app_count`
- If `app_usage_details` exists, calculate active apps using the effective app definition.
- Score: `>=70%:20`, `>=50%:16`, `>=30%:10`, `>=10%:5`, otherwise `0`.

Deep app value index VI:

- Calculate only from effective apps.
- `VI = sum(monthly_formal_runtime_hours * complexity_weight) / active_app_count`
- Complexity weight: `<300 lines:0.1`, `300-500 lines:1.0`, `>500 lines:1.5`
- If no app details exist, score `0`, warn, and lower confidence.
- Score: `>=8:15`, `>=5:12`, `>=3:8`, `>=1.5:4`, otherwise `0`.

### Stability: 25 Points

Production success rate:

- `current_month_normal_finish_count / current_month_total_formal_run_count`
- If formal run count is missing, fallback to `current_month_total_run_count` and warn about metric scope.
- Score: `>=95%:15`, `>=90%:12`, `>=80%:8`, `>=70%:4`, otherwise `0`.

Runtime volatility:

- `std(recent_15_days_runtime_hours) / mean(recent_15_days_runtime_hours)`
- Empty arrays score `0` and warn.
- Mean `0` sets volatility to `999` and scores `0`.
- Fewer than 5 days can be calculated but lowers confidence and warns.
- Score: `<=0.3:10`, `<=0.6:8`, `<=1.0:5`, `<=1.5:2`, otherwise `0`.

## Classification

- `total_score >= 80`: `健康`
- `60 <= total_score < 80`: `合格`
- `total_score < 60`: `预警`

## Missing Data

Missing critical fields do not fail the whole score. Instead:

- Score the affected sub-item as `0`.
- Add an explicit warning.
- Lower `confidence`.
- Do not invent values.

Confidence:

- No critical missing fields: `高`
- 1-2 critical missing fields: `中`
- 3 or more critical missing fields: `低`

## Implementation Map

Core logic lives in `src/scorer.py`:

- `calculateStartupHealthScore`
- `calculateActivationScore`
- `calculateActiveAccountScore`
- `calculateActiveAppScore`
- `calculateDeepAppValueScore`
- `calculateProductionSuccessScore`
- `calculateRuntimeVolatilityScore`
- `classifyStartupHealthLevel`
- `generateStartupDiagnosis`
- `safeDivide`
- `clampScore`

Run `python -m pytest -q` from this directory before handing off changes.
