---
name: automation-value-report
description: Generate customer-facing automation application value reports from automation productivity dashboards, HTML reports, customer data pages, spreadsheet exports, or links. Use when the user asks to create, adapt, combine, or update an "应用价值报告", "客户应用价值报告", "自动化生产力报告", "ROI 报告", or similar HTML/PDF-style business report using robot/RPA/application run data, TOP applications, runtime, ROI, FTE, department or business context.
---

# Automation Value Report

## Overview

Create a polished customer-facing Chinese HTML report that combines automation productivity data with business interpretation and next-step recommendations. Preserve credible source metrics, avoid fabricating internal data, and clearly distinguish measured automation data from public/business-background inference.

## Workflow

1. Collect inputs:
   - Source report/template HTML, if provided.
   - Customer automation dashboard HTML/link/export, if provided.
   - Customer name, target month/period, industry, and desired output format.
   - Public company context only when useful for business interpretation.

2. Extract metrics:
   - Data period and customer name.
   - Formal/runtime hours, total runtime hours, run counts, formal share.
   - Calculate automation person-days, FTE, and value amount with this fixed chain when source fields are available:
     - `automation_person_days = formal_runtime_hours * 5 / 8`
     - `fte = automation_person_days / 250`
     - `value_amount = fte * 50000`
   - Use the fixed chain before relying on provided person-day, FTE, or value fields; only fall back to provided values when upstream runtime inputs are missing.
   - Total applications, active applications, new applications.
   - Maturity level, human-machine ratio, account count, if present.
   - Monthly formal runtime trend data. Keep the horizontal axis in calendar months and the metric in hours; prefer `monthly_trend[].month` plus `monthly_trend[].formal_runtime_hours`.
   - TOP applications by current period, cumulative runtime, and increment.
   - Run mode distribution and abnormal/failed signals when available.

3. Interpret metrics by business chain:
   - Group applications by names and context, not just raw rank.
   - Common chains: finance shared services, SRM/procurement, reimbursement/expense systems, inventory, WMS/OMS, platform bills, store reports, sales reports, customer service, fulfillment, marketing, food safety, inspections.
   - Use customer industry language. For restaurant chains, prefer terms like 门店、供应链、库存、平台账单、经营日报、财务共享、食安巡检. For e-commerce, prefer SKU、库存、履约、平台、竞品、动销.

4. Generate report:
   - Use the supplied report style/template when available.
   - Otherwise create a standalone responsive HTML report with:
     - Gradient hero title, metadata pills, and customer focus areas.
     - Four headline KPI cards: formal runtime, automation person-days, FTE, and value amount.
     - Report dashboard with a monthly formal-runtime chart and data judgment list. Normalize month labels to `YYYY-MM`, show hours above each bar, and retain up to the latest 12 months.
     - Core business status with cumulative/current TOP application signals.
     - Benchmark/maturity module.
     - Three customer-specific business modules inferred from application names and industry context.
     - Upgrade roadmap.
     - Action priorities.
     - Footer explaining data basis and missing-field caveats.

5. Validate:
   - Check that all customer names, dates, and headline metrics match the source.
   - Search for stale names or copied context from previous reports.
   - Do not leave placeholder text.
   - Verify the output file opens as plain HTML and includes a print/save-PDF button when appropriate.

## Data Extraction Guidance

For HTML dashboards with embedded Plotly:

- Search for visible cards first: `正式运行时长`, `总运行时长`, `自动化人天`, `提升人效`, `增值金额`, `总应用数量`, `活跃应用`, `新增应用`, `成熟度`, `人机比`.
- Search for Plotly calls such as `Plotly.newPlot('period_top_chart', ...)`, `Plotly.newPlot('total_top_chart', ...)`, and `Plotly.newPlot('inc_chart', ...)`.
- Decode Plotly numeric arrays when they use `{ "dtype": "f8", "bdata": "..." }`; those are little-endian Float64 base64 values.
- Extract labels from `y` arrays and hours from decoded `x` arrays.
- Treat chart titles and hover templates as clues for metric meaning.

When data is missing:

- Say what is missing in the footer or notes.
- Use public/company context only for qualitative recommendations.
- Do not invent runtime, ROI, application count, or TOP application data.

## Report Writing Rules

- Write in concise business Chinese.
- Lead with measured value, then explain what it means operationally.
- Use exact dates, not just "本月", unless the source period is explicitly monthly.
- Keep the dashboard trend chart fixed to month on the horizontal axis and formal runtime hours as the plotted metric. Do not substitute application counts or an undated "current period" bar.
- Keep recommendations tied to observed applications and business chains.
- Avoid generic claims like "全面提升效率" unless tied to a specific workflow.
- Prefer "下一阶段应..." recommendations over vague strategic slogans.
- If using public company context, label it as public/background context.

## Suggested HTML Structure

Use this section order unless the user gives a stronger template:

1. Hero: customer full name, report period/month, customer type, focus areas.
2. KPI cards: formal runtime, automation person-days, FTE, and value amount.
3. Section 1: report dashboard and application overview.
4. Section 2: core business status plus TOP application bars/table.
5. Section 3: benchmark/maturity comparison.
6. Sections 4-6: three business modules tied to observed applications and inferred business chains.
7. Section 7: upgrade roadmap.
8. Section 8: action recommendations and priority.
9. Footer with data basis and caveats.

## Priority Logic

Assign priorities from evidence:

- `P0`: High-runtime production applications, financial controls, inventory controls, platform settlement, failed/abnormal high-impact workflows.
- `P1`: Adjacent workflows that connect high-value applications into a closed loop.
- `P2`: Dashboards, governance, reporting, or future-facing enhancements that depend on stable upstream data.

## Quality Checklist

Before finishing:

- Confirm the output path and link it to the user.
- Run a text search for previous customer names.
- Run a text search for key metrics from the source.
- Ensure the report does not claim access to data that was not provided.
- Ensure tables and KPI notes fit on mobile and print layouts.
- If a browser preview is available, inspect the page visually before final delivery.
