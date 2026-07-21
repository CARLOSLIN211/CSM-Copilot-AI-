import unittest
from unittest.mock import patch

from skills.startup_boss_data_fetcher.client import BossAPIError
from skills.startup_boss_data_fetcher.fetcher import fetch_startup_boss_data
from skills.startup_boss_data_fetcher.schema import (
    RAW_FIELD_DEFAULTS,
    validate_output_structure,
)


class MockBossClient:
    def __init__(self, failures=None, profile_records=None):
        self.failures = failures or {}
        self.profile_records = profile_records
        self.calls = []

    def get(self, module, params=None):
        self.calls.append((module, params or {}))
        if module in self.failures:
            raise self.failures[module]
        if module == "customer_profile":
            if self.profile_records is not None:
                return {"data": self.profile_records}
            return {"data": [self.profile(params)]}
        if module == "account_usage":
            return {
                "data": {
                    "total_advanced_accounts": 10,
                    "active_advanced_accounts": 8,
                    "active_basic_accounts": 6,
                }
            }
        if module == "rpa_runtime_metrics":
            window = (params or {}).get("window")
            if window == "current_month":
                return {
                    "data": {
                        "current_month_non_debug_duration": "10小时",
                        "normal_run_count": 18,
                        "total_run_count": 20,
                        "normal_duration": 30,
                        "total_duration": 40,
                    }
                }
            if window == "half_year":
                return {"data": {"normal_duration": 80, "total_duration": 100}}
            if window == "last_15_days":
                return {"data": {"total_run_duration": 30}}
            return {
                "data": {
                    "normal_run_count": 90,
                    "total_run_count": 100,
                    "unattended_duration": 50,
                    "total_run_duration": 100,
                }
            }
        if module == "application_metrics":
            window = (params or {}).get("window")
            if window == "current_month":
                return {"data": {"current_month_new_apps": 1}}
            if window == "half_year":
                return {"data": {"half_year_new_apps": 3}}
            return {
                "data": [
                    {"app_uuid": "app-1", "duration": 20},
                    {"app_uuid": "app-2", "duration": 30},
                ]
            }
        if module == "robot_resource_score":
            return {"data": {"score": 88}}
        if module == "customer_journey":
            return {
                "data": [{"summary": "完成启动会"}, {"summary": "完成首个流程上线"}]
            }
        return {"data": {}}

    def profile(self, params):
        name = params.get("organization_name") or "示例组织"
        short = params.get("customer_short_name") or "示例"
        return {
            "organization_uuid": params.get("organization_uuid") or "org-001",
            "organization_name": name,
            "customer_short_name": short,
            "customer_star_level": "A",
            "customer_success": "CSM 张三",
            "technical_support": "TS 李四",
            "rpa_stage": "启动期",
            "contract_start_date": "2026/01/01",
            "days_to_expire": "120",
            "renewal_amount": "10.5万",
        }


def run_with_mock(client, **kwargs):
    with patch(
        "skills.startup_boss_data_fetcher.fetcher.BossAPIClient", return_value=client
    ):
        return fetch_startup_boss_data(
            start_date="2026-06-01", end_date="2026-06-30", **kwargs
        )


class TestFetcher(unittest.TestCase):
    def test_success_by_organization_uuid(self):
        output = run_with_mock(MockBossClient(), organization_uuid="org-001")
        self.assertEqual(output["skill_name"], "startup-boss-data-fetcher")
        self.assertFalse(output["api_call_summary"]["partial_success"])
        raw = output["customer"]["raw_fields"]
        self.assertEqual(raw["organization_uuid"], "org-001")
        self.assertEqual(raw["renewal_amount"], 105000.0)
        self.assertEqual(raw["current_month_non_debug_duration"], 10.0)
        self.assertEqual(raw["current_month_total_run_count"], 20)
        self.assertEqual(raw["active_apps_in_period"], 2)
        self.assertIn("完成启动会", raw["customer_journey_content_in_period"])
        self.assertEqual(
            output["customer"]["derived_metrics"]["advanced_account_activation_rate"],
            0.8,
        )
        self.assertEqual(validate_output_structure(output), [])

    def test_success_by_organization_name(self):
        output = run_with_mock(MockBossClient(), organization_name="某组织")
        self.assertEqual(
            output["query_context"]["resolved_identifier_type"], "organization_name"
        )
        self.assertEqual(
            output["customer"]["raw_fields"]["organization_name"], "某组织"
        )

    def test_success_by_customer_short_name(self):
        output = run_with_mock(MockBossClient(), customer_short_name="某简称")
        self.assertEqual(
            output["query_context"]["resolved_identifier_type"], "customer_short_name"
        )
        self.assertEqual(
            output["customer"]["raw_fields"]["customer_short_name"], "某简称"
        )

    def test_missing_customer_identifier(self):
        output = fetch_startup_boss_data()
        self.assertEqual(output["error"]["code"], "MISSING_CUSTOMER_IDENTIFIER")

    def test_customer_not_found(self):
        output = run_with_mock(
            MockBossClient(profile_records=[]), organization_name="不存在"
        )
        self.assertEqual(output["error"]["code"], "CUSTOMER_NOT_FOUND")

    def test_multiple_customers_matched(self):
        output = run_with_mock(
            MockBossClient(
                profile_records=[{"organization_uuid": "1"}, {"organization_uuid": "2"}]
            ),
            customer_short_name="重复简称",
        )
        self.assertEqual(output["error"]["code"], "MULTIPLE_CUSTOMERS_MATCHED")

    def test_boss_auth_error(self):
        client = MockBossClient(
            failures={
                "customer_profile": BossAPIError("BOSS_AUTH_ERROR", "auth failed")
            }
        )
        output = run_with_mock(client, organization_uuid="org-001")
        self.assertEqual(output["error"]["code"], "BOSS_AUTH_ERROR")

    def test_boss_timeout_on_profile_fails_whole_skill(self):
        client = MockBossClient(
            failures={"customer_profile": BossAPIError("BOSS_API_TIMEOUT", "timeout")}
        )
        output = run_with_mock(client, organization_uuid="org-001")
        self.assertEqual(output["error"]["code"], "BOSS_API_TIMEOUT")

    def assert_partial_failure(self, module):
        client = MockBossClient(
            failures={module: BossAPIError("BOSS_API_TIMEOUT", f"{module} timeout")}
        )
        output = run_with_mock(client, organization_uuid="org-001")
        self.assertTrue(output["api_call_summary"]["partial_success"])
        self.assertIn(
            module,
            {item["module"] for item in output["api_call_summary"]["failed_modules"]},
        )
        for field in RAW_FIELD_DEFAULTS:
            if module in {
                "account_usage",
                "rpa_runtime_metrics",
                "application_metrics",
                "robot_resource_score",
                "customer_journey",
            }:
                continue
        self.assertGreaterEqual(len(output["customer"]["data_quality"]["warnings"]), 1)

    def test_account_usage_failure_is_partial_success(self):
        self.assert_partial_failure("account_usage")

    def test_runtime_failure_is_partial_success(self):
        self.assert_partial_failure("rpa_runtime_metrics")

    def test_application_failure_is_partial_success(self):
        self.assert_partial_failure("application_metrics")

    def test_robot_resource_failure_is_partial_success(self):
        self.assert_partial_failure("robot_resource_score")

    def test_customer_journey_failure_is_partial_success(self):
        self.assert_partial_failure("customer_journey")


if __name__ == "__main__":
    unittest.main()
