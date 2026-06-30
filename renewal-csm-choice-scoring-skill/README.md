# renewal_csm_choice_scoring_skill

This module scores the CSM manual-choice portion of renewal-period customer health. It only converts selected CSM answers into structured scoring output. It does not produce service recommendations, renewal strategies, action plans, or customer-data modifications.

The Codex-discoverable skill name is normalized to `renewal-csm-choice-scoring-skill`.

## Input JSON

```json
{
  "organization_uuid": "xxx",
  "organization_name": "某某客户",
  "stage": "renewal",
  "answers": {
    "key_person_status": "stable",
    "automation_owner_status": "clear_active",
    "app_build_status": "continuous_building",
    "business_demand_status": "continuous_demand",
    "value_recognition_status": "clear_recognition",
    "sales_relationship_status": "good",
    "upsell_signals": ["account_expansion", "new_scenario"]
  }
}
```

## Output JSON

```json
{
  "organization_uuid": "xxx",
  "organization_name": "某某客户",
  "stage": "renewal",
  "dimension": "csm_choice_score",
  "score_100": 97.0,
  "weighted_score_10": 9.7,
  "question_scores": {
    "key_person_status": {
      "answer": "stable",
      "score": 100.0,
      "weight": 0.15,
      "weighted_contribution": 15.0
    }
  },
  "risk_tags": ["key_person_stable", "upsell_signal_detected"],
  "warnings": [],
  "missing_fields": [],
  "is_valid": true
}
```

## Scoring Rules

Rules are configured in `config/scoring_rules.json`.

Question weights:

- `key_person_status`: 15%
- `automation_owner_status`: 15%
- `app_build_status`: 15%
- `business_demand_status`: 15%
- `value_recognition_status`: 20%
- `sales_relationship_status`: 10%
- `upsell_signals`: 10%

Single-choice questions use the configured option score directly. Missing answer fields score `50`, are added to `missing_fields`, and produce a warning. Invalid enum values score `50`, produce a warning, and set `is_valid` to `false`.

`upsell_signals` is multi-select:

- 3 or more positive signals: `100`
- 2 positive signals: `85`
- 1 positive signal: `70`
- only `no_opportunity`: `40`
- only `unknown`: `50`
- empty selection: `50`

When `no_opportunity` appears together with a positive signal, scoring follows the positive signal count and records a conflict warning. When `unknown` appears with any other option, `unknown` is ignored and a warning is recorded.

## Run Tests

From this directory:

```powershell
python -m pytest -q
```

If `python` points to the WindowsApps placeholder, use the Codex bundled Python or a real local Python executable.

## Programmatic Use

```python
from src.scorer import score_csm_choices

result = score_csm_choices(input_data)
```

CLI:

```powershell
python -m src.main --input input.json --output output.json
```

## Main Scoring Skill Integration

The main renewal health scoring skill can use this module's `score_100` as `csm_choice_score`:

```text
final_health_score =
  account_saturation_score * 0.20
+ production_value_score * 0.25
+ automation_maturity_score * 0.15
+ stability_score * 0.15
+ app_asset_growth_score * 0.15
+ csm_choice_score * 0.10
```

In other words:

```text
csm_choice_score = this module output score_100
weighted_score_10 = score_100 * 0.10
```
