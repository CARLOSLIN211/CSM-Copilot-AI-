import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class AutomationValueReportTest(unittest.TestCase):
    def test_generates_customer_facing_html(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            input_path = temp / "input.json"
            output_path = temp / "output.json"
            report_dir = temp / "reports"
            input_path.write_text(json.dumps({
                "customer_name": "Example Customer",
                "customer_short_name": "Example",
                "total_runtime_hours": 120,
                "formal_runtime_hours": 120,
                "active_app_count": 8,
                "monthly_trend": [
                    {"month": "202601", "formal_runtime_hours": 50},
                    {"month": "2026年2月", "formal_runtime_hours": 70},
                ],
                "recommended_actions": ["沉淀月度价值复盘机制。"],
            }, ensure_ascii=False), encoding="utf-8")

            subprocess.run([
                sys.executable,
                "main.py",
                "--input",
                str(input_path),
                "--output",
                str(output_path),
                "--report-output-dir",
                str(report_dir),
            ], cwd=Path(__file__).resolve().parents[1], check=True)

            result = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertTrue(result["success"])
            self.assertIn("自动化应用价值报告", result["display_text"])
            self.assertIn("Customer Application Value Report", result["display_text"])
            self.assertIn("一、报告驾驶舱与应用总览", result["display_text"])
            self.assertIn("三、独立标杆模块", result["display_text"])
            self.assertIn("七、下一阶段升级路径", result["display_text"])
            self.assertIn("八、行动建议与优先级", result["display_text"])
            self.assertIn("¥15,000", result["display_text"])
            self.assertIn("按正式运行时长 × 5 倍效率 ÷ 8h 估算", result["display_text"])
            self.assertIn("按提升人效 × 50,000 元估算", result["display_text"])
            self.assertIn("月度正式运行时长", result["display_text"])
            self.assertIn("单位：小时", result["display_text"])
            self.assertIn("横轴：月份", result["display_text"])
            self.assertIn("2026-01", result["display_text"])
            self.assertIn("2026-02", result["display_text"])
            report_path = Path(result["report_path"])
            self.assertEqual(report_path.name, "【Example Customer】-自动化应用价值报告.html")
            self.assertTrue(report_path.exists())


if __name__ == "__main__":
    unittest.main()
