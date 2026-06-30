"""Yingdao automation productivity Excel report extractor."""

from __future__ import annotations

from typing import Any

__all__ = ["extract_excel_report", "compare_with_html_extract"]


def extract_excel_report(*args: Any, **kwargs: Any) -> dict:
    """Lazily import the extractor to keep `python -m ...extractor` warning-free."""
    from .extractor import extract_excel_report as _extract_excel_report

    return _extract_excel_report(*args, **kwargs)


def compare_with_html_extract(*args: Any, **kwargs: Any) -> dict:
    """Lazily import the validator helper."""
    from .validator import compare_with_html_extract as _compare_with_html_extract

    return _compare_with_html_extract(*args, **kwargs)
