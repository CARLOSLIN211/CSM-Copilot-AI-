---
name: service-result-output-formatter
description: Create one polished Chinese Markdown (.md) CSM service recommendation report from upstream customer-success analysis results. Use when Codex has structured outputs from health scoring, service action recommendation, material retrieval, annual review context, or related CSM workflow skills and must write the final copy-ready Markdown file with tables, traffic-light status icons, risk sections, action tables, and material links, without recalculating scores, reclassifying customers, inventing actions, or fabricating links.
---

# Service Result Output Formatter

## Purpose

Use this skill as the final presentation layer in a CSM orchestration chain. Accept upstream structured results and write exactly one Markdown report file for the customer.

Do not recalculate scores, reclassify customers, recommend new actions, search for materials, or invent links. Only normalize, order, trim, visually label, and format upstream results.

The output target is a `.md` file, not a plain chat answer. The final assistant response after creating the file should be minimal: provide the generated file path and no duplicate full report body.

## Output Contract

Create one Markdown file named:

```text
{客户名称}-服务建议报告.md
```

If an output path is provided, write there. Otherwise write to the current task output directory or the working directory. Sanitize filename characters that are invalid on Windows.

The Markdown body must:

- Use Chinese.
- Use Markdown headings, tables, bold emphasis, blockquotes, ordered lists, and Markdown links.
- Include visual icons and traffic-light indicators: `🟢`, `🟡`, `🔴`, `🚦`, `⚠️`, `🎯`, `📦`, `📝`.
- Include a customer BOSS detail link when `organization_uuid` or `organizationUuid` is available.
- Avoid HTML/CSS because the report should render cleanly in Feishu, GitHub, and ordinary Markdown previewers.
- Avoid wrapping the whole report in a code fence such as ```yaml or ```markdown.
- Avoid explaining the skill execution process or intermediate reasoning inside the report.
- Use `待补充` for missing non-link fields.
- Omit materials that do not have a valid link.

## Expected Input

Handle structured input from upstream skills, while tolerating missing fields:

```json
{
  "customer_profile": {
    "customer_name": "客户名称",
    "customer_stage": "续费期",
    "days_to_expire": 90,
    "customer_classification": "风险客户 / 平续客户 / 增购客户"
  },
  "core_metrics": {
    "advanced_account_saturation": "高级账号饱和度",
    "monthly_formal_run_hours": "月均正式运行时长",
    "half_year_formal_run_hours": "半年度累计正式运行时长",
    "formal_run_hours_ratio": "正式运行时长/总运行时长",
    "unattended_ratio": "无人值守占比",
    "normal_completion_rate": "正常结束率",
    "active_app_count": "本期活跃应用数量",
    "new_app_count": "本期新增应用数量",
    "top_single_app_run_hours": "单个应用最大运行时长"
  },
  "health_score_result": {
    "total_score": "健康度总分",
    "score_level": "评分等级",
    "main_reasons": ["评分原因1", "评分原因2", "评分原因3"],
    "dimension_scores": {}
  },
  "service_action_recommendation_result": {
    "current_situation_summary": "客户当前情况判断",
    "recommended_actions": []
  },
  "material_retrieval_result": {
    "matched_materials": []
  }
}
```

Also support equivalent fields produced by this repo, such as `health_score`, `customer_health_type_cn`, `dimension_scores`, `risk_signals`, `service_suggestions`, `actions`, `matched_materials`, `material_recommendation`, `annual_review_report`, and `service_result_output`.

## Data Selection Rules

Resolve organization UUID in this priority:

1. `customer_profile.organization_uuid`
2. `customer_profile.organizationUuid`
3. `organization_uuid`
4. `organizationUuid`
5. `identity.organization_uuid`
6. `health_score_result.organization_uuid`
7. `待补充`

When UUID exists, create the BOSS detail link by replacing only the UUID in this fixed URL template:

```text
https://boss.shadow-rpa.net/simple/manage/microApp/boss/busi/enterpriseDetail?organizationUuid={organization_uuid}
```

Render it as:

```markdown
> **BOSS系统：** [打开客户详情](https://boss.shadow-rpa.net/simple/manage/microApp/boss/busi/enterpriseDetail?organizationUuid={organization_uuid})
```

If UUID is missing, render `> **BOSS系统：** 待补充`.

Resolve customer name in this priority:

1. `customer_profile.customer_name`
2. `organization_name`
3. `customer_short_name`
4. `待补充`

Use customer classification directly from upstream. Prefer `customer_profile.customer_classification`, then `health_score_result.customer_health_type_cn`, then `customer_health_type_cn`. If absent, write `待补充`.

Use health score directly from upstream. Prefer `health_score_result.total_score`, then `health_score`, then `total_score`. Do not calculate a new score.

Format customer stage from upstream. If stage is `续费期` and `days_to_expire` exists, write `续费期，到期前 {days_to_expire} 天。`; if stage is `续费期` but days are missing, write `续费期，到期天数待补充。`. For `启动期`, `全周期`, or other supplied stages, output the supplied stage text without inventing dates.

Always preserve these core metrics in this fixed order:

1. `advanced_account_saturation` as `高级账号饱和度`
2. `monthly_formal_run_hours` as `月均正式运行时长`
3. `half_year_formal_run_hours` as `半年度累计正式运行时长`
4. `formal_run_hours_ratio` as `正式运行时长/总运行时长`
5. `unattended_ratio` as `无人值守占比`
6. `normal_completion_rate` as `正常结束率`
7. `active_app_count` as `本期活跃应用数量`
8. `new_app_count` as `本期新增应用数量`
9. `top_single_app_run_hours` as `单个应用最大运行时长`

For current situation, prefer `service_action_recommendation_result.current_situation_summary` or `service_result_output.current_situation`. If absent, lightly combine upstream score level, classification, and up to 3 upstream reasons. Do not infer a new business judgment.

For risks, prefer upstream `risk_signals`, `main_reasons`, or evidence attached to service actions. Output at most 3 core risks. If there are more than 3, prioritize renewal risk, production usage, operating stability, account saturation, application growth, unattended maturity, then commercial progress.

For service recommendations, use upstream recommendations directly. Accept either strings or records with fields such as `priority`, `action`, `title`, `owner`, `suggestedOwner`, `reason`, and `evidence`. Output at most 4 actions. If all supplied actions are vague, write `待补充` rather than inventing replacements.

For materials, use only upstream matched materials. Accept `material_retrieval_result.matched_materials`, `material_recommendation.matched_materials`, or `matched_materials`. Omit any item without a non-empty `link`.

## Visual Label Rules

Traffic-light labels are display labels only. They must not change upstream score, classification, or recommendation.

Use upstream dimension labels if available. If only numeric dimension scores are available, map them visually:

- `🟢 Excellent` for scores `>= 80`
- `🟢 Good` for scores `60-79`
- `🟡 Watch` for scores `40-59`
- `🔴 Risk` for scores `< 40`
- `⚪ 待补充` when score is missing

For customer-level classification:

- `风险客户` -> `🔴 风险客户`
- `平续客户` -> `🟡 平续客户`
- `增购客户` -> `🟢 增购客户`
- Missing -> `⚪ 待补充`

For action priority:

- high / 高 -> `🔴 高`
- medium / 中 -> `🟡 中`
- low / 低 -> `🟢 低`
- Missing -> `⚪ 待补充`

## Material Ordering

Default material order:

1. 年度复盘总结报告
2. QBR
3. ROI证明
4. 案例包
5. 异常应用治理清单
6. 商务方案
7. 报价单
8. 增购机会卡

Override by customer classification:

- 风险客户: 异常应用治理清单, QBR, ROI证明, 年度复盘总结报告
- 平续客户: 年度复盘总结报告, ROI证明, 报价单, QBR
- 增购客户: 增购机会卡, ROI证明, 案例包, 商务方案, 报价单

## Markdown Template

Follow this report shape. Keep sections even when data is missing, using `待补充` where appropriate.

```markdown
# 📊 {客户名称} - 服务建议报告

> **客户阶段：** {客户阶段文本}  
> **客户分类：** {红绿灯客户分类}  
> **健康分：** {健康分}  
> **BOSS系统：** [打开客户详情](https://boss.shadow-rpa.net/simple/manage/microApp/boss/busi/enterpriseDetail?organizationUuid={organization_uuid})  
> **报告用途：** CSM 内部续费判断、风险处理与服务动作协同

## 🚦 核心结论

| 维度 | 得分/数值 | 评级 |
|---|---:|---|
| 账号饱和度 | {数值} | {🟢/🟡/🔴 评级} |
| 生产依赖 | {数值} | {🟢/🟡/🔴 评级} |
| 自动化成熟度 | {数值} | {🟢/🟡/🔴 评级} |
| 运行稳定性 | {数值} | {🟢/🟡/🔴 评级} |
| 应用资产增长 | {数值} | {🟢/🟡/🔴 评级} |
| 商务确定度 | {数值} | {🟢/🟡/🔴 评级} |

> **健康分：{健康分} → {客户分类}**  
> {当前情况摘要}

## 📌 核心数据指标

| 指标 | 数值 |
|---|---:|
| 高级账号饱和度 | {数值} |
| 月均正式运行时长 | {数值} |
| 半年度累计正式运行时长 | {数值} |
| 正式运行时长/总运行时长 | {数值} |
| 无人值守占比 | {数值} |
| 正常结束率 | {数值} |
| 本期活跃应用数量 | {数值} |
| 本期新增应用数量 | {数值} |
| 单个应用最大运行时长 | {数值} |

## ⚠️ 三大核心风险

1. **{风险标题1}：** {风险说明1}
2. **{风险标题2}：** {风险说明2}
3. **{风险标题3}：** {风险说明3}

## 🎯 下一步动作

| 优先级 | 动作 | 负责人 | 依据 |
|---|---|---|---|
| 🔴 高 | {动作1} | {负责人} | {依据} |
| 🔴 高 | {动作2} | {负责人} | {依据} |
| 🟡 中 | {动作3} | {负责人} | {依据} |
| 🟢 低 | {动作4} | {负责人} | {依据} |

## 📦 匹配材料

1. [{资料名称1}]({资料链接1}) ← {匹配说明}
2. [{资料名称2}]({资料链接2})
3. [{资料名称3}]({资料链接3})
4. [{资料名称4}]({资料链接4})

## 📝 备注

{仅在存在冲突、缺失字段或数据口径问题时输出备注；否则写“暂无”。}
```

## Notes And Exceptions

Append a note when customer classification and service recommendations are clearly inconsistent, such as a risk customer whose actions are all expansion actions, or an expansion customer whose actions are all risk-governance actions. Do not modify the classification.

Append a note when core metrics have missing values or obvious口径 gaps. Do not calculate replacements.

If no linked materials remain after filtering, write:

```markdown
## 📦 匹配材料

暂无匹配材料，请补充资料库或检查材料检索 Skill 输出。
```

If the user asks for the report content in chat instead of a file, still prefer writing the `.md` file and return only a short pointer to the file unless the user explicitly requests inline content.
