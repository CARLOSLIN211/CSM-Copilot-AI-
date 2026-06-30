# 续费客户服务动作推荐 Skill

`renewal_service_action_recommender` 消费前置续费健康度打分 Skill 的结构化输出，按客户类型和规则表生成 CSM / TS / 销售可执行的服务动作建议。它不重新打分、不重新分类，也不替代最终商务判断。

## 输入字段

核心输入包括 `customer_name`、`customer_stage`、`days_to_expire`、`health_score`、`customer_type`、`score_basis`、`metrics`、`csm_inputs` 和 `material_template_config`。

百分比字段使用小数，例如 `0.86` 表示 `86%`。`customer_type` 必须来自前置打分 Skill，取值为 `风险客户`、`平续客户` 或 `增购客户`。

## 输出字段

输出为结构化 JSON，包含：

- `display_customer_type` 和 `service_mode`
- `core_metrics`
- `current_situation`
- `trigger_action_items`
- `service_suggestions`
- `materials_to_prepare`
- `risk_or_opportunity_notes`
- `data_gap`
- `next_step`

## 与前置打分 Skill 的关系

前置打分 Skill 负责生成健康分、客户类型、评分依据和核心指标。本 Skill 只消费这些结果，并根据规则表生成服务动作。不允许在本 Skill 中重新计算健康度分数。

## 规则匹配逻辑

规则维护在 `config/rules.json`：

- `risk_customer_rules` 对应 `风险客户`
- `flat_renewal_customer_rules` 对应 `平续客户`
- `expansion_customer_rules` 对应 `增购客户`

每条规则必须包含 `rule_id`、`customer_type`、`indicator_name`、`trigger_indicator`、`condition`、`customer_situation`、`recommended_action`、`owner`、`priority`、`materials`。

## trigger_action_items 与 service_suggestions

`trigger_action_items` 是规则明细层。每命中一条规则，就生成一条明细，并严格保留触发指标、实际值、客户当前情况和推荐动作的一一对应关系。

`service_suggestions` 是汇总执行层。它可以合并相似动作，但必须保留 `source_rule_ids` 和 `source_trigger_indicators`，确保每条建议都能反查来源。

## 维护规则表

新增规则时只修改 `config/rules.json`，不要把业务规则写进生成文本。条件表达式支持 `AND`、`OR`、`IN`、比较符、布尔值，以及 `metrics.xxx` / `csm_inputs.xxx` 字段引用。

## 资料模板链接

通过 `material_template_config` 传入模板链接。可以传规则中的材料名，也可以传通用键，例如 `QBR`、`ROI_PROOF`、`RENEWAL_PROCESS_CHECKLIST`、`EXPANSION_OPPORTUNITY_CARD`。链接为空时不会报错，输出空字符串。

## 数据缺失处理

如果规则依赖字段缺失，该规则不会命中，并在 `data_gap` 中记录缺失字段及影响。系统不会编造实际值或服务判断。

## 测试样例

测试覆盖：

- 风险客户命中低账号饱和度、低正式运行时长、低正常结束率。
- 平续客户输出 QBR、ROI、续费流程确认等建议，且不输出风险规则动作。
- 增购客户在存在明确扩张信号时进入 `增购推进`。
- 增购潜力客户在无明确扩张信号时进入 `增购孵化`。
- 缺失 `robot_resource_saturation` 和 `normal_end_rate` 时写入 `data_gap`。

运行测试：

```powershell
python -m unittest discover -s tests
```
