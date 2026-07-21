"""CLI for renewal CSM choice scoring."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .scorer import score_csm_choices


def main() -> None:
    parser = argparse.ArgumentParser(description="Score renewal CSM choice-question answers.")
    parser.add_argument("--input", required=True, help="Path to an input JSON object.")
    parser.add_argument("--output", required=True, help="Path to write the scoring result JSON.")
    args = parser.parse_args()

    input_path = Path(args.input)
    output_path = Path(args.output)
    with input_path.open("r", encoding="utf-8-sig") as file:
        payload = json.load(file)

    result = score_csm_choices(payload)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as file:
        json.dump(result, file, ensure_ascii=False, indent=2)
        file.write("\n")


if __name__ == "__main__":
    main()
