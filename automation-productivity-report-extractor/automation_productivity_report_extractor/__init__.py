"""Extract standardized JSON from Yingdao automation productivity reports."""

from __future__ import annotations

from typing import Any


__all__ = ["extract_report", "extract_report_from_file"]


def extract_report(html_content: str, metadata_override: dict | None = None) -> dict:
    from .extractor import extract_report as _extract_report

    return _extract_report(html_content, metadata_override)


def extract_report_from_file(html_path: str, metadata_override: dict | None = None) -> dict[str, Any]:
    from .extractor import extract_report_from_file as _extract_report_from_file

    return _extract_report_from_file(html_path, metadata_override)
