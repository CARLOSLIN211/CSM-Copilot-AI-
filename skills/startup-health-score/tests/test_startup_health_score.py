from src.scorer import StartupHealthScorer


def score(payload: dict) -> dict:
    return StartupHealthScorer().score_customer(payload).model_dump(mode="json")


def healthy_payload() -> dict:
    return {
        "organization_uuid": "org-startup-001",
        "organization_name": "启动健康客户",
        "customer_short_name": "健康客户",
        "customer_star_level": "三星",
        "account_usage_details": [
            {"account_id": f"acc-{index}", "recent_15_workday_avg_formal_runtime_hours": hours}
            for index, hours in enumerate([3.2, 3.0, 2.8, 2.6, 2.5, 2.4, 2.3, 2.2, 1.8, 1.6], start=1)
        ],
        "app_usage_details": [
            {"app_id": "app-1", "app_name": "库存对账", "monthly_formal_runtime_hours": 12, "command_line_count": 620},
            {"app_id": "app-2", "app_name": "价格同步", "monthly_formal_runtime_hours": 10, "command_line_count": 540},
            {"app_id": "app-3", "app_name": "订单处理", "monthly_formal_runtime_hours": 9, "command_line_count": 480},
            {"app_id": "app-4", "app_name": "报表生成", "monthly_formal_runtime_hours": 8, "command_line_count": 420},
            {"app_id": "app-5", "app_name": "工单同步", "monthly_formal_runtime_hours": 8, "command_line_count": 360},
            {"app_id": "app-6", "app_name": "物流查询", "monthly_formal_runtime_hours": 6, "command_line_count": 320},
            {"app_id": "app-7", "app_name": "发票校验", "monthly_formal_runtime_hours": 7, "command_line_count": 700},
            {"app_id": "app-8", "app_name": "轻量工具", "monthly_formal_runtime_hours": 1, "command_line_count": 80},
        ],
        "current_month_normal_finish_count": 98,
        "current_month_total_formal_run_count": 100,
        "recent_15_days_runtime_hours": [10, 10.2, 9.8, 10.1, 10.3, 9.9, 10, 10.1, 9.7, 10.2, 10, 9.9, 10.1, 10, 10.2],
    }


def qualified_payload() -> dict:
    return {
        "organization_name": "启动合格客户",
        "total_advanced_accounts": 10,
        "activated_advanced_accounts": 7,
        "active_advanced_accounts": 4,
        "app_usage_details": [
            {"app_id": "app-1", "monthly_formal_runtime_hours": 5.0, "command_line_count": 320},
            {"app_id": "app-2", "monthly_formal_runtime_hours": 5.0, "command_line_count": 340},
            {"app_id": "app-3", "monthly_formal_runtime_hours": 3.0, "command_line_count": 120},
            {"app_id": "app-4", "monthly_formal_runtime_hours": 2.8, "command_line_count": 130},
            {"app_id": "app-5", "monthly_formal_runtime_hours": 2.9, "command_line_count": 140},
            {"app_id": "app-6", "monthly_formal_runtime_hours": 1.0, "command_line_count": 500},
            {"app_id": "app-7", "monthly_formal_runtime_hours": 1.0, "command_line_count": 500},
            {"app_id": "app-8", "monthly_formal_runtime_hours": 1.0, "command_line_count": 500},
            {"app_id": "app-9", "monthly_formal_runtime_hours": 1.0, "command_line_count": 500},
            {"app_id": "app-10", "monthly_formal_runtime_hours": 1.0, "command_line_count": 500},
        ],
        "current_month_normal_finish_count": 88,
        "current_month_total_formal_run_count": 100,
        "recent_15_days_runtime_hours": [6, 8, 5, 7, 9, 6, 8, 5, 7, 9, 6, 8, 5, 7, 9],
    }


def warning_payload() -> dict:
    return {
        "organization_name": "启动预警客户",
        "total_advanced_accounts": 20,
        "activated_advanced_accounts": 10,
        "active_advanced_accounts": 2,
        "app_usage_details": [
            {"app_id": f"app-{index}", "monthly_formal_runtime_hours": 2.5 if index <= 3 else 0.4, "command_line_count": 120}
            for index in range(1, 21)
        ],
        "current_month_normal_finish_count": 13,
        "current_month_total_formal_run_count": 20,
        "recent_15_days_runtime_hours": [0, 0, 0, 12, 0, 0, 20, 0, 0, 0, 15, 0, 0, 0, 0],
    }


def test_healthy_customer_scores_healthy_with_high_confidence() -> None:
    result = score(healthy_payload())
    assert result["total_score"] >= 80
    assert result["health_level"] == "健康"
    assert result["confidence"] == "高"
    assert result["module_scores"]["startup_rate"]["score"] == 40
    assert result["module_scores"]["penetration"]["score"] == 35
    assert result["module_scores"]["stability"]["score"] == 25


def test_qualified_customer_scores_between_60_and_80() -> None:
    result = score(qualified_payload())
    assert 60 <= result["total_score"] < 80
    assert result["health_level"] == "合格"
    assert result["module_scores"]["penetration"]["deep_app_score"] == 4


def test_warning_customer_scores_below_60() -> None:
    result = score(warning_payload())
    assert result["total_score"] < 60
    assert result["health_level"] == "预警"
    assert result["risk_points"]


def test_missing_app_details_scores_deep_app_zero_and_lowers_confidence() -> None:
    payload = healthy_payload()
    payload.pop("app_usage_details")
    payload.update({"total_app_count": 10, "active_app_count": 8})

    result = score(payload)
    assert result["module_scores"]["penetration"]["deep_app_score"] == 0
    assert "缺少应用明细，无法计算深度应用价值指数。" in result["warnings"]
    assert result["confidence"] in {"中", "低"}


def test_zero_denominators_do_not_fail_and_score_zero() -> None:
    result = score(
        {
            "organization_name": "分母为零客户",
            "total_advanced_accounts": 0,
            "activated_advanced_accounts": 0,
            "active_advanced_accounts": 0,
            "total_app_count": 0,
            "active_app_count": 0,
            "app_usage_details": [],
            "current_month_normal_finish_count": 0,
            "current_month_total_formal_run_count": 0,
            "recent_15_days_runtime_hours": [0, 0, 0, 0, 0],
        }
    )
    assert result["module_scores"]["startup_rate"]["activation_score"] == 0
    assert result["module_scores"]["startup_rate"]["active_account_score"] == 0
    assert result["module_scores"]["penetration"]["active_app_score"] == 0
    assert result["module_scores"]["stability"]["production_success_score"] == 0
    assert result["total_score"] == 0
    assert result["warnings"]


def test_empty_recent_15_day_runtime_scores_volatility_zero() -> None:
    payload = healthy_payload()
    payload["recent_15_days_runtime_hours"] = []
    result = score(payload)
    assert result["module_scores"]["stability"]["volatility_score"] == 0
    assert "缺少近15日运行时长数据，无法计算运行波动率。" in result["warnings"]


def test_total_run_count_fallback_warns_and_scores_success_rate() -> None:
    payload = healthy_payload()
    payload.pop("current_month_total_formal_run_count")
    payload["current_month_total_run_count"] = 100

    result = score(payload)
    assert result["module_scores"]["stability"]["production_success_score"] == 15
    assert any("current_month_total_run_count" in item for item in result["warnings"])
    assert result["confidence"] == "中"
