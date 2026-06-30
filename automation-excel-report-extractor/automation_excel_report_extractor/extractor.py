"""Public API and CLI for Yingdao Excel report extraction."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from .field_mapper import build_report
from .validator import compare_with_html_extract, validate_complete
from .workbook_reader import read_workbook


def extract_excel_report(
    excel_path: str,
    scenario: str = "renewal",
    metadata_override: dict | None = None,
    *,
    top_n: int | None = None,
    deep_app_duration_threshold_hours: float = 1.0,
) -> dict:
    """Extract standardized JSON from a Yingdao automation productivity Excel workbook."""
    workbook = read_workbook(excel_path)
    result = build_report(
        workbook,
        scenario,
        metadata_override,
        top_n=top_n,
        deep_app_duration_threshold_hours=deep_app_duration_threshold_hours,
    )
    validate_complete(result)
    return result


def _load_metadata(path: str | None) -> dict[str, Any]:
    if not path:
        return {}
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Extract standardized JSON from a Yingdao automation productivity Excel workbook.")
    parser.add_argument("--input", required=True, help="Path to report .xlsx")
    parser.add_argument("--scenario", choices=("renewal", "onboarding"), default="renewal")
    parser.add_argument("--output", required=True, help="Path to write extracted JSON")
    parser.add_argument("--metadata", help="Optional metadata_override JSON path")
    parser.add_argument("--top-n", type=int, help="Optional limit for TOP app aggregation")
    parser.add_argument("--deep-app-threshold", type=float, default=1.0, help="Deep app duration threshold in hours")
    args = parser.parse_args(argv)

    result = extract_excel_report(
        args.input,
        scenario=args.scenario,
        metadata_override=_load_metadata(args.metadata),
        top_n=args.top_n,
        deep_app_duration_threshold_hours=args.deep_app_threshold,
    )
    Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
