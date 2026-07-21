import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from src.formatter import EMPTY_INPUT_MESSAGE, format_startup_internal_output


def complete_payload() -> dict:
    return {
        "customer_profile": {
            "customer_name": "XX科技有限公司",
            "signed_days": 45,
            "customer_stage": "启动期",
        },
        "startup_health_result": {
            "startup_health_score": 68,
            "startup_health_level": "合格",
            "diagnosis_type": "浅运行/验证未转生产型",
            "score_reasons": [
                "账号激活度较高，但账号活跃度一般",
                "已创建应用，但月正式运行时长偏低",
                "活跃应用占比不足",
                "深度应用占比低",
                "生产成功率中等，运行波动较大",
            ],
        },
        "current_situation": {
            "summary": "客户已经开始学习和验证产品，但还没有形成稳定生产使用。",
            "core_judgement": "当前问题不是没有启动，而是没有完成从“试用验证”到“生产上线”的转化。",
        },
        "risk_summary": {
            "main_risk": "如果继续停留在测试状态，客户无法感知明确业务价值，后续容易启动失败或使用中断。",
        },
        "ticket_summary": {
            "ticket_frequency_level": "高频",
            "high_frequency_users": ["张三", "李四"],
            "ticket_count": 12,
            "average_ticket_resolution_time": "36小时",
            "main_ticket_issues": ["元素捕获失败", "运行环境不稳定", "流程发布后执行异常"],
        },
        "csm_priority_actions": [
            "停止鼓励客户继续创建更多应用。",
            "聚焦一个最小闭环场景。",
            "推动7天内稳定跑通。",
            "明确上线验收标准。",
            "安排技术支持排查关键卡点。",
        ],
        "recommended_materials": [
            "最小闭环场景模板",
            "7天跑通计划",
            "验收准则",
            "场景卡点排查表",
            "上线SOP",
        ],
    }


EXPECTED_COMPLETE_OUTPUT = """# 📊 XX科技有限公司 - 启动期对内结构化结论

> **客户阶段：** 签约后第45天，启动期客户。  
> **启动健康度：** 🟡 68分，合格。  
> **诊断类型：** 🟡 浅运行/验证未转生产型。  
> **报告用途：** CSM / TS 内部启动判断、风险处理与服务动作协同

## 👤 客户名称
XX科技有限公司

## 📍 客户阶段
签约后第45天，启动期客户。

## 🚦 启动健康度
🟡 68分，合格。

## 🧭 诊断类型
🟡 浅运行/验证未转生产型。

## 📌 关键数据
1. 账号激活度较高，但账号活跃度一般。
2. 已创建应用，但月正式运行时长偏低。
3. 活跃应用占比不足。
4. 深度应用占比低。
5. 生产成功率中等，运行波动较大。

## 🧩 客户当前情况
客户已经开始学习和验证产品，但还没有形成稳定生产使用。
当前问题不是没有启动，而是没有完成从“试用验证”到“生产上线”的转化。

## ⚠️ 主要风险
🟡 如果继续停留在测试状态，客户无法感知明确业务价值，后续容易启动失败或使用中断。

## 🛠️ 工单进线频率
🔴 高频人员：张三、李四；进线次数：12次；平均进线时长：36小时。
主要问题集中在：元素捕获失败、运行环境不稳定、流程发布后执行异常。

## 🎯 CSM优先动作
1. 🔴 停止鼓励客户继续创建更多应用。
2. 🔴 聚焦一个最小闭环场景。
3. 🔴 推动7天内稳定跑通。
4. 🔴 明确上线验收标准。
5. 🔴 安排技术支持排查关键卡点。

## 📦 推荐弹药包
- 🟢 最小闭环场景模板：暂无链接
- 🟢 7天跑通计划：暂无链接
- 🟢 验收准则：暂无链接
- 🟢 场景卡点排查表：暂无链接
- 🟢 上线SOP：暂无链接"""


class StartupInternalOutputFormatterTest(unittest.TestCase):
    def test_complete_input_outputs_fixed_markdown_template(self) -> None:
        self.assertEqual(format_startup_internal_output(complete_payload()), EXPECTED_COMPLETE_OUTPUT)

    def test_missing_ticket_data_uses_fixed_fallback(self) -> None:
        payload = complete_payload()
        payload.pop("ticket_summary")

        result = format_startup_internal_output(payload)

        self.assertIn("## 🛠️ 工单进线频率\n⚪ 暂无工单进线数据，建议结合工单系统进一步确认客户是否存在未暴露卡点。", result)
        self.assertIn("## 🎯 CSM优先动作\n1. 🔴 停止鼓励客户继续创建更多应用。", result)

    def test_missing_recommended_materials_does_not_invent_materials(self) -> None:
        payload = complete_payload()
        payload.pop("recommended_materials")

        result = format_startup_internal_output(payload)

        self.assertTrue(result.endswith("## 📦 推荐弹药包\n⚪ 暂无匹配材料，建议先调用材料检索 Skill。"))
        self.assertNotIn("- 🟢 最小闭环场景模板：暂无链接", result)

    def test_recommended_materials_use_name_colon_link_format(self) -> None:
        payload = complete_payload()
        payload["recommended_materials"] = [
            {"materialName": "最小闭环场景模板", "link": "https://example.com/mvp"},
            {"name": "7天跑通计划", "url": "https://example.com/7days"},
            "上线SOP",
        ]

        result = format_startup_internal_output(payload)

        self.assertIn("- 🟢 最小闭环场景模板：https://example.com/mvp", result)
        self.assertIn("- 🟢 7天跑通计划：https://example.com/7days", result)
        self.assertIn("- 🟢 上线SOP：暂无链接", result)
        self.assertNotIn("[最小闭环场景模板](https://example.com/mvp)", result)

    def test_contract_start_date_can_calculate_signed_days(self) -> None:
        payload = complete_payload()
        payload["customer_profile"].pop("signed_days")
        payload["customer_profile"]["contract_start_date"] = "2026-05-23"

        result = format_startup_internal_output(payload, today=__import__("datetime").date(2026, 7, 7))

        self.assertIn("签约后第45天，启动期客户。", result)

    def test_empty_input_returns_single_error_message(self) -> None:
        self.assertEqual(format_startup_internal_output({}), EMPTY_INPUT_MESSAGE)

    def test_cli_writes_md_file_without_printing_report_body(self) -> None:
        skill_dir = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            input_path = Path(tmp) / "input.json"
            output_path = Path(tmp) / "startup-output.md"
            input_path.write_text(json.dumps(complete_payload(), ensure_ascii=False), encoding="utf-8")

            result = subprocess.run(
                [sys.executable, "-m", "src.main", "--input", str(input_path), "--output", str(output_path)],
                cwd=skill_dir,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, "")
            self.assertTrue(output_path.exists())
            self.assertIn("# 📊 XX科技有限公司 - 启动期对内结构化结论", output_path.read_text(encoding="utf-8"))

    def test_cli_rejects_non_md_output_path(self) -> None:
        skill_dir = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            input_path = Path(tmp) / "input.json"
            output_path = Path(tmp) / "startup-output.txt"
            input_path.write_text(json.dumps(complete_payload(), ensure_ascii=False), encoding="utf-8")

            result = subprocess.run(
                [sys.executable, "-m", "src.main", "--input", str(input_path), "--output", str(output_path)],
                cwd=skill_dir,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(output_path.exists())


if __name__ == "__main__":
    unittest.main()
