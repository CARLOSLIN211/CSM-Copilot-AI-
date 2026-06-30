import unittest

from src.recommender import recommend_service_actions


def base_payload() -> dict:
    return {
        "customer_name": "测试客户",
        "customer_stage": "续费期",
        "days_to_expire": 45,
        "health_score": 72,
        "customer_type": "平续客户",
        "score_basis": [],
        "metrics": {
            "advanced_account_saturation": 0.86,
            "monthly_formal_run_hours": 320,
            "half_year_formal_run_hours": 1800,
            "formal_run_ratio": 0.82,
            "unattended_ratio": 0.74,
            "normal_end_rate": 0.91,
            "abnormal_or_cancel_ratio": 0.09,
            "active_app_count": 58,
            "new_app_count": 3,
            "long_term_new_app_count_low": False,
            "max_single_app_run_hours": 62,
            "robot_resource_saturation": 0.72,
            "scheduled_robot_account_count": 12,
            "total_advanced_account_count": 15,
            "monthly_formal_run_hours_trend": "stable",
            "new_app_count_trend": "stable",
            "active_app_business_coverage": "single",
        },
        "csm_inputs": {
            "has_expansion_signal": False,
            "has_budget_risk": False,
            "has_key_person_change": False,
            "has_new_department_interest": False,
            "has_new_scenario_interest": False,
            "has_new_function_interest": False,
            "has_ai_interest": False,
            "has_customer_complaint": False,
            "has_stable_visit_record": True,
            "has_training_record": True,
            "has_project_record": True,
            "has_qbr_record": False,
            "has_clear_renewal_contact": True,
            "has_clear_procurement_process": True,
            "has_clear_business_package": True,
            "has_clear_expire_timeline": True,
            "has_industry_tag": True,
            "has_clear_application_scope": True,
            "has_stable_roi_proof": False,
            "sales_feedback_poor_response": False,
            "sales_feedback_bad_relationship": False,
            "csm_note": "客户使用稳定，但暂未明确提出新增预算。",
        },
        "material_template_config": {
            "QBR": "https://example.com/qbr",
            "ROI_PROOF": "https://example.com/roi",
            "RENEWAL_PROCESS_CHECKLIST": "https://example.com/checklist",
            "EXPANSION_OPPORTUNITY_CARD": "https://example.com/opportunity",
        },
    }


class RenewalServiceActionRecommenderTest(unittest.TestCase):
    def test_risk_customer_hits_rule_level_actions_and_keeps_sources(self) -> None:
        payload = base_payload()
        payload["customer_type"] = "风险客户"
        payload["metrics"].update(
            {
                "advanced_account_saturation": 0.42,
                "monthly_formal_run_hours": 25,
                "normal_end_rate": 0.65,
                "abnormal_or_cancel_ratio": 0.12,
            }
        )
        result = recommend_service_actions(payload)
        rule_ids = {item["source_rule_id"] for item in result["trigger_action_items"]}
        self.assertTrue(
            {
                "risk_advanced_account_saturation_low",
                "risk_monthly_formal_run_hours_low",
                "risk_normal_end_rate_low",
            }.issubset(rule_ids)
        )
        self.assertTrue(all(item["source_rule_ids"] for item in result["service_suggestions"]))
        self.assertEqual(result["service_mode"], "价值恢复")

    def test_flat_customer_outputs_value_and_renewal_actions_only(self) -> None:
        payload = base_payload()
        payload["customer_type"] = "平续客户"
        payload["metrics"].update(
            {
                "advanced_account_saturation": 0.93,
                "monthly_formal_run_hours": 340,
                "monthly_formal_run_hours_trend": "stable",
                "unattended_ratio": 0.75,
            }
        )
        result = recommend_service_actions(payload)
        rule_ids = {item["source_rule_id"] for item in result["trigger_action_items"]}
        self.assertIn("flat_advanced_account_saturation_high", rule_ids)
        self.assertIn("flat_monthly_formal_run_hours_stable", rule_ids)
        self.assertIn("flat_unattended_ratio_high", rule_ids)
        self.assertIn("flat_customer_journey_stable", rule_ids)
        self.assertTrue(all(not item["source_rule_id"].startswith("risk_") for item in result["trigger_action_items"]))
        actions = " ".join(item["action"] for item in result["service_suggestions"])
        self.assertTrue("QBR" in actions or "ROI" in actions)

    def test_expansion_customer_uses_expansion_mode_when_signal_exists(self) -> None:
        payload = base_payload()
        payload["customer_type"] = "增购客户"
        payload["metrics"].update(
            {
                "advanced_account_saturation": 0.96,
                "formal_run_ratio": 0.97,
            }
        )
        payload["csm_inputs"]["has_new_department_interest"] = True
        payload["csm_inputs"]["has_stable_roi_proof"] = True
        result = recommend_service_actions(payload)
        rule_ids = {item["source_rule_id"] for item in result["trigger_action_items"]}
        self.assertEqual(result["display_customer_type"], "增购客户")
        self.assertEqual(result["service_mode"], "增购推进")
        self.assertIn("expansion_advanced_account_saturation_near_full", rule_ids)
        self.assertIn("expansion_formal_run_ratio_very_high", rule_ids)
        self.assertIn("expansion_new_requirement_signal", rule_ids)
        self.assertIn("expansion_stable_roi_proof", rule_ids)

    def test_expansion_potential_customer_does_not_directly_push_expansion(self) -> None:
        payload = base_payload()
        payload["customer_type"] = "增购客户"
        payload["metrics"].update(
            {
                "advanced_account_saturation": 0.96,
                "formal_run_ratio": 0.97,
                "monthly_formal_run_hours_trend": "high_stable",
            }
        )
        for field in (
            "has_expansion_signal",
            "has_new_department_interest",
            "has_new_scenario_interest",
            "has_new_function_interest",
            "has_ai_interest",
        ):
            payload["csm_inputs"][field] = False
        result = recommend_service_actions(payload)
        self.assertEqual(result["display_customer_type"], "增购潜力客户")
        self.assertEqual(result["service_mode"], "增购孵化")
        self.assertTrue(any("缺少明确扩张信号" in note for note in result["risk_or_opportunity_notes"]))
        self.assertTrue(all("先进行增购孵化" in item["action"] for item in result["service_suggestions"]))

    def test_missing_data_is_recorded_and_not_invented(self) -> None:
        payload = base_payload()
        payload["customer_type"] = "增购客户"
        payload["metrics"]["formal_run_ratio"] = 0.96
        payload["csm_inputs"]["has_ai_interest"] = True
        payload["metrics"].pop("robot_resource_saturation")
        payload["metrics"].pop("normal_end_rate")
        result = recommend_service_actions(payload)
        gap_fields = {gap["field"] for gap in result["data_gap"]}
        self.assertIn("metrics.robot_resource_saturation", gap_fields)
        self.assertIn("metrics.normal_end_rate", gap_fields)
        self.assertTrue(all(item["actual_value"] != "数据缺失" for item in result["trigger_action_items"]))


if __name__ == "__main__":
    unittest.main()
