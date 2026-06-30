from pathlib import Path
import os
import unittest

from automation_excel_report_extractor import extract_excel_report
from automation_excel_report_extractor.workbook_reader import read_workbook


SAMPLE = Path(os.environ["CSM_EXCEL_SAMPLE_PATH"]) if os.environ.get("CSM_EXCEL_SAMPLE_PATH") else None


@unittest.skipUnless(SAMPLE and SAMPLE.exists(), "set CSM_EXCEL_SAMPLE_PATH to run workbook integration tests")
class ExcelExtractorRenewalTest(unittest.TestCase):
    def test_recognizes_key_sheets(self) -> None:
        workbook = read_workbook(str(SAMPLE))
        for sheet in ("企业汇总数据", "企业月数据", "用户月数据", "运行明细数据", "应用TOP数据"):
            self.assertIn(sheet, workbook.sheet_names)
            self.assertTrue(workbook.headers[sheet])

    def test_extracts_renewal_fields_from_sample(self) -> None:
        result = extract_excel_report(str(SAMPLE), scenario="renewal")

        self.assertEqual(result["scenario"], "renewal")
        self.assertTrue(result["organization_name"])
        self.assertEqual(result["report_period"], {"start_date": "2026-05-01", "end_date": "2026-05-31"})
        self.assertEqual(result["total_advanced_account_count"], 16)
        self.assertEqual(result["active_advanced_account_count"], 16)
        self.assertEqual(result["active_basic_account_count"], 10)
        self.assertEqual(result["current_month_non_debug_duration_hours"], 354.7)
        self.assertEqual(result["normal_run_count"], 4168)
        self.assertEqual(result["total_run_count"], 6958)
        self.assertEqual(result["half_year_normal_duration_hours"], 2200.59)
        self.assertEqual(result["half_year_total_duration_hours"], 2761.09)
        self.assertIsNotNone(result["unattended_duration_hours"])
        self.assertEqual(result["current_month_new_app_count"], 51)
        self.assertEqual(result["half_year_new_app_count"], 449)
        self.assertEqual(result["current_active_app_count"], 147)
        self.assertIsNotNone(result["period_top_app_duration_hours"])
        self.assertIsNotNone(result["robot_resource_scheduling_score"])
        self.assertIsNone(result["csm_remark"])
        self.assertEqual(result["field_sources"]["csm_remark"], "missing")


if __name__ == "__main__":
    unittest.main()
