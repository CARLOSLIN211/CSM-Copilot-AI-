---
name: renewal-annual-review-report-generator
description: Generate customer-facing annual renewal review Markdown reports and structured JSON from upstream renewal health-score and service-action outputs. Use when Codex needs to create a 影刀 RPA annual review report for renewal-period customer communication using customer data, RPA usage metrics, health_score, customer_category, scoring_reasons, risk/opportunity points, recommended_actions, required_materials, journeys, tickets, product updates, and template links, without recalculating scores, changing customer classification, inventing customer data, or producing quotations.
---

# 续费年度复盘总结报告生成 Skill

## Overview

Use this skill after the renewal health scoring and service action recommendation steps have produced structured upstream data. The skill generates a customer-facing annual review Markdown report plus a machine-readable JSON result.

This skill only writes the annual review report. Do not score customers, change `customer_category`, infer a new classification, or generate quotations.

## Run

From this directory:

```powershell
python main.py --input fixtures/sample_input.json --output outputs/sample_result.json
```

The input may be one customer object or an array. The JSON output includes `output_files`, `report_summary`, `missing_fields`, and `warnings`.

## Input Contract

Accept upstream fields directly at the top level. Also tolerate common upstream aliases from adjacent skills, such as `customer_type`, `display_customer_type`, `service_suggestions`, `materials_to_prepare`, `score_basis`, `risk_signals`, and nested `customer`, `metrics`, or `csm_inputs`.

Expected inputs include:

- Customer basics: `customer_name`, `customer_short_name`, `organization_uuid`, `industry`, `customer_level`, `csm_name`, `technical_support_name`, contract dates, `days_to_expire`, `renewal_stage`
- RPA metrics: account counts, saturation, runtime hours, unattended ratio, normal end rate, app counts, `top_applications`
- Scoring result: `health_score`, `customer_category`, `dimension_scores`, `scoring_reasons`, `risk_points`, `opportunity_points`
- Service suggestions: `customer_current_status`, `trigger_indicators`, `recommended_actions`, `required_materials`, `action_priority`, `csm_follow_up_items`
- Optional journey/ticket information: `customer_journeys`, ticket counts, `ticket_summary`, `known_issues`
- Template/config: `template_path`, `material_template_links`, `product_update_blocks`, `case_reference_links`, `output_dir`

Missing fields must not fail generation. Record missing values in `missing_fields` and render report cells or paragraphs as `待补充`.

## Report Rules

Generate a Markdown report with at least these sections:

1. `{客户简称}｜影刀项目Review`
2. 合规声明 and report update date
3. `一、项目复盘`
4. `整体数据`
5. `客户健康度判断`
6. `可持续提升`
7. `二、新阶段价值提升方案`
8. `三、影刀全新服务模式`
9. `四、产品功能更新`
10. `五、附件与材料清单`

Use this calculation only when the upstream value is absent and `total_runtime_hours` is present:

- `automation_person_days = total_runtime_hours * 5 / 8`
- `productivity_improvement = automation_person_days / 250`
- `value_amount = productivity_improvement * 50000`

If runtime is missing, mark dependent values as `待补充`. Do not invent usage data, money, discount, quoted price, or gifted account information.

## Content Guardrails

- Preserve upstream `health_score` and `customer_category` exactly.
- Cite upstream `scoring_reasons`; if absent, state that the scoring basis is `待补充`.
- Use only upstream `recommended_actions` for recommendation content. Do not add contradictory service actions.
- For `风险客户`, include a repair path, stability governance, and value rebuilding language.
- For `平续客户`, emphasize value review, renewal progress, and stable operation.
- For `增购客户`, emphasize account expansion, scenario replication, department expansion, and ROI proof, but only where upstream data supports it.
- Use professional, restrained, consultative customer-facing language. Avoid internal slang.
- If `product_update_blocks` is empty, keep a generic product update placeholder and mark `可根据最新产品版本材料补充`.

## Implementation Map

- `main.py`: CLI and deterministic report generator
- `schema.py`: canonical field aliases and report constants
- `templates/annual_review_report_template.md`: section template and writing standard
- `fixtures/sample_input.json`: runnable sample
- `fixtures/expected_output.md`: sample expected Markdown shape
- `tests/test_renewal_annual_review_report.py`: unit tests

Run tests before handoff:

```powershell
python -m unittest discover -s tests
```
