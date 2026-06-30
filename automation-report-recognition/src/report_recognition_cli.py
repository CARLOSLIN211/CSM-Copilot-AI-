"""CLI for turning one automation report HTML into renewal-scoring JSON."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .report_field_recognizer import recognize_renewal_fields


def main() -> None:
    parser = argparse.ArgumentParser(description="Recognize renewal scoring fields from report HTML.")
    parser.add_argument("--input", required=True, type=Path, help="Automation productivity report HTML path.")
    parser.add_argument("--output", required=True, type=Path, help="Structured recognition JSON path.")
    parser.add_argument("--markdown-output", type=Path, help="Optional Markdown file containing the full JSON payload.")
    args = parser.parse_args()
    result = recognize_renewal_fields(args.input)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(result, ensure_ascii=False, indent=2)
    args.output.write_text(serialized, encoding="utf-8")
    if args.markdown_output:
        args.markdown_output.parent.mkdir(parents=True, exist_ok=True)
        args.markdown_output.write_text(
            "# 自动化生产力报告：续费评分字段识别数据\n\n```json\n" + serialized + "\n```\n",
            encoding="utf-8",
        )
    print(json.dumps(result["scoring_handoff"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
