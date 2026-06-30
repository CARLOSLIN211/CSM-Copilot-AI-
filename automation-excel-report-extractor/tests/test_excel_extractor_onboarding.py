from pathlib import Path
import os
import unittest

from automation_excel_report_extractor import extract_excel_report


SAMPLE = Path(os.environ["CSM_EXCEL_SAMPLE_PATH"]) if os.environ.get("CSM_EXCEL_SAMPLE_PATH") else None


@unittest.skipUnless(SAMPLE and SAMPLE.exists(), "set CSM_EXCEL_SAMPLE_PATH to run workbook integration tests")
class ExcelExtractorOnboardingTest(unittest.TestCase):
    def test_extracts_onboarding_fields_and_metadata(self) -> None:
        result = extract_excel_report(
            str(SAMPLE),
            scenario="onboarding",
            metadata_override={
                "owner_csm": "张三",
                "technical_support": "李四",
                "customer_level": "五星",
                "csm_remark": "启动期重点观察",
            },
        )

        self.assertEqual(result["scenario"], "onboarding")
        self.assertEqual(result["total_advanced_account_count"], 16)
        self.assertIsNotNone(result["activated_advanced_account_count"])
        self.assertEqual(result["active_advanced_account_count"], 16)
        self.assertEqual(result["active_basic_account_count"], 10)
        self.assertEqual(result["active_app_count"], 147)
        self.assertIsNotNone(result["deep_app_count"])
        self.assertEqual(result["total_app_count"], 436)
        self.assertEqual(result["current_month_normal_run_count"], 4168)
        self.assertEqual(result["current_month_total_run_count"], 6958)
        self.assertEqual(result["current_month_normal_duration_hours"], 354.7)
        self.assertEqual(result["current_month_total_duration_hours"], 506.97)
        self.assertIsNotNone(result["last_15_days_avg_duration_hours"])
        self.assertEqual(result["daily_avg_duration_hours"], 16.3539)
        self.assertEqual(result["owner_csm"], "张三")
        self.assertEqual(result["technical_support"], "李四")
        self.assertEqual(result["customer_level"], "五星")
        self.assertEqual(result["csm_remark"], "启动期重点观察")
        self.assertEqual(result["field_sources"]["owner_csm"], "metadata_override")


if __name__ == "__main__":
    unittest.main()
