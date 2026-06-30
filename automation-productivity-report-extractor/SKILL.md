---
name: automation-productivity-report-extractor
description: Extract standardized customer productivity JSON from Yingdao automation productivity report HTML files. Use when the input is an automation/RPA productivity report and Codex needs to parse DOM card values, data-period/data-total attributes, JavaScript variables, Plotly.newPlot chart payloads, ganttData, boxData, or Plotly bdata for CSM renewal scoring, customer health analysis, or renewal-risk handoff.
---

# Automation Productivity Report Extractor

Use this skill to convert a static Yingdao automation productivity report HTML into a complete, source-tracked JSON payload for downstream CSM renewal and health workflows. The output includes base normalized fields plus startup-phase and renewal-phase field packs with Chinese label mappings.

## Quick Start

Run from this skill directory:

```bash
python -m automation_productivity_report_extractor.extractor --input <report.html> --output <output.json>
```

Optionally pass CRM/BOSS/CSM facts that are not present in the report:

```bash
python -m automation_productivity_report_extractor.extractor --input <report.html> --output <output.json> --metadata <metadata.json>
```

Python API:

```python
from automation_productivity_report_extractor import extract_report, extract_report_from_file
```

## Extraction Rules

1. Parse visible DOM text and cards, including `data-period` and `data-total`.
2. Parse embedded JS variables: `fig_mon_dur`, `fig_mon_count`, `fig_trend`, `detailPieData`, `ganttData`, and `boxData`.
3. Parse `Plotly.newPlot(...)` calls directly from source JSON; do not use browser rendering, OCR, SVG coordinates, or screenshots.
4. Decode Plotly typed arrays such as `{"dtype":"f8","bdata":"..."}`.
5. Fill fields from HTML first, then use `metadata_override` only for still-missing fields. Do not invent commercial, CSM, contract, or subjective risk facts.
6. Mark every primary field in `field_sources` as `html`, `metadata_override`, `derived`, or `missing`.
7. Return a complete schema even when individual fields fail; add concrete messages to `warnings`.
8. Populate `startup_phase`, `renewal_phase`, `startup_phase_zh`, `renewal_phase_zh`, `field_labels_zh`, and `phase_field_sources` for direct business handoff.

## Important Files

- `automation_productivity_report_extractor/extractor.py`: main extractor, field mapping, derived calculations, CLI.
- `automation_productivity_report_extractor/plotly_parser.py`: JS assignment parsing, Plotly call parsing, bdata decoding.
- `automation_productivity_report_extractor/schema.py`: output schema and source constants.
