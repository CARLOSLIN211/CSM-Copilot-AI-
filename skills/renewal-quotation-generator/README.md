# renewal-quotation-generator

根据上游商务方案 JSON 和 Excel 模板生成《影刀产品报价单》。

## 快速运行

```powershell
python main.py --input fixtures/sample_input.json
```

运行成功后，命令行会输出结构化 JSON，并在 `outputs/` 下生成 xlsx 报价单。

## 设计边界

- 只生成报价单。
- 不生成年度复盘报告。
- 不重新判断客户分类。
- 不制定或推导商务折扣策略。
- 所有价格、赠送、折扣和增购数量必须来自输入。

## 测试

```powershell
python -m unittest discover -s tests
```
