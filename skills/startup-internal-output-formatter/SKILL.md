---
name: startup-internal-output-formatter
description: Write startup-period customer analysis into a Chinese internal Markdown (.md) file for CSM and TS. Use after startup data fetch, startup health scoring, startup service action recommendation, ticket summarization, and material retrieval have returned structured results, when Codex must produce the final internal md artifact without fetching data, recalculating scores, recommending new actions, inventing materials, or pasting the full report body into chat.
---

# 启动期对内结构化输出 Skill

Use this skill after upstream startup-period analysis has produced structured JSON. This skill is the final internal presentation layer for CSM / TS.

Do not call Boss APIs, parse Excel/HTML/CSV, recalculate startup health score, generate new service actions, retrieve materials, or fabricate links. Only consume upstream structured results, normalize missing fields, and write a Markdown file with visual icons and traffic-light labels.

## Run

From this directory:

```powershell
python -m src.main --input <startup-context.json> --output <internal-output.md>
```

The `--output` path must end with `.md`. The command writes the report file and must not print the report body to stdout.

Use `--today YYYY-MM-DD` only for deterministic tests or backfills that need contract-day calculation from `contract_start_date`.

## Input Contract

Validate against `schemas/input_schema.json` when a schema is needed. The preferred shape is:

```json
{
  "customer_profile": {},
  "startup_health_result": {},
  "key_metrics": {},
  "current_situation": {},
  "risk_summary": {},
  "ticket_summary": {},
  "csm_priority_actions": [],
  "recommended_materials": []
}
```

Also tolerate equivalent camelCase fields from this repo, including `customerProfile`, `healthScoreResult`, `operationData`, `ticketData`, `csmPriorityActions`, and `recommendedMaterials`.

## Output Contract

Create exactly one `.md` file using the same visual style as the renewal internal Markdown: a report title, a quoted summary block, section icons, and traffic-light labels.

The final assistant response after generating the file must be brief: provide the generated `.md` path and validation status only. Do not paste the full Markdown body into chat unless the user explicitly asks to preview it inline.

Use these sections in this exact order:

1. `# 📊 {客户名称} - 启动期对内结构化结论`
2. quoted summary block with `客户阶段`, `启动健康度`, `诊断类型`, and `报告用途`
3. `## 👤 客户名称`
4. `## 📍 客户阶段`
5. `## 🚦 启动健康度`
6. `## 🧭 诊断类型`
7. `## 📌 关键数据`
8. `## 🧩 客户当前情况`
9. `## ⚠️ 主要风险`
10. `## 🛠️ 工单进线频率`
11. `## 🎯 CSM优先动作`
12. `## 📦 推荐弹药包`

Do not wrap the report body in a code fence inside the file. Keep the tone internal, direct, and action-oriented. Avoid customer-facing packaging language.

## Visual Label Rules

Traffic-light labels are display labels only. They must not change upstream score, diagnosis, action order, or materials.

- Startup health: `🟢` for score >= 80 or upstream level `优秀/健康`; `🟡` for score >= 40 or upstream level `合格/需关注/预警`; `🔴` for score < 40; `⚪` when missing.
- Diagnosis: `🟢` for `生产化推进良好型`, `单场景稳定运行型`, `标杆扩散型`; `🔴` for `未启动/账号未激活型`, `冷启动/低活跃预警型`, `稳定性不足/上线卡点型`; otherwise `🟡`.
- Main risk: reuse the diagnosis traffic light, but use `🟡` for green-diagnosis customers because risk still needs monitoring.
- Ticket frequency: `🔴` for high frequency or count >= 8; `🟡` for medium frequency or any positive count; `🟢` for no identified ticket pressure; `⚪` when ticket data is absent.
- CSM priority actions: prefix action rows with `🔴` because they are priority follow-up items from upstream.
- Recommended materials: prefix matched materials with `🟢` because they are available enablement assets. Render each material as `资料名称：链接`. If a material has no link, write `资料名称：暂无链接` rather than inventing one. Use `⚪` when no material is available.

## Field Rules

- Customer name: prefer `customer_profile.customer_name`, then `customer_profile.customer_short_name`, then equivalent top-level or camelCase names. If absent, write `未识别客户名称`.
- Customer stage: prefer `signed_days`; otherwise calculate from `contract_start_date` and current date. If days exceed 90 but the customer is still startup-stage, keep output and add `当前客户已超过标准启动期周期，建议确认是否仍按启动期策略跟进。`
- Startup health: use upstream score and level directly. If only score exists, map `80-100=优秀`, `60-79=合格`, `40-59=需关注`, `0-39=高风险`. Never recalculate score.
- Diagnosis type: prefer upstream `diagnosis_type`. If absent, use a conservative fallback from metrics and current situation. Do not print words like `兜底推断` in the final Markdown.
- Key data: prefer upstream `score_reasons` / `key_findings`; otherwise create up to five short internal judgments from `key_metrics` / `operationData`.
- Current situation and main risk: prefer upstream text; otherwise use diagnosis-type templates.
- Ticket summary: if ticket data is absent, print `⚪ 暂无工单进线数据，建议结合工单系统进一步确认客户是否存在未暴露卡点。`. If present, fill missing user/count/time values with `暂未识别` or `暂缺`.
- CSM priority actions: preserve upstream order and output at most five actions. If absent, print `⚪ 暂无推荐动作，需先调用启动期服务动作推荐 Skill。`.
- Recommended materials: preserve upstream material order and links. Do not invent material names or links. Render every available item as `- 🟢 资料名称：链接`; if the upstream item has no link, render `- 🟢 资料名称：暂无链接`. If absent, print `⚪ 暂无匹配材料，建议先调用材料检索 Skill。`.

## Implementation Map

- `src/formatter.py`: deterministic formatter and field normalization
- `src/main.py`: CLI entry point that writes a `.md` file and does not print the report body
- `schemas/input_schema.json`: accepted input shape
- `schemas/output_schema.json`: generated file artifact shape
- `tests/test_formatter.py`: sample and missing-field coverage

Run validation before handoff:

```powershell
python -m unittest discover -s tests
python ..\..\..\..\..\.codex\skills\.system\skill-creator\scripts\quick_validate.py .
```
