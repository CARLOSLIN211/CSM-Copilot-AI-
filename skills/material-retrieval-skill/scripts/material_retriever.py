"""Retrieve linked CSM materials for upstream service action recommendations."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

try:
    from material_mapping import (
        PRIORITY_SCORE,
        RENEWAL_STAGE_KEYWORDS,
        SCENARIO_MAPPINGS,
        STARTUP_STAGE_KEYWORDS,
    )
except ImportError:  # pragma: no cover - package import fallback
    from .material_mapping import (
        PRIORITY_SCORE,
        RENEWAL_STAGE_KEYWORDS,
        SCENARIO_MAPPINGS,
        STARTUP_STAGE_KEYWORDS,
    )


INVALID_URL_VALUES = {"", "none", "null", "暂无", "无", "待补充", "鲲鲲链接同步获取"}
URL_PATTERN = re.compile(r"^https?://", re.IGNORECASE)
FIELD_PATTERN = re.compile(r"^-\s*([^：:]+)[：:]\s*(.*)$")


def recommend_materials(service_recommendation_result: Any, knowledge_base: Any = None) -> dict[str, Any]:
    """Return CSM-ready material recommendations grouped by service action."""
    payload = _parse_service_result(service_recommendation_result)
    materials = _parse_knowledge_base(knowledge_base)
    linked_materials = [material for material in materials if _is_valid_url(material.get("material_url"))]
    customer_stage = _normalize_stage(payload.get("customer_stage"))
    actions = payload.get("service_recommendations", [])

    action_outputs: list[dict[str, Any]] = []
    unmatched_actions: list[dict[str, str]] = []
    all_scopes: list[str] = []
    stage_notes: list[str] = []

    for action in actions:
        scope, effective_stage, note = _retrieval_scope(customer_stage, action)
        all_scopes.extend(scope)
        if note and note not in stage_notes:
            stage_notes.append(note)
        matched = _rank_materials_for_action(action, linked_materials, scope, effective_stage)
        selected = [item for item in matched if item["match_score"] >= 45][:5]
        if not selected and matched:
            selected = matched[:2]
            for item in selected:
                item["match_level"] = "弱匹配"
                item["recommend_reason"] = f"未找到45分以上材料，该资料是当前知识库中最接近“{action['action_name']}”的有链接材料。"

        if selected:
            action_outputs.append(
                {
                    "action_name": action["action_name"],
                    "action_priority": action.get("priority", ""),
                    "action_reason": action.get("reason", ""),
                    "matched_materials": selected[:5],
                }
            )
        else:
            unmatched_actions.append(
                {
                    "action_name": action["action_name"],
                    "reason": "知识库中未找到足够匹配且带链接的材料",
                    "suggestion": "建议补充对应资料或人工确认",
                }
            )

    result = {
        "customer_name": payload.get("customer_name", ""),
        "customer_stage": customer_stage,
        "material_recommendation_summary": {
            "total_actions": len(actions),
            "total_materials": sum(len(item["matched_materials"]) for item in action_outputs),
            "retrieval_scope": _unique(all_scopes),
            "note": "；".join(stage_notes) if stage_notes else "本次根据服务动作推荐结果匹配材料",
        },
        "action_materials": action_outputs,
        "unmatched_actions": unmatched_actions,
    }
    result["markdown"] = _to_markdown(result)
    return result


def _parse_service_result(raw: Any) -> dict[str, Any]:
    if isinstance(raw, (str, Path)):
        text_or_path = str(raw)
        if _looks_like_existing_path(text_or_path):
            text_or_path = Path(text_or_path).read_text(encoding="utf-8")
        try:
            raw = json.loads(text_or_path)
        except json.JSONDecodeError:
            return _parse_service_markdown(text_or_path)

    if isinstance(raw, list):
        return {"customer_name": "", "customer_stage": "未知", "service_recommendations": [_normalize_action(item) for item in raw]}

    if not isinstance(raw, dict):
        raise TypeError("service_recommendation_result must be dict, list, JSON text, Markdown text, or a file path")

    actions = (
        raw.get("service_recommendations")
        or raw.get("service_suggestions")
        or raw.get("trigger_action_items")
        or raw.get("recommendations")
        or []
    )
    if not isinstance(actions, list):
        actions = []

    return {
        "customer_name": raw.get("customer_name", ""),
        "customer_stage": raw.get("customer_stage") or raw.get("customer_stage_desc") or "未知",
        "customer_type": raw.get("customer_type") or raw.get("display_customer_type") or "",
        "service_recommendations": [_normalize_action(action) for action in actions],
    }


def _parse_service_markdown(text: str) -> dict[str, Any]:
    customer_name = _first_markdown_value(text, ["客户名称", "客户"])
    customer_stage = _first_markdown_value(text, ["客户阶段", "客户周期", "阶段"])
    actions: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    for raw_line in text.splitlines():
        line = raw_line.strip()
        action_match = re.search(r"(?:服务动作|动作|推荐动作)[：:]\s*(.+)", line)
        if action_match:
            if current:
                actions.append(_normalize_action(current))
            current = {"action_name": action_match.group(1).strip()}
            continue
        if not current:
            continue
        for key, target in (
            ("推荐原因", "reason"),
            ("原因", "reason"),
            ("触发指标", "trigger_indicators"),
            ("材料需求", "material_needs"),
            ("需要材料", "material_needs"),
            ("优先级", "priority"),
        ):
            if line.startswith(key):
                value = re.split(r"[：:]", line, maxsplit=1)[-1].strip()
                current[target] = _split_terms(value) if target in {"trigger_indicators", "material_needs"} else value
                break
    if current:
        actions.append(_normalize_action(current))

    return {
        "customer_name": customer_name,
        "customer_stage": customer_stage or "未知",
        "service_recommendations": actions,
    }


def _first_markdown_value(text: str, labels: list[str]) -> str:
    for label in labels:
        match = re.search(rf"{re.escape(label)}[：:]\s*(.+)", text)
        if match:
            return match.group(1).strip()
    return ""


def _normalize_action(action: Any) -> dict[str, Any]:
    if not isinstance(action, dict):
        action = {"action_name": str(action)}
    action_name = (
        action.get("action_name")
        or action.get("recommended_action")
        or action.get("action")
        or action.get("name")
        or ""
    )
    materials = action.get("material_needs") or action.get("materials") or action.get("materials_to_prepare") or []
    return {
        "action_name": str(action_name),
        "action_type": str(action.get("action_type") or ""),
        "priority": str(action.get("priority") or ""),
        "reason": str(action.get("reason") or action.get("customer_situation") or ""),
        "trigger_indicators": _ensure_list(action.get("trigger_indicators") or action.get("trigger_indicator") or []),
        "expected_goal": str(action.get("expected_goal") or action.get("expected_output") or ""),
        "material_needs": _ensure_list(materials),
    }


def _parse_knowledge_base(raw: Any) -> list[dict[str, Any]]:
    if raw is None:
        return []
    if isinstance(raw, list):
        return [_normalize_material(item) for item in raw if isinstance(item, dict)]
    if isinstance(raw, dict):
        candidates = raw.get("materials") or raw.get("records") or raw.get("data") or []
        return [_normalize_material(item) for item in candidates if isinstance(item, dict)]

    text = str(raw)
    if _looks_like_existing_path(text):
        path = Path(text)
        text = path.read_text(encoding="utf-8")

    table_materials = _parse_markdown_table(text)
    chunk_materials = _parse_chunked_materials(text)
    by_id = {item["id"]: item for item in table_materials if item.get("id")}
    for chunk in chunk_materials:
        material_id = chunk.get("id")
        if material_id and material_id in by_id:
            merged = dict(by_id[material_id])
            merged.update({key: value for key, value in chunk.items() if value not in ("", [], None)})
            by_id[material_id] = merged
        elif material_id:
            by_id[material_id] = chunk
    if by_id:
        return [_normalize_material(item) for item in by_id.values()]
    return [_normalize_material(item) for item in chunk_materials]


def _parse_markdown_table(text: str) -> list[dict[str, Any]]:
    lines = [line.strip() for line in text.splitlines() if line.strip().startswith("|")]
    if len(lines) < 3:
        return []
    header = [_clean_cell(cell) for cell in _split_table_row(lines[0])]
    records: list[dict[str, Any]] = []
    for line in lines[2:]:
        cells = [_clean_cell(cell) for cell in _split_table_row(line)]
        if len(cells) != len(header):
            continue
        row = dict(zip(header, cells, strict=True))
        if not row.get("ID"):
            continue
        records.append(
            {
                "id": row.get("ID", ""),
                "applicable_stage": row.get("适用周期", ""),
                "material_group": row.get("资料组", ""),
                "material_name": row.get("资料名称", ""),
                "material_type": row.get("资料类型", ""),
                "service_scenario": row.get("服务场景", ""),
                "trigger_conditions": "",
                "material_url": row.get("资料链接", ""),
                "link_status": row.get("链接状态", ""),
                "priority": row.get("优先级", ""),
                "keywords": _split_terms(row.get("关键词", "")),
            }
        )
    return records


def _split_table_row(line: str) -> list[str]:
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    cells: list[str] = []
    current: list[str] = []
    escaped = False
    for char in line:
        if char == "\\" and not escaped:
            escaped = True
            current.append(char)
            continue
        if char == "|" and not escaped:
            cells.append("".join(current))
            current = []
            continue
        escaped = False
        current.append(char)
    cells.append("".join(current))
    return cells


def _parse_chunked_materials(text: str) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    blocks = re.split(r"(?m)^##\s+", text)
    for block in blocks:
        fields: dict[str, str] = {}
        for line in block.splitlines():
            match = FIELD_PATTERN.match(line.strip())
            if match:
                fields[match.group(1).strip()] = match.group(2).strip()
        if "ID" not in fields:
            continue
        records.append(
            {
                "id": fields.get("ID", ""),
                "applicable_stage": fields.get("适用周期", ""),
                "material_group": fields.get("资料组", ""),
                "material_name": fields.get("资料名称", ""),
                "material_type": fields.get("资料类型", ""),
                "service_scenario": fields.get("服务场景", ""),
                "trigger_conditions": fields.get("推荐触发条件", ""),
                "material_url": fields.get("资料链接", ""),
                "link_status": fields.get("链接状态", ""),
                "priority": fields.get("优先级", ""),
                "keywords": _split_terms(fields.get("关键词", "")),
            }
        )
    return records


def _normalize_material(material: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(material.get("id") or material.get("ID") or ""),
        "applicable_stage": _normalize_stage(material.get("applicable_stage") or material.get("适用周期") or ""),
        "material_group": str(material.get("material_group") or material.get("资料组") or ""),
        "material_name": str(material.get("material_name") or material.get("资料名称") or ""),
        "material_type": str(material.get("material_type") or material.get("资料类型") or ""),
        "service_scenario": str(material.get("service_scenario") or material.get("服务场景") or ""),
        "trigger_conditions": str(material.get("trigger_conditions") or material.get("推荐触发条件") or ""),
        "material_url": str(material.get("material_url") or material.get("资料链接") or ""),
        "link_status": str(material.get("link_status") or material.get("链接状态") or ""),
        "priority": str(material.get("priority") or material.get("优先级") or "中"),
        "keywords": _ensure_list(material.get("keywords") or material.get("关键词") or []),
    }


def _rank_materials_for_action(
    action: dict[str, Any],
    materials: list[dict[str, Any]],
    scope: list[str],
    effective_stage: str,
) -> list[dict[str, Any]]:
    scored: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for material in materials:
        if material["applicable_stage"] not in scope:
            continue
        key = (material["material_name"], material["material_url"])
        if key in seen:
            continue
        seen.add(key)
        score, evidence = _score_material(action, material, effective_stage)
        if score <= 0:
            continue
        level = "强匹配" if score >= 75 else "中匹配" if score >= 55 else "弱匹配"
        scored.append(
            {
                "material_id": material["id"],
                "material_name": material["material_name"],
                "material_group": material["material_group"],
                "material_url": material["material_url"],
                "applicable_stage": material["applicable_stage"],
                "material_type": material["material_type"],
                "service_scenario": material["service_scenario"],
                "link_status": material["link_status"],
                "match_score": score,
                "match_level": level,
                "recommend_reason": _recommend_reason(action, material, evidence),
                "usage_suggestion": _usage_suggestion(action, material),
            }
        )
    return sorted(scored, key=lambda item: (-item["match_score"], item["material_group"], item["material_name"]))


def _score_material(action: dict[str, Any], material: dict[str, Any], effective_stage: str) -> tuple[int, list[str]]:
    evidence: list[str] = []
    score = _stage_score(material["applicable_stage"], effective_stage)
    if score:
        evidence.append("适用周期匹配")

    action_score, action_evidence = _action_score(action, material)
    score += action_score
    evidence.extend(action_evidence)

    trigger_score, trigger_evidence = _trigger_score(action, material)
    score += trigger_score
    evidence.extend(trigger_evidence)

    type_score = _material_type_score(action, material)
    score += type_score
    if type_score:
        evidence.append("材料类型匹配")

    priority_score = PRIORITY_SCORE.get(material.get("priority", ""), 6)
    score += priority_score
    evidence.append(f"资料优先级{material.get('priority') or '中'}")
    return min(score, 100), evidence


def _stage_score(material_stage: str, effective_stage: str) -> int:
    if material_stage == effective_stage:
        return 30
    if material_stage == "全周期":
        return 20
    if effective_stage == "全周期" and material_stage == "全周期":
        return 30
    return 0


def _action_score(action: dict[str, Any], material: dict[str, Any]) -> tuple[int, list[str]]:
    text = _action_text(action)
    material_text = _material_text(material)
    primary_text = f"{action.get('action_name', '')} {action.get('action_type', '')}"
    primary_mappings = _matched_mappings(primary_text)
    mappings = primary_mappings or _matched_mappings(text)
    for mapping_name, mapping in mappings:
        preferred_groups = _ensure_list(mapping.get("preferred_material_groups"))
        preferred_names = _ensure_list(mapping.get("preferred_material_names"))
        aliases = _ensure_list(mapping.get("aliases"))
        keywords = _ensure_list(mapping.get("keywords"))
        if material["material_name"] in preferred_names:
            return 30, [f"命中场景映射：{mapping_name}"]
        if material["material_group"] in preferred_groups:
            return 30, [f"命中场景映射：{mapping_name}"]
        if any(term and term in material["service_scenario"] for term in aliases + keywords):
            return 30, [f"服务场景匹配：{mapping_name}"]
    if primary_mappings:
        return (10, ["存在弱相关文本重合"]) if _weak_overlap(text, material_text) else (0, [])
    overlap = _keyword_overlap(_terms_from_action(action), _material_terms(material))
    if overlap >= 2:
        return 20, [f"关键词匹配：{overlap}个"]
    if _weak_overlap(text, material_text):
        return 10, ["存在弱相关文本重合"]
    return 0, []


def _trigger_score(action: dict[str, Any], material: dict[str, Any]) -> tuple[int, list[str]]:
    trigger_text = " ".join(action.get("trigger_indicators", []))
    trigger_terms = _split_terms(trigger_text)
    condition_text = f"{material['trigger_conditions']} {material['service_scenario']}"
    if trigger_terms and any(term and term in condition_text for term in trigger_terms):
        return 20, ["触发条件匹配"]
    overlap = _keyword_overlap(trigger_terms, _material_terms(material))
    if overlap:
        return 10, ["触发指标与关键词匹配"]
    return 0, []


def _material_type_score(action: dict[str, Any], material: dict[str, Any]) -> int:
    needs = action.get("material_needs", [])
    if not needs:
        return 0
    haystack = f"{material['material_type']} {material['material_group']} {material['material_name']}"
    return 10 if any(need and need in haystack for need in needs) else 0


def _retrieval_scope(customer_stage: str, action: dict[str, Any]) -> tuple[list[str], str, str]:
    if customer_stage == "启动期":
        return ["启动期", "全周期"], "启动期", ""
    if customer_stage == "续费期":
        return ["续费期", "全周期"], "续费期", ""
    inferred = _infer_stage(action)
    if inferred == "启动期":
        return ["启动期", "全周期"], "启动期", ""
    if inferred == "续费期":
        return ["续费期", "全周期"], "续费期", ""
    return ["全周期"], "全周期", "阶段不明确，建议补充客户阶段"


def _infer_stage(action: dict[str, Any]) -> str:
    text = _action_text(action)
    if any(keyword in text for keyword in STARTUP_STAGE_KEYWORDS):
        return "启动期"
    if any(keyword in text for keyword in RENEWAL_STAGE_KEYWORDS):
        return "续费期"
    for _, mapping in _matched_mappings(text):
        stage = str(mapping.get("applicable_stage") or "")
        if stage in {"启动期", "续费期"}:
            return stage
    return "未知"


def _matched_mappings(text: str) -> list[tuple[str, dict[str, object]]]:
    matched: list[tuple[str, dict[str, object]]] = []
    for name, mapping in SCENARIO_MAPPINGS.items():
        candidates = [name] + _ensure_list(mapping.get("aliases")) + _ensure_list(mapping.get("keywords"))
        if any(candidate and candidate in text for candidate in candidates):
            matched.append((name, mapping))
    return matched


def _action_text(action: dict[str, Any]) -> str:
    return " ".join(
        [
            action.get("action_name", ""),
            action.get("action_type", ""),
            action.get("reason", ""),
            action.get("expected_goal", ""),
            " ".join(action.get("trigger_indicators", [])),
            " ".join(action.get("material_needs", [])),
        ]
    )


def _material_text(material: dict[str, Any]) -> str:
    return " ".join(
        [
            material.get("material_group", ""),
            material.get("material_name", ""),
            material.get("material_type", ""),
            material.get("service_scenario", ""),
            material.get("trigger_conditions", ""),
            " ".join(material.get("keywords", [])),
        ]
    )


def _terms_from_action(action: dict[str, Any]) -> list[str]:
    terms = _split_terms(_action_text(action))
    for _, mapping in _matched_mappings(_action_text(action)):
        terms.extend(_ensure_list(mapping.get("keywords")))
        terms.extend(_ensure_list(mapping.get("aliases")))
    return _unique([term for term in terms if len(term.strip()) >= 2])


def _material_terms(material: dict[str, Any]) -> list[str]:
    terms = []
    terms.extend(_ensure_list(material.get("keywords")))
    terms.extend(_split_terms(material.get("material_group", "")))
    terms.extend(_split_terms(material.get("material_name", "")))
    terms.extend(_split_terms(material.get("service_scenario", "")))
    terms.extend(_split_terms(material.get("trigger_conditions", "")))
    terms.extend(_split_terms(material.get("material_type", "")))
    return _unique([term for term in terms if len(term.strip()) >= 2])


def _keyword_overlap(left: list[str], right: list[str]) -> int:
    right_text = " ".join(right)
    return sum(1 for term in _unique(left) if term and term in right_text)


def _weak_overlap(left_text: str, right_text: str) -> bool:
    for term in _split_terms(left_text):
        if len(term) >= 3 and term in right_text:
            return True
    return False


def _recommend_reason(action: dict[str, Any], material: dict[str, Any], evidence: list[str]) -> str:
    reason = "、".join(_unique(evidence[:4]))
    if not reason:
        reason = "与当前服务动作存在相关性"
    return f"该资料适合用于“{action['action_name']}”：{reason}。"


def _usage_suggestion(action: dict[str, Any], material: dict[str, Any]) -> str:
    if "复盘" in material["service_scenario"] or "QBR" in material["service_scenario"]:
        return "建议结合客户实际运行数据替换案例内容，用于复盘汇报或续费价值证明。"
    if "报价" in material["service_scenario"]:
        return "建议作为商务报价参考，使用前确认客户版本、账号规模和合同口径。"
    if "需求" in material["service_scenario"] or "首场景" in material["service_scenario"]:
        return "建议作为需求收集和首场景推进模板，补齐负责人、时间节点和验收标准。"
    if "竞品" in _material_text(material) or "降价" in _material_text(material):
        return "建议提炼其中的话术和案例，用于处理续费异议和客户风险沟通。"
    if "运维" in material["service_scenario"] or "异常" in material["service_scenario"]:
        return "建议用于排查异常应用、明确治理优先级，并同步给客户技术负责人。"
    return "建议按当前服务动作场景挑选关键段落或模板，整理后直接给 CSM 使用。"


def _to_markdown(result: dict[str, Any]) -> str:
    lines = [
        "# 服务资料推荐结果",
        "",
        f"客户名称：{result.get('customer_name', '')}",
        f"客户阶段：{result.get('customer_stage', '')}",
        f"检索范围：{' + '.join(result['material_recommendation_summary'].get('retrieval_scope', []))}",
        "",
    ]
    for index, action in enumerate(result.get("action_materials", []), start=1):
        lines.extend([f"## 动作{index}：{action['action_name']}", "", f"推荐原因：{action.get('action_reason', '')}", "", "### 推荐材料", ""])
        for material_index, material in enumerate(action["matched_materials"], start=1):
            lines.extend(
                [
                    f"{material_index}. {material['material_name']}",
                    f"- 链接：{material['material_url']}",
                    f"- 适用周期：{material['applicable_stage']}",
                    f"- 资料类型：{material['material_type']}",
                    f"- 匹配度：{material['match_level']}，{material['match_score']}分",
                    f"- 推荐理由：{material['recommend_reason']}",
                    f"- 使用建议：{material['usage_suggestion']}",
                    "",
                ]
            )
    if result.get("unmatched_actions"):
        lines.extend(["## 未匹配动作", ""])
        for item in result["unmatched_actions"]:
            lines.append(f"- {item['action_name']}：{item['reason']}；{item['suggestion']}")
    return "\n".join(lines).rstrip() + "\n"


def _normalize_stage(value: Any) -> str:
    text = str(value or "")
    if "启动" in text:
        return "启动期"
    if "续费" in text:
        return "续费期"
    if "全周期" in text:
        return "全周期"
    return "未知"


def _looks_like_existing_path(value: str) -> bool:
    if "\n" in value or "\r" in value or len(value) > 260:
        return False
    try:
        return Path(value).exists()
    except OSError:
        return False


def _is_valid_url(value: Any) -> bool:
    text = str(value or "").strip()
    return text.lower() not in INVALID_URL_VALUES and bool(URL_PATTERN.match(text))


def _ensure_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        output: list[str] = []
        for item in value:
            if isinstance(item, dict):
                output.append(str(item.get("material_name") or item.get("name") or item))
            else:
                output.extend(_split_terms(str(item)))
        return _unique([item for item in output if item])
    if isinstance(value, tuple | set):
        return _ensure_list(list(value))
    return _split_terms(str(value))


def _split_terms(value: str) -> list[str]:
    if not value:
        return []
    normalized = value.replace("\\|", "|")
    parts = re.split(r"[、,，;/；\n\r\t]+", normalized)
    return _unique([part.strip() for part in parts if part.strip()])


def _clean_cell(value: str) -> str:
    return value.strip().replace("\\|", "|")


def _unique(values: list[str]) -> list[str]:
    output: list[str] = []
    seen: set[str] = set()
    for value in values:
        if value not in seen:
            seen.add(value)
            output.append(value)
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description="Retrieve CSM materials for service action recommendations.")
    parser.add_argument("--input", required=True, help="Path to service action recommendation JSON or Markdown.")
    parser.add_argument("--knowledge-base", required=True, help="Path to CSM material knowledge base Markdown.")
    parser.add_argument("--output", required=True, help="Path to write recommendation JSON.")
    args = parser.parse_args()

    result = recommend_materials(Path(args.input), knowledge_base=Path(args.knowledge_base))
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
