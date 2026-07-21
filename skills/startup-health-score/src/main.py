"""CLI entry point for startup health scoring."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from .scorer import StartupHealthScorer, calculateStartupHealthScore


def score_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Score one structured startup customer payload and return JSON-ready output."""
    return calculateStartupHealthScore(payload).model_dump(mode="json")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Score structured startup customer JSON.")
    parser.add_argument("--input", required=True, type=Path, help="Path to one customer object or an array of objects.")
    parser.add_argument("--output", required=True, type=Path, help="Path for the startup health score JSON output.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    with args.input.open("r", encoding="utf-8") as handle:
        raw = json.load(handle)

    scorer = StartupHealthScorer()
    if isinstance(raw, list):
        results = [scorer.score_customer(item).model_dump(mode="json") for item in raw]
    elif isinstance(raw, dict):
        results = scorer.score_customer(raw).model_dump(mode="json")
    else:
        raise ValueError("Input JSON must be a customer object or an array of customer objects.")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as handle:
        json.dump(results, handle, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
