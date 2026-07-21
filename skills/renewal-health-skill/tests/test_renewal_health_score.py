from src.scorer import RenewalHealthScorer


def base_payload() -> dict:
    return {
        "customer": {
            "organization_uuid": "org-001",
            "organization_name": "测试客户",
            "customer_short_name": "测试",
            "renewal_stage": "路径清晰，关键人清晰，方案清晰，客情清晰",
        },
        "account_metrics": {
            "total_advanced_accounts": 100,
            "active_advanced_accounts": 95,
        },
        "runtime_metrics": {
            "monthly_formal_runtime_hours": 360,
            "monthly_total_runtime_hours": 360,
            "half_year_normal_runtime_hours": 2000,
            "normal_run_count": 90,
            "total_run_count": 100,
            "unattended_runtime_hours": 288,
            "cumulative_total_runtime_hours": 5066,
        },
        "app_metrics": {
            "monthly_new_apps": 12,
            "half_year_new_apps": 60,
            "active_apps_current_period": 10,
            "top_app_runtime_hours_current_period": 90,
        },
        "journey_business_metrics": {
            "customer_journey_count_current_period": 3,
            "customer_journey_content_current_period": "续费路径清晰，关键人清晰，方案清晰。",
            "csm_subjective_risk": False,
            "csm_remark": "客情清晰",
            "renewal_risk_reason": "",
        },
    }


def score(payload: dict) -> dict:
    return RenewalHealthScorer().score_customer(payload).model_dump(mode="json")


def test_high_health_customer_outputs_a_type() -> None:
    result = score(base_payload())
    assert result["customer_health_type"] == "A_HEALTHY_HIGH_VALUE"
    assert result["health_score"] >= 85
    assert result["risk_signals"] == []
    assert "recommended_next_step" not in result


def test_output_keeps_raw_and_weighted_scores_for_downstream_skills() -> None:
    result = score(base_payload())
    expected_raw = {
        key: item["score"]
        for key, item in result["dimension_scores"].items()
    }
    expected_weighted = {
        key: item["weighted_score"]
        for key, item in result["dimension_scores"].items()
    }
    assert result["raw_dimension_scores"] == expected_raw
    assert result["weighted_dimension_scores"] == expected_weighted
    assert result["weighted_total_score"] == round(sum(expected_weighted.values()), 1)


def test_stable_customer_outputs_b_type() -> None:
    payload = base_payload()
    payload["account_metrics"]["active_advanced_accounts"] = 85
    payload["runtime_metrics"]["monthly_formal_runtime_hours"] = 180
    payload["runtime_metrics"]["monthly_total_runtime_hours"] = 240
    payload["runtime_metrics"]["half_year_normal_runtime_hours"] = 900
    payload["runtime_metrics"]["normal_run_count"] = 65
    payload["runtime_metrics"]["unattended_runtime_hours"] = 156
    payload["app_metrics"].update({"monthly_new_apps": 5, "half_year_new_apps": 20, "active_apps_current_period": 5})
    payload["journey_business_metrics"].update(
        {
            "customer_journey_content_current_period": "已建立联系，但续费方案尚未最终确认。",
            "csm_remark": "待最终确认",
        }
    )
    result = score(payload)
    assert result["customer_health_type"] == "B_STABLE"


def test_attention_required_customer_outputs_c_type() -> None:
    payload = base_payload()
    payload["account_metrics"]["active_advanced_accounts"] = 65
    payload["runtime_metrics"]["monthly_formal_runtime_hours"] = 60
    payload["runtime_metrics"]["half_year_normal_runtime_hours"] = 420
    payload["runtime_metrics"]["normal_run_count"] = 50
    payload["runtime_metrics"]["unattended_runtime_hours"] = 45
    payload["app_metrics"].update({"monthly_new_apps": 1, "half_year_new_apps": 5, "active_apps_current_period": 2})
    payload["journey_business_metrics"].update(
        {
            "customer_journey_content_current_period": "存在人员变动，续费路径不完全清晰。",
            "csm_remark": "人员变动",
        }
    )
    result = score(payload)
    assert result["customer_health_type"] == "C_ATTENTION_REQUIRED"
    assert result["dimension_scores"]["business_certainty"]["score"] == 60


def test_high_risk_customer_outputs_d_type_and_caps_score() -> None:
    payload = base_payload()
    payload["account_metrics"]["active_advanced_accounts"] = 30
    payload["runtime_metrics"].update(
        {
            "monthly_formal_runtime_hours": 12,
            "half_year_normal_runtime_hours": 120,
            "normal_run_count": 30,
            "unattended_runtime_hours": 20,
        }
    )
    payload["app_metrics"].update({"monthly_new_apps": 0, "half_year_new_apps": 0, "active_apps_current_period": 0})
    payload["journey_business_metrics"].update(
        {
            "customer_journey_content_current_period": "客户无响应，负责人不明。",
            "csm_subjective_risk": True,
            "csm_remark": "客户无响应",
            "renewal_risk_reason": "客户无响应",
        }
    )
    result = score(payload)
    assert result["customer_health_type"] == "D_HIGH_RISK"
    assert result["cap_applied"] is True
    assert result["health_score"] <= 60
    assert "客户无响应" in result["risk_signals"]


def test_missing_fields_do_not_fail_and_lower_confidence() -> None:
    result = score({"customer": {"organization_name": "缺字段客户"}})
    assert result["health_score"] > 0
    assert result["missing_fields"]
    assert result["confidence_level"] in {"MEDIUM", "LOW"}


def test_html_excel_conflict_is_recorded_and_runtime_prefers_html() -> None:
    payload = {
        "customer": {"organization_name": "冲突客户"},
        "source_payloads": {
            "html_extracted": {"monthly_formal_runtime_hours": 200, "monthly_total_runtime_hours": 250},
            "excel_extracted": {"monthly_formal_runtime_hours": 100},
        },
    }
    result = score(payload)
    assert result["conflict_fields"][0]["field"] == "runtime_metrics.monthly_formal_runtime_hours"
    assert result["field_sources"]["runtime_metrics.monthly_formal_runtime_hours"] == "html_extracted"
    assert result["dimension_scores"]["production_dependency"]["used_metrics"]["formal_runtime_ratio"] == 0.8
    assert "runtime_metrics.monthly_total_runtime_hours" not in result["missing_fields"]


def test_formal_runtime_ratio_uses_monthly_denominator() -> None:
    payload = base_payload()
    payload["runtime_metrics"].update(
        {
            "monthly_formal_runtime_hours": 100,
            "monthly_total_runtime_hours": 200,
            "cumulative_total_runtime_hours": 5000,
        }
    )
    result = score(payload)
    assert result["derived_metrics"]["formal_runtime_ratio"] == 0.5
    assert result["dimension_scores"]["production_dependency"]["score"] == 60
    assert any(
        "monthly_formal_runtime_hours / monthly_total_runtime_hours" in item
        for item in result["dimension_scores"]["production_dependency"]["evidence"]
    )


def test_monthly_ratio_takes_precedence_over_cumulative_total_runtime() -> None:
    payload = base_payload()
    payload["runtime_metrics"].update(
        {
            "monthly_formal_runtime_hours": 436.3,
            "monthly_total_runtime_hours": 536.7,
            "cumulative_total_runtime_hours": 5066,
            "total_runtime_hours": 5066,
        }
    )
    result = score(payload)
    assert result["derived_metrics"]["formal_runtime_ratio"] == 0.812931
    assert result["dimension_scores"]["production_dependency"]["score"] == 80
    assert not any("月度值除以累计值" in item for item in result["dimension_scores"]["production_dependency"]["evidence"])


def test_missing_monthly_total_runtime_does_not_mix_monthly_and_cumulative_ratio() -> None:
    payload = base_payload()
    payload["runtime_metrics"].pop("monthly_total_runtime_hours")
    payload["runtime_metrics"].update(
        {
            "monthly_formal_runtime_hours": 120,
            "cumulative_total_runtime_hours": 5000,
            "total_runtime_hours": 5000,
        }
    )
    result = score(payload)
    assert result["derived_metrics"]["formal_runtime_ratio"] is None
    assert result["dimension_scores"]["production_dependency"]["score"] == 80
    assert "runtime_metrics.monthly_total_runtime_hours" in result["missing_fields"]
    assert any(
        "避免月度值除以累计值" in item
        for item in result["dimension_scores"]["production_dependency"]["evidence"]
    )


def test_monthly_value_greater_than_cumulative_value_emits_warning() -> None:
    payload = base_payload()
    payload["runtime_metrics"].update(
        {
            "monthly_formal_runtime_hours": 600,
            "monthly_total_runtime_hours": 700,
            "cumulative_total_runtime_hours": 500,
        }
    )
    result = score(payload)
    assert any("monthly_formal_runtime_hours 大于累计总运行时长" in item for item in result["data_quality_warnings"])
    assert any("monthly_total_runtime_hours 大于累计总运行时长" in item for item in result["data_quality_warnings"])
