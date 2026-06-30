# automation_productivity_report_extractor

从影刀自动化生产力报告 HTML 中提取客户运行、应用资产、账号活跃、运行时长、运行次数、TOP 应用和资源调度字段，输出固定 JSON schema。结果同时包含底层标准字段、`startup_phase`、`renewal_phase`、`startup_phase_zh`、`renewal_phase_zh` 和 `field_labels_zh`。

## Python 用法

```python
from automation_productivity_report_extractor import extract_report_from_file

result = extract_report_from_file(
    "自动化生产力报告.html",
    metadata_override={
        "organization_uuid": "crm-org-001",
        "owner_csm": "张三",
        "days_to_expire": 45
    },
)
```

## CLI 用法

```bash
python -m automation_productivity_report_extractor.extractor \
  --input sample.html \
  --output output.json \
  --metadata metadata.json
```

`metadata.json` 可选，用于补充 BOSS / CRM / 工单系统 / CSM 手工判断字段。

## 字段来源

优先从 HTML 提取：`organization_name`、`report_period`、运行时长卡片、应用数量卡片、月度运行趋势、运行次数趋势、`detailPieData`、`ganttData`、`boxData`、`period_top_chart`。

通常需要 `metadata_override`：`organization_uuid`、`customer_level`、`owner_csm`、`technical_support`、`rpa_renewal_stage`、`contract_start_date`、`days_to_expire`、`renewal_amount`、`active_basic_account_count`、客户旅程、CSM 主观风险和备注。

衍生字段：近半年运行时长、TOP 应用总时长、高级账号估算、活跃执行账号数、资源调度评分等。所有衍生字段会在 `field_sources` 中标为 `derived`，并尽量在 `warnings` 中说明口径。

缺失字段会返回 `null`，不会抛出异常中断整体提取。

## 阶段字段

启动期字段输出在 `startup_phase`，中文键版本输出在 `startup_phase_zh`，覆盖组织信息、账号、应用、运行次数、运行时长、近 15 日日均、日均运行和 CSM 主观字段。

续费期字段输出在 `renewal_phase`，中文键版本输出在 `renewal_phase_zh`，覆盖组织信息、账号、当月/半年运行、无人值守、应用新增、TOP 应用、资源调度、客户旅程和 CSM 主观字段。
