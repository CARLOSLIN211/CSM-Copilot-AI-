"""CLI entry point for startup internal Markdown output formatting."""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from .formatter import format_startup_internal_output


def format_payload(payload: dict[str, Any], today: str | None = None) -> str:
    parsed_today = datetime.strptime(today, "%Y-%m-%d").date() if today else None
    return format_startup_internal_output(payload, today=parsed_today)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Format startup customer context into internal CSM Markdown.")
    parser.add_argument("--input", required=True, type=Path, help="Path to a structured startup customer JSON object.")
    parser.add_argument("--output", required=True, type=Path, help="Path for the Markdown output.")
    parser.add_argument("--today", help="Optional YYYY-MM-DD date for deterministic contract-day calculation.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.output.suffix.lower() != ".md":
        raise ValueError("Output path must end with .md.")

    with args.input.open("r", encoding="utf-8-sig") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict):
        raise ValueError("Input JSON must be one startup customer context object.")

    markdown = format_payload(payload, today=args.today)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(markdown, encoding="utf-8")


if __name__ == "__main__":
    main()
