# Automation Excel Report Extractor

This skill extracts standardized JSON from Yingdao automation productivity Excel detail workbooks for renewal and onboarding customer-health workflows.

## Usage

```bash
python -m automation_excel_report_extractor.extractor --input sample.xlsx --scenario renewal --output output.json
python -m automation_excel_report_extractor.extractor --input sample.xlsx --scenario onboarding --output output.json --metadata metadata.json
```

```python
from automation_excel_report_extractor import extract_excel_report, compare_with_html_extract

result = extract_excel_report("sample.xlsx", scenario="renewal")
comparison = compare_with_html_extract(result, html_result)
```

## Applicable Reports

Use with Yingdao automation productivity report workbooks containing sheets such as `企业汇总数据`, `企业月数据`, `用户月数据`, `用户汇总数据`, `应用汇总数据`, `运行明细数据`, and `应用TOP数据`.

`数据大盘` is intentionally not a primary source because formulas can be stale or failed.

## Default Field Sources

Renewal fields:

- `organization_name`: `企业汇总数据.企业名称`
- `report_period`: `企业汇总数据.数据范围开始时间` and `企业汇总数据.数据范围结束时间`
- `total_advanced_account_count`: `企业汇总数据.高级账号数量`
- `active_advanced_account_count`: `企业月数据.本月高级账号活跃数`, fallback from `用户月数据`
- `active_basic_account_count`: `企业月数据.本月基础账号活跃数`, fallback from `用户月数据`
- `current_month_non_debug_duration_hours`: `企业汇总数据.区间正式运行时长（小时）`
- `normal_run_count`: `企业汇总数据.区间正式运行次数`
- `total_run_count`: `企业汇总数据.区间运行次数`
- `total_duration_hours`: `企业汇总数据.区间运行时长（小时）`
- `current_month_new_app_count`: `企业汇总数据.区间新增应用数量`
- `current_active_app_count`: `企业月数据.本月活跃应用数量`, fallback from `企业汇总数据.运行应用数量`
- `half_year_normal_duration_hours`: derived from recent 6 months of `企业月数据.本月正式运行时长（小时）`
- `half_year_total_duration_hours`: derived from recent 6 months of `企业月数据.本月运行时长（小时）`
- `half_year_new_app_count`: derived from recent 6 months of `企业月数据.本月新增应用数量`
- `unattended_duration_hours`: derived from `运行明细数据` where `运行方式 = 正式` and `启动方式 = 计划`
- `period_top_app_duration_hours`: derived from `应用TOP数据.前1月运行时长（小时）`
- `robot_resource_scheduling_score`: derived MVP score, not an Excel-native field

Onboarding fields:

- `activated_advanced_account_count`: derived from non-deleted advanced accounts in `用户汇总数据`
- `active_app_count`: `企业月数据.本月活跃应用数量`
- `deep_app_count`: derived from `应用汇总数据.区间正式运行时长（小时） >= 1`
- `total_app_count`: `企业汇总数据.总应用数量`
- `current_month_normal_run_count`: `企业汇总数据.区间正式运行次数`
- `current_month_total_run_count`: `企业汇总数据.区间运行次数`
- `current_month_normal_duration_hours`: `企业汇总数据.区间正式运行时长（小时）`
- `current_month_total_duration_hours`: `企业汇总数据.区间运行时长（小时）`
- `last_15_days_avg_duration_hours`: derived from recent 15 natural days in `运行明细数据`
- `daily_avg_duration_hours`: derived from report-period total duration divided by natural days

Metadata-only fields such as CSM owner, technical support, customer level, renewal amount, and CSM subjective risk are only filled from `metadata_override`; they are never inferred from runtime data.

## Derived Rules

Recent 6 months are calculated from the month of `report_period.end_date`, inclusive.

Unattended MVP definition:

```text
运行方式 = 正式 and 启动方式 = 计划
```

Deep app MVP definition:

```text
区间正式运行时长（小时） >= 1
```

Robot resource scheduling MVP score:

- Unattended duration ratio: 40 points
- Non-work-hour formal duration ratio: 25 points
- Active advanced account coverage: 20 points
- Abnormal run ratio reverse score: 15 points

The score is marked as `derived` and a warning is emitted.

## Cross Validation

```python
compare_with_html_extract(excel_result, html_result)
```

The comparison returns `pass`, `warning`, or `fail` with matched fields, mismatches, missing fields, and tolerance details. Small numeric differences are warnings rather than immediate failures.

## Known Limits

- Column names are matched by normalized Chinese headers from the current Yingdao workbook format.
- `数据大盘` is not used as a primary source.
- CSM and commercial fields require `metadata_override`.
- The robot scheduling score is an MVP heuristic and should be replaced if the business supplies an official score.
