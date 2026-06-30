# CSM Renewal Orchestration Entry

This module is the CSM orchestration entry for renewal customers. It owns the execution order and delegates all domain logic to adapters and skills.

## Pipeline

```text
CSM orchestration entry
  -> CSM questionnaire collection
  -> HTML productivity report extraction
  -> Excel dashboard extraction
  -> Customer health context merge and validation
  -> Renewal health scoring
  -> Service action recommendation
  -> Annual review report generation
  -> Renewal quotation generation, only when commercial quotation input is provided
```

## Boundaries

- Health scoring only outputs score, dimensions, evidence, missing fields, conflicts, and warnings.
- Service action recommendation consumes the health result and customer context. It must not recalculate health score.
- Annual review generation consumes health and service action outputs. It must not change customer classification.
- Quotation generation requires explicit `quotation_input`. The orchestrator must not invent prices, discounts, gifts, or commercial strategy.

## Default Configuration

```ts
export const CSM_HEALTH_ORCHESTRATOR_CONFIG = {
  enableServiceActionRecommendation: true,
  serviceActionDryRun: true,
  enableAnnualReviewReport: true,
  enableRenewalQuotation: false,
  outputDir: "src/outputs/csm-health-score"
};
```

`enableRenewalQuotation` is false by default. Passing `quotation_input` enables the quotation stage for that run.

## CLI

Interactive questionnaire mode:

```bash
npm.cmd run csm-health-score -- \
  --html "C:/path/to/report.html" \
  --excel "C:/path/to/dashboard.xlsx" \
  --stage renewal
```

Non-interactive mode:

```bash
npm.cmd run csm-health-score -- \
  --html "C:/path/to/report.html" \
  --excel "C:/path/to/dashboard.xlsx" \
  --stage renewal \
  --answers "src/outputs/csm-health-score/customer.answers.json"
```

Optional downstream inputs:

```bash
--material-template-config "templates/material-links.json"
--annual-review-output-dir "src/outputs/csm-health-score/annual-review-reports"
--quotation-input "commercial/quotation-input.json"
```

Disable optional downstream stages:

```bash
--disable-actions
--disable-annual-review
```

Enable quotation without input will skip generation and record a warning instead of inventing commercial data:

```bash
--enable-quotation
```

## Adapter Boundaries

- `html_extract_adapter.ts`: wraps `automation-productivity-report-extractor`.
- `excel_extract_adapter.ts`: wraps `automation-excel-report-extractor`.
- `questionnaire_score_adapter.ts`: wraps `renewal-csm-choice-scoring-skill`.
- `health_score_adapter.ts`: wraps `renewal-health-skill`.
- `service_action_adapter.ts`: wraps `renewal-service-action-recommender`.
- `annual_review_report_adapter.ts`: wraps `renewal-annual-review-report-generator`.
- `renewal_quotation_adapter.ts`: wraps `skills/renewal-quotation-generator`.

All replacements should happen inside adapters or context builders, not inside the orchestrator.
