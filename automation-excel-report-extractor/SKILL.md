---
name: automation-excel-report-extractor
description: Extract source-tracked standardized JSON from Yingdao automation productivity Excel workbooks for RPA customer success, onboarding-phase health, renewal-phase health, and cross-validation against automation_productivity_report_extractor HTML output. Use when Codex needs to read .xlsx report sheets such as 企业汇总数据, 企业月数据, 用户汇总数据, 应用汇总数据, 运行明细数据, or 应用TOP数据 and produce renewal/onboarding fields with field_sources and warnings.
---

# Automation Excel Report Extractor

Use this skill to convert a Yingdao automation productivity Excel workbook into stable customer-health JSON for renewal or onboarding workflows.

## Quick Start

Run from this skill directory:

```bash
python -m automation_excel_report_extractor.extractor --input <report.xlsx> --scenario renewal --output output.json
python -m automation_excel_report_extractor.extractor --input <report.xlsx> --scenario onboarding --output output.json --metadata metadata.json
```

Python API:

```python
from automation_excel_report_extractor import extract_excel_report, compare_with_html_extract
```

## Extraction Rules

1. Prefer these sheets: `企业汇总数据`, `企业月数据`, `用户月数据`, `用户汇总数据`, `应用月数据`, `应用汇总数据`, `运行明细数据`, and `应用TOP数据`.
2. Do not prioritize `数据大盘`; it may contain stale or failed formulas such as `#NAME?`.
3. Fill complete renewal/onboarding schemas even when a sheet or field is missing.
4. Use this priority: direct Excel value, derived value from Excel detail, `metadata_override`, then `null`.
5. Never infer CSM, technical support, customer level, renewal stage, contract date, expiry days, renewal amount, subjective risk, or CSM remark from names or runtime behavior.
6. Mark every output field in `field_sources` as `excel:<sheet>.<column>`, `derived:<rule>`, `metadata_override`, or `missing`.
7. Convert dates to `YYYY-MM-DD`, months to `YYYY-MM`, numeric fields to `int` or `float`, and Excel error/blank values to `None`.
8. Keep parsing resilient: individual field failures must add warnings rather than abort the whole extraction.

## Important Files

- `automation_excel_report_extractor/extractor.py`: public API and CLI.
- `automation_excel_report_extractor/workbook_reader.py`: workbook loading, sheet discovery, header normalization, and value cleanup.
- `automation_excel_report_extractor/field_mapper.py`: field mapping and metadata merge rules.
- `automation_excel_report_extractor/metrics.py`: derived metrics, TOP apps, ratios, and robot scheduling score.
- `automation_excel_report_extractor/schema.py`: renewal/onboarding schemas, source constants, and tolerance config.
- `automation_excel_report_extractor/validator.py`: schema completion and HTML cross-validation.
