# CSM Copilot

CSM Copilot is an agent orchestration workspace for renewal customer health scoring, service action recommendation, automation value report generation, and renewal quotation generation.

The project is organized as an orchestration entry plus independent skills. The orchestrator owns the execution order and input/output contracts; each skill owns one domain capability.

## Current Pipeline

```text
CSM orchestration entry
  -> CSM questionnaire collection
  -> HTML productivity report extraction
  -> Excel dashboard extraction
  -> Customer health context merge and validation
  -> Renewal health scoring
  -> Service action recommendation
  -> Service material retrieval from knowledge base
  -> Service result output integration
  -> Automation value report generation
  -> Renewal quotation generation, only when commercial quotation input is provided
```

## Repository Structure

```text
src/
  agents/
    csm_health_orchestrator/          Main CSM renewal orchestration entry
    csm_service_action_orchestrator/  Reserved service action orchestration boundary
  cli/
    csm-health-score.ts               CLI entry for local runs
  services/                           Context builders, validation, policies, questionnaire runner
  skills/adapters/                    TypeScript adapters around local Python skills
  outputs/                            Local generated outputs, ignored except .gitkeep
tests/                                Node test suite for orchestration contracts

skills/automation-productivity-report-extractor/  HTML productivity report extraction skill
skills/automation-excel-report-extractor/         Excel dashboard extraction skill
skills/automation-report-recognition/             Renewal report recognition helper skill
skills/renewal-csm-choice-scoring-skill/          CSM questionnaire scoring skill
skills/renewal-health-skill/                      Renewal health scoring skill
skills/renewal-service-action-recommender/        Service action recommendation skill
skills/material-retrieval-skill/                  Knowledge-base material retrieval skill
skills/service-result-output-formatter/           Final CSM service output formatter skill
skills/automation-value-report/                   Automation value report generation skill
skills/renewal-quotation-generator/               Renewal quotation generation skill
```

## Requirements

- Node.js 24 or newer
- Python 3.12 or compatible runtime for the local Python skills
- PowerShell on Windows for the examples below

The Node entry uses native TypeScript execution through modern Node.js.

## Install

```powershell
npm install
```

There are currently no checked-in Node dependencies, but running install is harmless and prepares the workspace if dependencies are added later.

## Run The Main Orchestrator

Interactive questionnaire mode:

```powershell
npm.cmd run csm-health-score -- `
  --html "C:\path\to\automation-productivity-report.html" `
  --excel "C:\path\to\dashboard.xlsx" `
  --stage renewal
```

Non-interactive questionnaire mode:

```powershell
npm.cmd run csm-health-score -- `
  --html "C:\path\to\automation-productivity-report.html" `
  --excel "C:\path\to\dashboard.xlsx" `
  --stage renewal `
  --answers "C:\path\to\answers.json"
```

Optional downstream inputs:

```powershell
--material-template-config "C:\path\to\material-links.json"
--material-knowledge-base "C:\path\to\CSM_Agent_资料推送索引库_仅含链接.md"
--annual-review-output-dir "src\outputs\csm-health-score\automation-value-reports"
--quotation-input "C:\path\to\quotation-input.json"
```

Disable optional downstream stages:

```powershell
--disable-actions
--disable-material-retrieval
--disable-service-result-output
--disable-annual-review
```

Enable quotation without commercial input will skip generation and record a warning instead of inventing quotation data:

```powershell
--enable-quotation
```

## Test

Node orchestration tests:

```powershell
npm.cmd test
```

Python test dependencies:

```powershell
python -m pip install -r requirements-dev.txt
```

Python skill tests can be run per skill, for example:

```powershell
Push-Location skills\renewal-health-skill
python -m pytest tests
Pop-Location

Push-Location skills\renewal-service-action-recommender
python -m pytest tests
Pop-Location

Push-Location skills\automation-value-report
python -m pytest tests
Pop-Location

Push-Location skills\renewal-quotation-generator
python -m pytest tests
Pop-Location
```

## Output And GitHub Sync Notes

Generated customer outputs under `src/outputs/` are intentionally ignored by Git. The directory structure is kept with `.gitkeep` files, while local JSON, Markdown reports, answer files, and customer-specific artifacts stay on the local machine.

Python caches, Node dependencies, local environment files, editor metadata, and customer-specific extraction dumps are also ignored.

Before pushing to GitHub, verify the files that will be included:

```powershell
git status --short
git check-ignore -v src\outputs\csm-health-score\jmj-renewal-test.json
```

Then create the first commit:

```powershell
git add .
git commit -m "Initial CSM copilot orchestration workspace"
```

After creating an empty repository on GitHub:

```powershell
git remote add origin https://github.com/<owner>/<repo>.git
git branch -M main
git push -u origin main
```

## Boundaries

- Health scoring only outputs customer health, dimension scores, evidence, missing fields, conflict fields, and warnings.
- Service action recommendation consumes health results and customer context. It must not recalculate health score.
- Service material retrieval consumes service action results and a linked material knowledge base. It must not recalculate health score, reclassify the customer, or invent material links.
- Service result output integration merges service actions and matched materials into a CSM-readable output. It must not create new strategy or material links.
- Automation value report generation consumes measured automation metrics, health context, and service action outputs. It must not change customer classification or invent customer usage data.
- Quotation generation requires explicit commercial quotation input. The orchestrator must not invent prices, discounts, gifts, or commercial strategy.

## Planned Output Layer

The next productized artifact should be a compact renewal customer diagnosis card for CSM batch review. It should be implemented as a separate output layer instead of being mixed into the automation value report.
