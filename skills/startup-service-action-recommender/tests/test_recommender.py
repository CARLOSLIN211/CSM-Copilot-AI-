import unittest

from src.recommender import recommend_startup_service_actions


def sample_payload() -> dict:
    return {
        "customerProfile": {
            "organizationName": "XX科技有限公司",
            "signedDays": 45,
            "currentStage": "启动期",
        },
        "healthScoreResult": {
            "startupHealthScore": 68,
            "healthLevel": "合格",
            "diagnosisType": "浅运行/验证未转生产型",
            "scoreBreakdown": {
                "startupRateScore": 28,
                "penetrationScore": 15,
                "stabilityScore": 18,
            },
        },
        "operationData": {
            "totalAdvancedAccountCount": 10,
            "activatedAdvancedAccountCount": 6,
            "activeAdvancedAccountCount": 2,
            "monthlyFormalRunHours": 8,
            "last15DaysAvgRunHours": 0.8,
            "activeAppCount": 2,
            "deepAppCount": 0,
            "monthlyNewAppCount": 3,
        },
        "ticketData": {
            "openTicketCount": 4,
            "highPriorityTicketCount": 1,
            "mainIssueTypes": ["元素失效", "调度失败"],
        },
    }


class StartupServiceActionRecommenderTest(unittest.TestCase):
    def test_sample_context_prioritizes_production_conversion_and_ts(self) -> None:
        result = recommend_startup_service_actions(sample_payload())
        csm_codes = [item["actionCode"] for item in result["csmPriorityActions"]]
        ts_codes = [item["actionCode"] for item in result["tsSupportActions"]]

        self.assertEqual(result["serviceStrategy"]["priority"], "生产转化")
        self.assertIn("FOCUS_MINIMUM_CLOSED_LOOP", csm_codes)
        self.assertIn("DEFINE_ACCEPTANCE_CRITERIA", csm_codes)
        self.assertEqual(ts_codes[0], "TS_STABILITY_INTERVENTION")
        self.assertLessEqual(len(result["recommendedMaterials"]), 5)
        self.assertLessEqual(len(result["fifteenDayPlan"]), 3)

    def test_cold_start_with_no_formal_run_restarts_kickoff(self) -> None:
        payload = sample_payload()
        payload["customerProfile"]["signedDays"] = 35
        payload["healthScoreResult"]["startupHealthScore"] = 52
        payload["healthScoreResult"]["diagnosisType"] = "冷启动/低活跃预警型"
        payload["healthScoreResult"]["scoreBreakdown"]["startupRateScore"] = 12
        payload["operationData"]["monthlyFormalRunHours"] = 0
        payload["operationData"]["activatedAdvancedAccountCount"] = 1
        result = recommend_startup_service_actions(payload)

        self.assertEqual(result["serviceStrategy"]["priority"], "启动重建")
        self.assertEqual(result["csmPriorityActions"][0]["actionCode"], "RESTART_KICKOFF_MEETING")
        self.assertGreaterEqual(result["csmPriorityActions"][0]["actionPriorityScore"], 100)

    def test_benchmark_customer_outputs_value_and_expansion_actions(self) -> None:
        payload = sample_payload()
        payload["healthScoreResult"]["startupHealthScore"] = 92
        payload["healthScoreResult"]["diagnosisType"] = "标杆扩散型"
        payload["healthScoreResult"]["scoreBreakdown"].update(
            {"startupRateScore": 38, "penetrationScore": 32, "stabilityScore": 23}
        )
        payload["operationData"].update(
            {
                "activeAppCount": 5,
                "deepAppCount": 4,
                "topAppAccumulatedRunHours": 80,
                "last15DaysAvgRunHours": 8,
            }
        )
        payload["ticketData"] = {"openTicketCount": 0, "highPriorityTicketCount": 0}
        result = recommend_startup_service_actions(payload)
        csm_codes = [item["actionCode"] for item in result["csmPriorityActions"]]

        self.assertIn("STARTUP_VALUE_REVIEW", csm_codes)
        self.assertIn("CUSTOMER_CASE_STUDY", csm_codes)
        self.assertIn("CROSS_DEPARTMENT_EXPANSION", csm_codes)
        self.assertEqual(result["serviceStrategy"]["priority"], "标杆扩散")

    def test_accepts_startup_health_score_output_shape(self) -> None:
        payload = {
            "organization_name": "启动健康客户",
            "model_version": "startup-health-score-v3",
            "total_score": 100,
            "health_level": "健康",
            "module_scores": {
                "startup_rate": {"score": 40},
                "penetration": {"score": 35},
                "stability": {"score": 25},
            },
            "calculation_details": {
                "account_details": {
                    "total_advanced_accounts": 10,
                    "activated_advanced_accounts": 10,
                    "active_advanced_accounts": 8,
                },
                "app_details": {
                    "active_app_count": 2,
                    "app_value_details": [
                        {"monthly_formal_runtime_hours": 12, "is_effective_app": True},
                        {"monthly_formal_runtime_hours": 9, "is_effective_app": True},
                    ],
                },
                "stability_details": {"recent_15_days_avg_runtime_hours": 10},
            },
        }
        result = recommend_startup_service_actions(payload)

        self.assertEqual(result["customerName"], "启动健康客户")
        self.assertEqual(result["serviceStrategy"]["priority"], "标杆扩散")
        self.assertEqual(result["dataGap"], [])

    def test_missing_scores_are_recorded_as_data_gap(self) -> None:
        result = recommend_startup_service_actions({"customerProfile": {"organizationName": "缺数客户"}})
        gap_fields = {gap["field"] for gap in result["dataGap"]}

        self.assertIn("startupHealthScore", gap_fields)
        self.assertIn("startupRateScore", gap_fields)
        self.assertEqual(result["serviceStrategy"]["priority"], "待补充数据")


if __name__ == "__main__":
    unittest.main()
