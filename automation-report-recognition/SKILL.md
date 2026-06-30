---
name: automation-report-recognition
description: Extract evidence-backed renewal-scoring fields from an automation productivity report HTML and produce a safe handoff with field coverage, evidence, and CSM follow-ups. Use as an auxiliary skill before renewal-health-skill when the input is an automation productivity report; it does not calculate renewal scores or infer missing commercial facts.
---

# 自动化报告字段识别（辅助）

1. Run `python -m src.report_recognition_cli --input <report.html> --output <recognition.json>` from this skill directory.
2. Extract visible business text, static tables, and the `boxData` static execution-record payload only. Ignore presentation and chart-rendering nodes.
3. Return evidence, mapped scoring fields, coverage, and CSM supplements. Preserve `满足`、`部分满足`、`缺失`; never promote a partial or missing fact to a score-ready value.
4. Do not calculate a renewal health score. If `scoring_handoff.ready_for_core_scoring` is `true`, pass `candidate_payload` to the sibling `renewal-health-skill` for its authoritative validation and scoring.

The core input contract remains owned by `renewal-health/src/models.py`; this helper must not import or duplicate the scoring model.
