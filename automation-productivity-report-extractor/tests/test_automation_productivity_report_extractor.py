from pathlib import Path
import unittest

from automation_productivity_report_extractor import extract_report_from_file


class AutomationProductivityReportExtractorTest(unittest.TestCase):
    def test_extracts_startup_and_renewal_phase_fields(self) -> None:
        report = Path(__file__).parent / "fixtures" / "report_minimal.html"

        result = extract_report_from_file(
            str(report),
            {
                "organization_uuid": "org-001",
                "customer_level": "五星",
                "activated_advanced_account_count": 4,
                "csm_remark": "重点跟进",
            },
        )

        self.assertEqual(result["organization_name"], "星云科技有限公司")
        self.assertEqual(result["report_period"], {"start_date": "2026-05-01", "end_date": "2026-05-31"})
        self.assertEqual(result["total_advanced_account_count"], 5)
        self.assertEqual(result["current_month_normal_duration_hours"], 100.5)
        self.assertEqual(result["current_month_non_debug_duration_hours"], 100.5)
        self.assertEqual(result["total_duration_hours"], 120.5)
        self.assertEqual(result["normal_run_count"], 7)
        self.assertEqual(result["total_run_count"], 15)
        self.assertEqual(result["unattended_duration_hours"], 95)
        self.assertEqual(result["period_top_app_duration_hours"], 30)
        self.assertEqual(result["startup_phase"]["activated_advanced_account_count"], 4)
        self.assertEqual(result["startup_phase"]["active_app_count"], 12)
        self.assertEqual(result["startup_phase"]["current_month_total_run_count"], 15)
        self.assertEqual(result["renewal_phase"]["current_month_new_app_count"], 3)
        self.assertEqual(result["field_labels_zh"]["startup_phase"]["active_app_count"], "活跃应用数量")
        self.assertEqual(result["field_labels_zh"]["renewal_phase"]["period_top_app_duration_hours"], "周期内TOP应用累计时长")
        self.assertEqual(result["phase_field_sources"]["startup_phase"]["organization_uuid"], "metadata_override")


if __name__ == "__main__":
    unittest.main()
