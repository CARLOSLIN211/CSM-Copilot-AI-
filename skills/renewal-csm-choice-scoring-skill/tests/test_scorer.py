from src.scorer import score_csm_choices


def best_payload() -> dict:
    return {
        "organization_uuid": "org-001",
        "organization_name": "最佳客户",
        "stage": "renewal",
        "answers": {
            "key_person_status": "stable",
            "automation_owner_status": "clear_active",
            "app_build_status": "continuous_building",
            "business_demand_status": "continuous_demand",
            "value_recognition_status": "clear_recognition",
            "sales_relationship_status": "good",
            "upsell_signals": ["account_expansion", "new_scenario", "ai_workos_opportunity"],
        },
    }


def test_all_best_answers_scores_100() -> None:
    result = score_csm_choices(best_payload())
    assert result["score_100"] == 100
    assert result["weighted_score_10"] == 10
    assert result["is_valid"] is True
    assert result["warnings"] == []
    assert "upsell_signal_detected" in result["risk_tags"]


def test_all_high_risk_answers_score_low_and_tags_risks() -> None:
    payload = best_payload()
    payload["answers"] = {
        "key_person_status": "changed_not_reconnected",
        "automation_owner_status": "no_owner",
        "app_build_status": "no_builder",
        "business_demand_status": "no_demand",
        "value_recognition_status": "no_recognition",
        "sales_relationship_status": "bad",
        "upsell_signals": ["no_opportunity"],
    }
    result = score_csm_choices(payload)
    assert result["score_100"] == 31.0
    assert result["weighted_score_10"] == 3.1
    assert "key_person_changed_not_reconnected" in result["risk_tags"]
    assert "no_owner" in result["risk_tags"]
    assert "no_upsell_opportunity" in result["risk_tags"]


def test_partial_unknown_scores_50_without_warning() -> None:
    payload = best_payload()
    payload["answers"]["key_person_status"] = "unknown"
    payload["answers"]["automation_owner_status"] = "unknown"
    result = score_csm_choices(payload)
    assert result["question_scores"]["key_person_status"]["score"] == 50
    assert result["question_scores"]["automation_owner_status"]["score"] == 50
    assert result["warnings"] == []
    assert result["is_valid"] is True


def test_missing_answer_field_scores_50_and_records_warning() -> None:
    payload = best_payload()
    del payload["answers"]["business_demand_status"]
    result = score_csm_choices(payload)
    assert result["question_scores"]["business_demand_status"]["score"] == 50
    assert "business_demand_status" in result["missing_fields"]
    assert any("business_demand_status" in warning for warning in result["warnings"])


def test_upsell_conflict_ignores_unknown_and_scores_positive_signal() -> None:
    payload = best_payload()
    payload["answers"]["upsell_signals"] = ["account_expansion", "no_opportunity", "unknown"]
    result = score_csm_choices(payload)
    assert result["question_scores"]["upsell_signals"]["score"] == 70
    assert "upsell_signal_detected" in result["risk_tags"]
    assert "upsell_unknown" not in result["risk_tags"]
    assert any("upsell_signals_contains_conflict" in warning for warning in result["warnings"])
    assert any("upsell_signals_contains_unknown_conflict" in warning for warning in result["warnings"])


def test_invalid_enum_scores_50_and_marks_invalid() -> None:
    payload = best_payload()
    payload["answers"]["sales_relationship_status"] = "excellent"
    result = score_csm_choices(payload)
    assert result["question_scores"]["sales_relationship_status"]["score"] == 50
    assert result["is_valid"] is False
    assert any("sales_relationship_status" in warning and "excellent" in warning for warning in result["warnings"])
