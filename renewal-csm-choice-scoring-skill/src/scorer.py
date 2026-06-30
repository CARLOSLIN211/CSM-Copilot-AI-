"""Deterministic scoring for CSM renewal choice-question answers."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any


RULES_PATH = Path(__file__).resolve().parents[1] / "config" / "scoring_rules.json"


def score_csm_choices(input_data: dict[str, Any]) -> dict[str, Any]:
    """Score CSM choice answers and return the csm_choice_score output dict."""
    rules = _load_rules()
    result = _base_result(input_data, rules)
    answers = input_data.get("answers") if isinstance(input_data, dict) else None

    if not isinstance(input_data, dict):
        result["warnings"].append("input_data: 输入必须为 dict，已按空输入处理")
        result["is_valid"] = False
        answers = {}
    elif not isinstance(answers, dict):
        result["warnings"].append(rules["warnings"]["missing_required"].format(field="answers"))
        result["missing_fields"].append("answers")
        result["is_valid"] = False
        answers = {}

    _validate_top_level(input_data if isinstance(input_data, dict) else {}, result, rules)

    for field_name, question_rules in rules["questions"].items():
        if field_name not in answers:
            _score_missing_question(field_name, question_rules, result, rules)
            continue

        answer = answers[field_name]
        if question_rules["type"] == "single":
            _score_single_question(field_name, answer, question_rules, result, rules)
        else:
            _score_multi_question(field_name, answer, question_rules, result, rules)

    result["score_100"] = _round2(
        sum(item["weighted_contribution"] for item in result["question_scores"].values())
    )
    result["weighted_score_10"] = _round2(result["score_100"] * rules["weighted_multiplier"])
    result["risk_tags"] = _dedupe(result["risk_tags"])
    result["missing_fields"] = _dedupe(result["missing_fields"])
    return result


@lru_cache(maxsize=1)
def _load_rules() -> dict[str, Any]:
    with RULES_PATH.open("r", encoding="utf-8") as file:
        return json.load(file)


def _base_result(input_data: Any, rules: dict[str, Any]) -> dict[str, Any]:
    data = input_data if isinstance(input_data, dict) else {}
    return {
        "organization_uuid": data.get("organization_uuid", ""),
        "organization_name": data.get("organization_name", ""),
        "stage": data.get("stage", ""),
        "dimension": rules["dimension"],
        "score_100": 0.0,
        "weighted_score_10": 0.0,
        "question_scores": {},
        "risk_tags": [],
        "warnings": [],
        "missing_fields": [],
        "is_valid": True,
    }


def _validate_top_level(
    input_data: dict[str, Any],
    result: dict[str, Any],
    rules: dict[str, Any],
) -> None:
    for field_name in ["organization_uuid", "organization_name", "stage", "answers"]:
        if _is_missing(input_data.get(field_name)):
            result["missing_fields"].append(field_name)
            result["warnings"].append(rules["warnings"]["missing_required"].format(field=field_name))
            result["is_valid"] = False

    stage = input_data.get("stage")
    if not _is_missing(stage) and stage != rules["stage"]:
        result["warnings"].append(rules["warnings"]["invalid_stage"].format(value=stage))
        result["is_valid"] = False


def _score_missing_question(
    field_name: str,
    question_rules: dict[str, Any],
    result: dict[str, Any],
    rules: dict[str, Any],
) -> None:
    score = rules["default_missing_score"]
    result["missing_fields"].append(field_name)
    result["warnings"].append(rules["warnings"]["missing_field"].format(field=field_name))
    _add_question_score(result, field_name, "unknown", score, question_rules["weight"])


def _score_single_question(
    field_name: str,
    answer: Any,
    question_rules: dict[str, Any],
    result: dict[str, Any],
    rules: dict[str, Any],
) -> None:
    option = question_rules["options"].get(answer) if isinstance(answer, str) else None
    if option is None:
        score = rules["default_invalid_score"]
        result["warnings"].append(
            rules["warnings"]["invalid_single_option"].format(field=field_name, value=answer)
        )
        result["is_valid"] = False
        _add_question_score(result, field_name, answer, score, question_rules["weight"])
        return

    score = option["score"]
    result["risk_tags"].append(option["tag"])
    _add_question_score(result, field_name, answer, score, question_rules["weight"])


def _score_multi_question(
    field_name: str,
    answer: Any,
    question_rules: dict[str, Any],
    result: dict[str, Any],
    rules: dict[str, Any],
) -> None:
    if not isinstance(answer, list):
        score = rules["default_invalid_score"]
        result["warnings"].append(rules["warnings"]["invalid_multi_shape"].format(field=field_name))
        result["is_valid"] = False
        _add_question_score(result, field_name, answer, score, question_rules["weight"])
        return

    valid_options = set(question_rules["options"])
    invalid_values = [value for value in answer if value not in valid_options]
    if invalid_values:
        score = rules["default_invalid_score"]
        for value in invalid_values:
            result["warnings"].append(
                rules["warnings"]["invalid_multi_option"].format(field=field_name, value=value)
            )
        result["is_valid"] = False
        _add_question_score(result, field_name, answer, score, question_rules["weight"])
        return

    selected = list(dict.fromkeys(answer))
    positives = [value for value in selected if value in question_rules["positive_options"]]
    effective_selected = [value for value in selected if value != "unknown"] if len(selected) > 1 else selected

    if positives and "no_opportunity" in selected:
        result["warnings"].append(rules["warnings"]["upsell_conflict"])
    if "unknown" in selected and len(selected) > 1:
        result["warnings"].append(rules["warnings"]["upsell_unknown_conflict"])

    score = _score_upsell_signals(effective_selected, positives, question_rules)
    if positives:
        result["risk_tags"].append(question_rules["opportunity_detected_tag"])

    for value in effective_selected:
        tag = question_rules["options"][value].get("tag")
        if tag:
            result["risk_tags"].append(tag)

    _add_question_score(result, field_name, selected, score, question_rules["weight"])


def _score_upsell_signals(
    effective_selected: list[str],
    positives: list[str],
    question_rules: dict[str, Any],
) -> int:
    positive_count = len(positives)
    if positive_count:
        for rule in question_rules["positive_score_rules"]:
            if positive_count >= rule["min_count"]:
                return rule["score"]
    if not effective_selected:
        return question_rules["empty_score"]
    if effective_selected == ["no_opportunity"]:
        return question_rules["only_no_opportunity_score"]
    if effective_selected == ["unknown"]:
        return question_rules["only_unknown_score"]
    return question_rules["empty_score"]


def _add_question_score(
    result: dict[str, Any],
    field_name: str,
    answer: Any,
    score: float,
    weight: float,
) -> None:
    result["question_scores"][field_name] = {
        "answer": answer,
        "score": _round2(score),
        "weight": weight,
        "weighted_contribution": _round2(score * weight),
    }


def _is_missing(value: Any) -> bool:
    return value is None or value == ""


def _round2(value: float) -> float:
    return round(float(value) + 1e-12, 2)


def _dedupe(values: list[Any]) -> list[Any]:
    deduped: list[Any] = []
    for value in values:
        if value not in deduped:
            deduped.append(value)
    return deduped
