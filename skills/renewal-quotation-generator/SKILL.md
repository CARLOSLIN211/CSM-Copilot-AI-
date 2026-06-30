---
name: renewal-quotation-generator
description: Generate a styled Excel renewal quotation from upstream commercial-plan JSON and a provided Yingdao quotation template. Use when Codex needs to create an xlsx "影刀产品报价单" after renewal health scoring and service recommendation are complete, using customer info, account manager info, renewal/upsell/gift/discount/service line items, and an existing Excel template without recalculating customer category or inventing discount strategy.
---

# Renewal Quotation Generator

Use this skill only to generate renewal quotation workbooks. Do not create annual review reports, recalculate renewal health scores, change customer classification, create discount prices, or decide commercial strategy.

## Run

From this directory:

```powershell
python main.py --input fixtures/sample_input.json
```

The CLI prints the required structured JSON result. If `output_dir` is blank, generated files are written to `outputs/`.

## Input Contract

Accept the upstream JSON shape documented in `fixtures/sample_input.json`:

- `customer_info`: customer name, short name, company, contact, phone, address.
- `account_manager_info`: name, title, phone.
- `quotation_info`: title, dates, tax flag, currency, quote number, contract period, remark.
- `commercial_context`: upstream customer category, amounts, account counts, summary, approval status.
- `line_items`: renewal, upsell, gift, discount, service, or other rows.
- `template_path`: optional path to the xlsx template. Defaults to `templates/quotation_template.xlsx`.
- `output_dir`: optional output folder.

`company_name` and at least one `line_items` row are blocking requirements.

## Pricing Rules

Use only values from the input:

1. Default line amount is `unit_price * quantity`.
2. If `amount_override` is not null, use it and add a warning that manual amount override exists.
3. If `item_type` is `gift`, force amount to `0`; the remark must contain `赠送` or `商务确认`.
4. For non-gift rows, `unit_price` and `quantity` are required. Missing values must be returned in `missing_fields`; do not generate a formal workbook.
5. Reject negative `unit_price`, `quantity`, `amount`, or `amount_override`.
6. Total amount is the sum of validated line amounts.
7. Display monetary cells as `xxxx.xx元` while preserving template style.

## Workbook Rules

Always copy and fill an existing xlsx template; never convert to CSV or rebuild a workbook from scratch. Preserve styles, merged cells, row heights, borders, fonts, fills, dropdowns, and page layout as far as openpyxl supports.

Fill these template areas:

- Title: `quotation_info.quotation_title`, default `影刀产品报价单`.
- Account manager: name, title, phone.
- Customer: company, contact, phone.
- Company address: `customer_info.company_address`, default `待补充`.
- Product detail rows: item number, product name, unit price, quantity, unit, amount, remark.
- Notes: valid-until text, tax note, no external sharing note, and draft/business confirmation note when approval status is not `approved`.
- Total: calculated total amount.

When line items exceed the default detail rows, insert rows before the notes section and copy the previous detail row style.

## Output Contract

Return JSON with:

- `skill_name`: `renewal-quotation-generator`
- `success`: boolean
- `customer_name`
- `output_files`: quotation xlsx path and display name on success
- `quotation_summary`: total amount, currency, line item count, valid-until, approval status
- `missing_fields`
- `warnings`

Generated file name format:

```text
{customer_short_name或customer_name}_续费报价单_{YYYYMMDD}.xlsx
```

## Implementation Map

- `main.py`: CLI entry point and workbook generation.
- `schema.py`: validation and line-item normalization.
- `templates/quotation_template.xlsx`: source quotation workbook.
- `fixtures/sample_input.json`: runnable sample input.
- `fixtures/expected_output.xlsx`: sample generated workbook.
- `tests/test_renewal_quotation.py`: validation and workbook tests.

Run tests before handoff:

```powershell
python -m unittest discover -s tests
```
