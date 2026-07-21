# 续费健康度评分 Skill

本目录实现 `renewal_health_score_v1.0`：基于上游 HTML 提取器和 Excel 提取器产出的结构化 JSON，为续费期客户输出健康度总分、六维评分、评分依据、风险信号、缺失字段、冲突字段、字段来源和置信度。

它只做评分与分类，不输出服务建议、运营动作或跟进方案。

## 运行

```powershell
cd skills\renewal-health-skill
python -m src.main --input data/sample_customers.json --output data/sample_output.json
```

输入可以是一条客户对象，也可以是客户对象数组。输出始终为 JSON。

## 关键文件

- `SKILL.md`: Skill 使用说明、边界、评分规则。
- `schemas/input_schema.json`: 输入 JSON Schema。
- `schemas/output_schema.json`: 输出 JSON Schema。
- `src/scorer.py`: 确定性评分逻辑。
- `tests/test_renewal_health_score.py`: 五类验收样例和冲突处理测试。

## 测试

```powershell
python -m pytest -q
```
