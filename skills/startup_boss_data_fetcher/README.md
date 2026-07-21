# 启动期 BOSS 数据抓取 Skill

## 1. Skill 作用

`startup-boss-data-fetcher` 面向「RPA 启动期 CSM Copilot Agent」，用于通过 BOSS API 拉取启动期客户分析所需数据，并统一输出为标准 JSON。

本 Skill 负责：

- 调用 BOSS 接口；
- 获取客户基础信息、账号使用数据、RPA 运行数据、应用资产数据、机器人资源调度数据和客户旅程数据；
- 做字段标准化、基础清洗和基础派生指标计算；
- 标记缺失字段、异常字段和接口调用异常；
- 输出后续启动期健康度评分 Skill 可直接消费的结构化 JSON。

本 Skill 不负责：

- 不做启动期健康度评分；
- 不判断客户是否健康、风险、停滞或启动成功；
- 不输出服务建议；
- 不生成客户报告、材料或服务动作推荐。

## 2. Skill 输入参数

统一入口函数：

```python
from skills.startup_boss_data_fetcher import fetch_startup_boss_data

result = fetch_startup_boss_data(
    organization_uuid="org-uuid",
    organization_name=None,
    customer_short_name=None,
    start_date="2026-06-01",
    end_date="2026-06-30",
    stage="startup",
)
```

客户识别优先级：

```text
organization_uuid > organization_name > customer_short_name
```

如果三个客户识别参数均为空，返回 `MISSING_CUSTOMER_IDENTIFIER`。

时间周期规则：

- `end_date` 缺省为当前日期；
- `start_date` 缺省为当前日期往前 30 天；
- 近 15 日运行数据由 Skill 内部计算；
- 近 180 日半年累计数据由 Skill 内部计算；
- 当月数据按自然月口径由 Skill 内部计算。

## 3. BOSS API 环境变量配置

不得在代码中硬编码 token、账号、密码或密钥。运行前需要配置：

```text
BOSS_API_BASE_URL=https://boss.example.com
BOSS_API_TOKEN=your-token
BOSS_API_TIMEOUT=10
BOSS_API_RETRY_COUNT=2
```

缺少 `BOSS_API_BASE_URL` 或 `BOSS_API_TOKEN` 时返回 `BOSS_AUTH_ERROR`。

## 4. 需要调用的 BOSS 数据模块

端点在 `config.py` 中集中配置，可按真实 BOSS 路径替换：

```python
BOSS_API_ENDPOINTS = {
    "customer_profile": "/api/customer/profile",
    "account_usage": "/api/rpa/account-usage",
    "rpa_runtime_metrics": "/api/rpa/runtime-metrics",
    "application_metrics": "/api/rpa/application-metrics",
    "robot_resource_score": "/api/rpa/robot-resource-score",
    "customer_journey": "/api/customer/journey",
}
```

模块说明：

1. `customer_profile`：客户基础信息，核心模块，失败时整体返回结构化错误。
2. `account_usage`：高级账号与基础账号使用情况。
3. `rpa_runtime_metrics`：运行次数、运行时长、当月、近 15 日和半年累计数据。
4. `application_metrics`：当月新增应用、半年新增应用、本期活跃应用和 TOP 应用时长。
5. `robot_resource_score`：机器人资源调度评分；若 BOSS 暂未提供可返回 `null` 并进入可选缺失字段。
6. `customer_journey`：本周期客户旅程数量与核心摘要内容。

## 5. 标准输出字段

标准输出顶层结构：

```json
{
  "skill_name": "startup-boss-data-fetcher",
  "skill_version": "1.0.0",
  "stage": "startup",
  "query_context": {},
  "api_call_summary": {},
  "customer": {
    "raw_fields": {},
    "derived_metrics": {},
    "data_quality": {},
    "source_trace": {}
  }
}
```

`raw_fields` 使用英文 key，包括客户基础信息、账号使用、运行数据、应用资产、机器人调度和客户旅程字段。详见 `schema.py` 中的 `RAW_FIELD_DEFAULTS`。

## 6. 派生指标说明

本 Skill 只计算派生指标，不判断指标好坏：

- `advanced_account_activation_rate = active_advanced_accounts / total_advanced_accounts`
- `current_month_success_rate = current_month_normal_run_count / current_month_total_run_count`
- `overall_success_rate = normal_run_count / total_run_count`
- `current_month_normal_duration_rate = current_month_normal_duration / current_month_total_duration`
- `half_year_normal_duration_rate = half_year_normal_duration / half_year_total_duration`
- `unattended_duration_rate = unattended_duration / total_run_duration`
- `top_app_concentration_rate = top_app_duration_in_period / total_run_duration`
- `recent_duration_ratio = last_15_days_avg_daily_duration / avg_daily_duration`
- `app_growth_signal`：透传当月新增应用、半年新增应用和本期活跃应用数量。

## 7. 错误码说明

支持错误码：

```text
MISSING_CUSTOMER_IDENTIFIER
CUSTOMER_NOT_FOUND
MULTIPLE_CUSTOMERS_MATCHED
BOSS_AUTH_ERROR
BOSS_API_TIMEOUT
BOSS_API_ERROR
BOSS_RESPONSE_SCHEMA_ERROR
BOSS_EMPTY_RESPONSE
NORMALIZATION_ERROR
SCHEMA_VALIDATION_ERROR
```

错误输出格式：

```json
{
  "skill_name": "startup-boss-data-fetcher",
  "skill_version": "1.0.0",
  "stage": "startup",
  "error": {
    "code": "CUSTOMER_NOT_FOUND",
    "message": "Customer not found from BOSS by given identifier.",
    "details": {}
  }
}
```

## 8. 部分成功策略

- `customer_profile` 是核心模块，失败时整体失败。
- `account_usage`、`rpa_runtime_metrics`、`application_metrics`、`robot_resource_score`、`customer_journey` 任一模块失败时：
  - 在 `api_call_summary.failed_modules` 中记录失败模块、错误码和错误消息；
  - 对应字段置为 `null`；
  - 在 `data_quality.warnings` 中追加警告；
  - `api_call_summary.partial_success` 置为 `true`。

## 9. 如何运行测试

测试使用 mock BOSS API 响应，不会真实请求线上接口。

在工作区根目录运行：

```bash
python -m unittest discover -s skills/startup_boss_data_fetcher/tests
```

## 10. 与启动期健康度评分 Skill 的边界

本 Skill 是数据抓取与标准化层，输出作为启动期健康度评分 Skill 的标准输入。健康度评分、风险判断、启动成功判断、服务建议和服务动作推荐应由后续专门 Skill 实现，不应加入本 Skill。
