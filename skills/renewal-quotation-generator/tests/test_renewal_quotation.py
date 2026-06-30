from __future__ import annotations

import json
import tempfile
import unittest
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
import sys

from openpyxl import load_workbook

SKILL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_DIR))

from main import generate_quotation
from schema import validate_and_normalize


def load_workbook_closed_path(path: Path):
    with path.open("rb") as workbook_file:
        return load_workbook(workbook_file)


def close_workbook(workbook) -> None:
    archive = getattr(workbook, "_archive", None)
    if archive:
        archive.close()
    workbook.close()


class RenewalQuotationGeneratorTest(unittest.TestCase):
    def load_sample(self) -> dict:
        return json.loads((SKILL_DIR / "fixtures" / "sample_input.json").read_text(encoding="utf-8"))

    def test_sample_generates_workbook_and_summary(self) -> None:
        payload = self.load_sample()
        with tempfile.TemporaryDirectory() as tmpdir:
            payload["output_dir"] = tmpdir
            result = generate_quotation(payload)

            self.assertTrue(result["success"], result)
            self.assertEqual(result["quotation_summary"]["total_amount"], 108800.0)
            self.assertEqual(result["quotation_summary"]["line_item_count"], 3)
            self.assertTrue(any("手动覆盖金额" in warning for warning in result["warnings"]))

            output_path = Path(result["output_files"][0]["path"])
            self.assertTrue(output_path.exists())
            workbook = load_workbook_closed_path(output_path)
            try:
                ws = workbook["合同报价单"]
                self.assertEqual(ws["C3"].value, "影刀产品报价单")
                self.assertEqual(ws["F8"].value, "公司：广州芒可生物科技有限公司")
                self.assertEqual(ws["H15"].value, "0.00元")
                self.assertEqual(ws["I19"].value, "108800.00元")
                self.assertIn("草案", ws["C19"].value)
                self.assertIn("商务确认", ws["C19"].value)
            finally:
                close_workbook(workbook)

    def test_missing_company_name_blocks_generation(self) -> None:
        payload = self.load_sample()
        payload["customer_info"]["company_name"] = ""
        result = generate_quotation(payload)

        self.assertFalse(result["success"])
        self.assertIn("customer_info.company_name", result["missing_fields"])
        self.assertEqual(result["output_files"], [])

    def test_non_gift_missing_price_or_quantity_is_reported(self) -> None:
        payload = self.load_sample()
        del payload["line_items"][0]["quantity"]
        result = generate_quotation(payload)

        self.assertFalse(result["success"])
        self.assertIn("line_items[0].quantity", result["missing_fields"])

    def test_gift_amount_forced_to_zero_and_remark_marked(self) -> None:
        payload = self.load_sample()
        payload["line_items"][2]["remark"] = "商务方案支持"
        normalized, missing_fields, warnings, total = validate_and_normalize(payload)

        self.assertEqual(missing_fields, [])
        self.assertEqual(normalized["line_items"][2]["amount"], Decimal("0"))
        self.assertIn("赠送", normalized["line_items"][2]["remark"])
        self.assertTrue(any("remark" in warning for warning in warnings))
        self.assertEqual(total, Decimal("108800"))

    def test_extra_line_items_insert_rows_without_losing_total(self) -> None:
        payload = self.load_sample()
        base_item = deepcopy(payload["line_items"][1])
        payload["line_items"] = []
        for index in range(8):
            item = deepcopy(base_item)
            item["item_no"] = index + 1
            item["unit_price"] = 100
            item["quantity"] = 1
            item["amount_override"] = None
            item["remark"] = f"增购第{index + 1}项"
            payload["line_items"].append(item)

        with tempfile.TemporaryDirectory() as tmpdir:
            payload["output_dir"] = tmpdir
            result = generate_quotation(payload)

            self.assertTrue(result["success"], result)
            output_path = Path(result["output_files"][0]["path"])
            workbook = load_workbook_closed_path(output_path)
            try:
                ws = workbook["合同报价单"]
                self.assertEqual(ws["C21"].value, " 说明： \n1. 本次报价有效期截止至2026年7月31日，逾期请复询；\n2. 价格为含税报价；\n3. 报价请勿外传；\n4. 本报价为草案，需经商务确认后对外发送。")
                self.assertEqual(ws["I21"].value, "800.00元")
            finally:
                close_workbook(workbook)


if __name__ == "__main__":
    unittest.main()
