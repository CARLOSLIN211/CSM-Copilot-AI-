from pathlib import Path

from src.report_field_recognizer import MISSING, PARTIAL, SATISFIED, recognize_renewal_fields


def test_recognizes_visible_business_metrics_and_ignores_code() -> None:
    report = Path(__file__).parent / "fixtures" / "automation_report_minimal.html"

    result = recognize_renewal_fields(report)

    assert result["report_fields"]["customer_name"]["value"] == "星云科技"
    assert result["report_fields"]["runtime_hours"]["value"] == 400
    assert result["report_fields"]["formal_runtime_hours"]["value"] == 320
    assert result["report_fields"]["formal_runtime_ratio"]["value"] == 0.8
    assert result["report_fields"]["automation_person_days"]["value"] == 42
    assert result["report_fields"]["fte"]["value"] == 2.1
    assert result["report_fields"]["roi"]["value"] == 3800
    assert result["report_fields"]["roi"]["status"] == PARTIAL
    assert result["report_fields"]["active_apps"]["value"] == 38
    assert result["report_fields"]["new_apps"]["value"] == 5
    assert result["report_fields"]["run_status"]["value"]["normal_end_rate"] == 0.5
    assert result["report_fields"]["exception_rate"]["value"]["abnormal_cancel_error_rate"] == 0.5
    assert result["report_fields"]["run_mode"]["status"] == SATISFIED
    assert result["report_fields"]["manual_or_debug_ratio"]["value"] == 0.5
    assert result["runtime_execution_records"]["summary"]["record_count"] == 4
    assert result["static_tables"][0]["title"] == "异常应用诊断"
    assert result["static_tables"][0]["rows"][0] == {"应用名称": "订单同步", "失败次数": "12", "失败率": "20%"}
    assert result["renewal_scoring_fields"]["normal_end_rate"]["value"] == 0.5
    assert result["renewal_scoring_fields"]["abnormal_cancel_error_rate"]["value"] == 0.5
    assert result["renewal_scoring_fields"]["monthly_formal_runtime_hours"]["status"] == SATISFIED
    assert result["renewal_scoring_fields"]["monthly_new_apps"]["status"] == SATISFIED
    assert result["renewal_scoring_fields"]["days_to_expire"]["status"] == MISSING
    assert result["scoring_handoff"]["ready_for_core_scoring"] is False
    assert result["scoring_handoff"]["core_input_validation"]["status"] == "blocked"
    assert set(result["scoring_handoff"]["candidate_payload"]) <= set(result["renewal_scoring_fields"])
    assert result["source"]["ignored_elements"] == ["style", "script", "noscript", "template", "svg", "canvas"]
    assert all("status" in field for field in result["report_fields"].values())
    assert all(
        field["csm_supplement"]
        for field in result["renewal_scoring_fields"].values()
        if field["status"] != SATISFIED
    )
