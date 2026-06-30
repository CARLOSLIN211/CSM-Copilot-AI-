import unittest

from automation_excel_report_extractor import compare_with_html_extract


class CrossValidationTest(unittest.TestCase):
    def test_pass_when_results_match(self) -> None:
        payload = {
            "scenario": "renewal",
            "organization_name": "示例客户",
            "total_advanced_account_count": 16,
            "active_advanced_account_count": 16,
            "active_basic_account_count": 10,
            "current_month_non_debug_duration_hours": 354.7,
            "normal_run_count": 4168,
            "total_run_count": 6958,
            "total_duration_hours": 506.97,
            "current_month_new_app_count": 51,
            "current_active_app_count": 147,
            "period_top_app_duration_hours": 100.0,
        }
        result = compare_with_html_extract(payload, dict(payload))
        self.assertEqual(result["status"], "pass")

    def test_warning_when_numeric_difference_is_small(self) -> None:
        excel = {
            "scenario": "renewal",
            "organization_name": "A",
            "total_advanced_account_count": 16,
            "active_advanced_account_count": 16,
            "active_basic_account_count": 10,
            "current_month_non_debug_duration_hours": 354.7,
            "normal_run_count": 4168,
            "total_run_count": 6958,
            "total_duration_hours": 506.97,
            "current_month_new_app_count": 51,
            "current_active_app_count": 147,
            "period_top_app_duration_hours": 100.0,
        }
        html = dict(excel)
        html["current_month_non_debug_duration_hours"] = 355.3
        result = compare_with_html_extract(excel, html)
        self.assertEqual(result["status"], "warning")
        self.assertEqual(result["mismatched_fields"][0]["severity"], "low")

    def test_fail_when_large_mismatch_or_missing(self) -> None:
        excel = {
            "scenario": "renewal",
            "organization_name": "A",
            "total_advanced_account_count": 16,
            "active_advanced_account_count": 16,
            "active_basic_account_count": 10,
            "current_month_non_debug_duration_hours": 354.7,
            "normal_run_count": 4168,
            "total_run_count": 6958,
            "total_duration_hours": 506.97,
            "current_month_new_app_count": 51,
            "current_active_app_count": 147,
            "period_top_app_duration_hours": 100.0,
        }
        html = dict(excel)
        html["total_run_count"] = 8000
        del html["current_active_app_count"]
        result = compare_with_html_extract(excel, html)
        self.assertEqual(result["status"], "fail")
        self.assertIn("current_active_app_count", result["missing_in_html"])
        self.assertTrue(any(item["field"] == "total_run_count" for item in result["mismatched_fields"]))

    def test_tracks_missing_in_excel(self) -> None:
        excel = {
            "scenario": "renewal",
            "organization_name": "A",
            "total_advanced_account_count": 16,
            "active_advanced_account_count": None,
        }
        html = {
            "scenario": "renewal",
            "organization_name": "A",
            "total_advanced_account_count": 16,
            "active_advanced_account_count": 16,
            "active_basic_account_count": 10,
            "current_month_non_debug_duration_hours": 354.7,
            "normal_run_count": 4168,
            "total_run_count": 6958,
            "total_duration_hours": 506.97,
            "current_month_new_app_count": 51,
            "current_active_app_count": 147,
            "period_top_app_duration_hours": 100.0,
        }
        result = compare_with_html_extract(excel, html)
        self.assertIn("active_advanced_account_count", result["missing_in_excel"])


if __name__ == "__main__":
    unittest.main()
