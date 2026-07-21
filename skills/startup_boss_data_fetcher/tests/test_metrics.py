import unittest

from skills.startup_boss_data_fetcher.metrics import calculate_derived_metrics


class TestMetrics(unittest.TestCase):
    def test_derived_metrics_calculation(self):
        raw = {
            "active_advanced_accounts": 8,
            "total_advanced_accounts": 10,
            "current_month_normal_run_count": 18,
            "current_month_total_run_count": 20,
            "normal_run_count": 90,
            "total_run_count": 100,
            "current_month_normal_duration": 30,
            "current_month_total_duration": 40,
            "half_year_normal_duration": 80,
            "half_year_total_duration": 100,
            "unattended_duration": 50,
            "total_run_duration": 100,
            "top_app_duration_in_period": 30,
            "last_15_days_avg_daily_duration": 2,
            "avg_daily_duration": 4,
            "current_month_new_apps": 1,
            "half_year_new_apps": 3,
            "active_apps_in_period": 5,
        }
        metrics = calculate_derived_metrics(raw)
        self.assertEqual(metrics["advanced_account_activation_rate"], 0.8)
        self.assertEqual(metrics["current_month_success_rate"], 0.9)
        self.assertEqual(metrics["overall_success_rate"], 0.9)
        self.assertEqual(metrics["current_month_normal_duration_rate"], 0.75)
        self.assertEqual(metrics["half_year_normal_duration_rate"], 0.8)
        self.assertEqual(metrics["unattended_duration_rate"], 0.5)
        self.assertEqual(metrics["top_app_concentration_rate"], 0.3)
        self.assertEqual(metrics["recent_duration_ratio"], 0.5)
        self.assertEqual(metrics["app_growth_signal"]["active_apps_in_period"], 5)


if __name__ == "__main__":
    unittest.main()
