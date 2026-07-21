# 启动健康度评分

`startup-health-score` 用于对签约后 3 个月内的 RPA 客户做启动期健康度评分。输入为上游已经标准化的客户结构化数据，输出为可被后续启动期服务动作推荐、结果格式化或编排层消费的 JSON。

## Run

```powershell
python -m src.main --input data/sample_input.json --output data/sample_output.json
python -m pytest -q
```

## Scope

本 skill 只负责评分、分层、诊断依据、warnings 和 confidence。它不解析原始 HTML/Excel、不调用外部接口、不检索材料、不生成长篇报告，也不执行完整服务动作编排。
