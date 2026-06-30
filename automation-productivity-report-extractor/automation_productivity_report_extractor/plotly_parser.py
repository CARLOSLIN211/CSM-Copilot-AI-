"""Helpers for reading Plotly and JavaScript data embedded in static HTML."""

from __future__ import annotations

import base64
import json
import math
import re
import struct
from typing import Any

_DTYPE_FORMATS = {
    "f8": "d",
    "float64": "d",
    "f4": "f",
    "float32": "f",
    "i1": "b",
    "int8": "b",
    "u1": "B",
    "uint8": "B",
    "i2": "h",
    "int16": "h",
    "u2": "H",
    "uint16": "H",
    "i4": "i",
    "int32": "i",
    "u4": "I",
    "uint32": "I",
    "i8": "q",
    "int64": "q",
    "u8": "Q",
    "uint64": "Q",
}


def parse_report_scripts(html: str, warnings: list[str] | None = None) -> dict[str, Any]:
    """Extract known JS variables and Plotly.newPlot calls from report HTML."""
    warnings = warnings if warnings is not None else []
    variables: dict[str, Any] = {}
    for name in ("fig_mon_dur", "fig_mon_count", "fig_trend", "detailPieData", "ganttData", "boxData"):
        value = extract_js_variable(html, name, warnings)
        if value is not None:
            variables[name] = value
    plots = extract_plotly_plots(html, variables, warnings)
    return {"variables": variables, "plots": plots}


def extract_js_variable(html: str, name: str, warnings: list[str] | None = None) -> Any:
    """Return a decoded value from a `var/let/const name = ...` assignment."""
    warnings = warnings if warnings is not None else []
    match = re.search(rf"\b(?:var|let|const)\s+{re.escape(name)}\s*=\s*", html)
    if not match:
        return None
    try:
        value, _ = _decode_json_prefix(html[match.end():].lstrip())
        return normalize_plotly_value(value)
    except Exception as exc:  # noqa: BLE001 - parser must not fail whole extraction
        warnings.append(f"解析 JS 变量 {name} 失败: {exc}")
        return None


def extract_plotly_plots(
    html: str,
    variables: dict[str, Any] | None = None,
    warnings: list[str] | None = None,
) -> dict[str, dict[str, Any]]:
    """Parse Plotly.newPlot calls without executing JavaScript."""
    variables = variables or {}
    warnings = warnings if warnings is not None else []
    plots: dict[str, dict[str, Any]] = {}
    marker = "Plotly.newPlot("
    start = 0
    while True:
        index = html.find(marker, start)
        if index == -1:
            break
        args_text, end = _balanced_inside(html, index + len(marker) - 1)
        start = end
        if not args_text:
            continue
        args = _split_top_level(args_text)
        if len(args) < 2:
            continue
        chart_id = _literal_string(args[0])
        if not chart_id:
            continue
        try:
            data = _resolve_js_arg(args[1], variables)
            layout = _resolve_js_arg(args[2], variables) if len(args) > 2 else None
            if isinstance(data, dict) and "data" in data:
                layout = data.get("layout", layout)
                data = data.get("data")
            plots[chart_id] = {
                "data": normalize_plotly_value(data),
                "layout": normalize_plotly_value(layout),
            }
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"解析 Plotly 图表 {chart_id} 失败: {exc}")
    return plots


def normalize_plotly_value(value: Any) -> Any:
    """Recursively decode Plotly typed-array payloads and replace non-finite values."""
    if isinstance(value, dict):
        if set(value) >= {"dtype", "bdata"}:
            return decode_bdata(value.get("bdata"), value.get("dtype"))
        return {key: normalize_plotly_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [normalize_plotly_value(item) for item in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def decode_bdata(bdata: str | None, dtype: str | None) -> list[Any]:
    """Decode Plotly typed-array JSON such as `{\"dtype\":\"f8\",\"bdata\":\"...\"}`."""
    if not bdata or not dtype:
        return []
    dtype_key = str(dtype).lower().lstrip("<>|")
    fmt = _DTYPE_FORMATS.get(dtype_key)
    if not fmt:
        raise ValueError(f"不支持的 Plotly bdata dtype: {dtype}")
    raw = base64.b64decode(bdata)
    size = struct.calcsize(fmt)
    if len(raw) % size:
        raise ValueError(f"bdata 长度无法按 {dtype} 对齐")
    count = len(raw) // size
    unpacked = struct.unpack("<" + fmt * count, raw)
    return [None if isinstance(item, float) and not math.isfinite(item) else item for item in unpacked]


def _decode_json_prefix(source: str) -> tuple[Any, int]:
    decoder = json.JSONDecoder(parse_constant=lambda _constant: None)
    return decoder.raw_decode(source)


def _balanced_inside(source: str, open_paren_index: int) -> tuple[str | None, int]:
    depth = 0
    quote: str | None = None
    escaped = False
    start = open_paren_index + 1
    for index in range(open_paren_index, len(source)):
        char = source[index]
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
            continue
        if char in {"'", '"', "`"}:
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return source[start:index], index + 1
    return None, len(source)


def _split_top_level(source: str) -> list[str]:
    parts: list[str] = []
    depth = 0
    quote: str | None = None
    escaped = False
    start = 0
    for index, char in enumerate(source):
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
            continue
        if char in {"'", '"', "`"}:
            quote = char
        elif char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
        elif char == "," and depth == 0:
            parts.append(source[start:index].strip())
            start = index + 1
    parts.append(source[start:].strip())
    return parts


def _literal_string(source: str) -> str | None:
    source = source.strip()
    if len(source) < 2 or source[0] not in {"'", '"'}:
        return None
    quote = source[0]
    end = source.rfind(quote)
    if end <= 0:
        return None
    return bytes(source[1:end], "utf-8").decode("unicode_escape")


def _resolve_js_arg(source: str, variables: dict[str, Any]) -> Any:
    source = source.strip()
    if re.fullmatch(r"[A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*", source):
        parts = source.split(".")
        value: Any = variables.get(parts[0])
        for part in parts[1:]:
            value = value.get(part) if isinstance(value, dict) else None
        return value
    value, _ = _decode_json_prefix(source)
    return value
