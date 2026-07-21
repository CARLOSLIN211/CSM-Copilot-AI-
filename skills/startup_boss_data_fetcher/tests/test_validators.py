import unittest

from skills.startup_boss_data_fetcher.schema import raw_fields_template
from skills.startup_boss_data_fetcher.validators import validate_data_quality


class TestValidators(unittest.TestCase):
    def test_missing_required_fields_are_identified(self):
        raw = raw_fields_template()
        quality = validate_data_quality(raw)
        self.assertIn("organization_uuid", quality["missing_required_fields"])
        self.assertIn("active_apps_in_period", quality["missing_required_fields"])

    def test_abnormal_fields_are_identified(self):
        raw = raw_fields_template()
        raw.update(
            {
                "rpa_stage": "续费期",
                "days_to_expire": None,
                "total_advanced_accounts": 10,
                "active_advanced_accounts": 20,
                "current_month_total_run_count": 5,
                "current_month_normal_run_count": 6,
                "total_run_count": 8,
                "normal_run_count": 9,
                "current_month_total_duration": 10,
                "current_month_normal_duration": 11,
                "half_year_total_duration": 20,
                "half_year_normal_duration": 21,
                "total_run_duration": 30,
                "unattended_duration": 31,
                "top_app_duration_in_period": 40,
                "active_basic_accounts": -1,
            }
        )
        quality = validate_data_quality(raw)
        fields = {item["field"] for item in quality["abnormal_fields"]}
        self.assertIn("active_advanced_accounts", fields)
        self.assertIn("current_month_normal_run_count", fields)
        self.assertIn("normal_run_count", fields)
        self.assertIn("current_month_normal_duration", fields)
        self.assertIn("half_year_normal_duration", fields)
        self.assertIn("unattended_duration", fields)
        self.assertIn("top_app_duration_in_period", fields)
        self.assertIn("active_basic_accounts", fields)
        self.assertIn("days_to_expire", fields)
        self.assertIn("rpa_stage", fields)


if __name__ == "__main__":
    unittest.main()
