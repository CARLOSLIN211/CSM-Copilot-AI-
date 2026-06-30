import json
import sys
import tempfile
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_DIR))

from main import generate_report  # noqa: E402


def sample_payload() -> dict:
    with (SKILL_DIR / "fixtures" / "sample_input.json").open("r", encoding="utf-8") as handle:
        return json.load(handle)


class RenewalAnnualReviewReportTest(unittest.TestCase):
    def test_generates_complete_markdown_and_structured_json(self) -> None:
        payload = sample_payload()
        with tempfile.TemporaryDirectory() as tmp:
            result = generate_report(payload, Path(tmp))
            report_path = Path(result["output_files"][0]["path"])
            report = report_path.read_text(encoding="utf-8")

        self.assertTrue(result["success"])
        self.assertEqual(result["customer_category"], "增购客户")
        self.assertEqual(result["report_summary"]["health_score"], 82)
        self.assertIn("# 薇因｜影刀项目Review", report)
        self.assertIn("## 整体数据", report)
        self.assertIn("## 客户健康度判断", report)
        self.assertIn("## 可持续提升", report)
        self.assertIn("# 二、新阶段价值提升方案", report)
        self.assertIn("# 三、影刀全新服务模式", report)
        self.assertIn("# 四、产品功能更新", report)
        self.assertIn("# 五、附件与材料清单", report)
        self.assertIn("| 运行时长 | 4452小时 |", report)
        self.assertIn("可根据最新产品版本材料补充", report)
        self.assertIn("组织年度复盘沟通，输出ROI证明和TOP应用价值总结。", report)

    def test_missing_runtime_does_not_fail_and_marks_missing(self) -> None:
        payload = sample_payload()
        payload.pop("total_runtime_hours")
        with tempfile.TemporaryDirectory() as tmp:
            result = generate_report(payload, Path(tmp))
            report = Path(result["output_files"][0]["path"]).read_text(encoding="utf-8")

        self.assertIn("total_runtime_hours", result["missing_fields"])
        self.assertIn("| 运行时长 | 待补充 |", report)
        self.assertIn("| 自动化人天 | 待补充 |", report)

    def test_preserves_upstream_category_and_actions(self) -> None:
        payload = sample_payload()
        payload["customer_category"] = "风险客户"
        payload["recommended_actions"] = ["建立异常应用治理清单，优先修复高频失败流程。"]
        with tempfile.TemporaryDirectory() as tmp:
            result = generate_report(payload, Path(tmp))
            report = Path(result["output_files"][0]["path"]).read_text(encoding="utf-8")

        self.assertEqual(result["customer_category"], "风险客户")
        self.assertIn("客户分类：风险客户", report)
        self.assertIn("建立异常应用治理清单，优先修复高频失败流程。", report)
        self.assertNotIn("客户分类：增购客户", report)

    def test_ratio_above_one_is_rendered_as_percent_and_flagged(self) -> None:
        payload = sample_payload()
        payload["advanced_account_saturation"] = 1.625
        with tempfile.TemporaryDirectory() as tmp:
            result = generate_report(payload, Path(tmp))
            report = Path(result["output_files"][0]["path"]).read_text(encoding="utf-8")

        self.assertIn("| 高级账号饱和度 | 162.5%（活跃账号数超过购买账号数，需复核口径） |", report)

    def test_suggestion_observation_stays_with_its_action(self) -> None:
        payload = sample_payload()
        payload["trigger_indicators"] = [
            "机器人资源限度月度高频，调度账号数目达到或超过总高级账号数",
            "现场 / IM 中出现新功能、新场景、新部门需求",
        ]
        payload["recommended_actions"] = [
            {
                "action": "记录客户原话和具体需求，形成增购机会卡，同步销售跟进。",
                "source_trigger_indicators": ["现场 / IM 中出现新功能、新场景、新部门需求"],
                "expected_output": "形成增购机会卡。",
            },
            {
                "action": "分析机器人资源限度和饱和度，判断是否需要增加机器人资源或优化调度。",
                "source_trigger_indicators": ["机器人资源限度月度高频，调度账号数目达到或超过总高级账号数"],
                "expected_output": "形成调度优化方案。",
            },
        ]
        with tempfile.TemporaryDirectory() as tmp:
            result = generate_report(payload, Path(tmp))
            report = Path(result["output_files"][0]["path"]).read_text(encoding="utf-8")

        demand_index = report.index("建议动作：记录客户原话和具体需求")
        robot_index = report.index("建议动作：分析机器人资源限度和饱和度")
        self.assertLess(report.rfind("当前观察：现场 / IM 中出现新功能、新场景、新部门需求", 0, demand_index), demand_index)
        self.assertLess(report.rfind("当前观察：机器人资源限度月度高频，调度账号数目达到或超过总高级账号数", 0, robot_index), robot_index)


if __name__ == "__main__":
    unittest.main()
