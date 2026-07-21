"""CLI entry point for startup service action recommendations."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from .recommender import recommend_startup_service_actions


def recommend_payload(payload: dict[str, Any]) -> dict[str, Any]:
    return recommend_startup_service_actions(payload)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Recommend startup service actions from health-score output JSON.")
    parser.add_argument("--input", required=True, type=Path, help="Path to one customer object or an array of objects.")
    parser.add_argument("--output", required=True, type=Path, help="Path for the recommendation JSON output.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    with args.input.open("r", encoding="utf-8-sig") as handle:
        raw = json.load(handle)

    if isinstance(raw, list):
        result = [recommend_startup_service_actions(item) for item in raw]
    elif isinstance(raw, dict):
        result = recommend_startup_service_actions(raw)
    else:
        raise ValueError("Input JSON must be a customer object or an array of customer objects.")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
