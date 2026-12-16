"""Defense-in-depth checks for LLM/agent and REST free-form input.

Rejects null bytes, embedded script/handler patterns, and extreme nesting before DB writes.
Used by Pydantic models (ValueError → 422) and services (AppError → 400).
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

# script tags, inline handlers, javascript: URLs, and common embed vectors in free text / markdown.
_UNSAFE_MARKUP = re.compile(
    r"""
    <\s*script\b
    | </\s*script\s*>
    | javascript\s*:
    | vbscript\s*:
    | data\s*:\s*text/html
    | <\s*iframe\b
    | <\s*object\b
    | <\s*embed\b
    | \bon(?:load|error|click|mouse\w*|focus|blur|submit|input|change|key\w*|touch\w*)\s*=
    """,
    re.IGNORECASE | re.VERBOSE,
)

MAX_INPUT_DEPTH = 10


def check_safe_text(value: str, label: str = "Input") -> str:
    """Pydantic-friendly: raise ValueError on unsafe text. Returns the value unchanged when safe."""
    if "\x00" in value:
        raise ValueError(f"{label} must not contain null bytes.")
    if _UNSAFE_MARKUP.search(value):
        raise ValueError(f"{label} contains disallowed script or event-handler content.")
    return value


def require_safe_text(value: str, label: str = "Input") -> None:
    """Service-layer: raise AppError 400 on unsafe text."""
    from app.models import AppError

    try:
        check_safe_text(value, label)
    except ValueError as error:
        raise AppError("unsafe_input", str(error), 400) from error


def check_safe_depth(value: Any, *, max_depth: int = MAX_INPUT_DEPTH, label: str = "Input") -> Any:
    """Pydantic-friendly: walk nested dict/list structures; reject depth above `max_depth`."""
    _walk(value, depth=0, max_depth=max_depth, label=label, check_strings=False)
    return value


def require_safe_payload(value: Any, *, max_depth: int = MAX_INPUT_DEPTH, label: str = "Input") -> None:
    """Service-layer: depth cap plus safe-text on every nested string. Raises AppError 400."""
    from app.models import AppError

    try:
        _walk(value, depth=0, max_depth=max_depth, label=label, check_strings=True)
    except ValueError as error:
        raise AppError("unsafe_input", str(error), 400) from error


def _walk(value: Any, *, depth: int, max_depth: int, label: str, check_strings: bool) -> None:
    if depth > max_depth:
        raise ValueError(f"{label} is nested too deeply (max {max_depth} levels).")
    if isinstance(value, str):
        if check_strings:
            check_safe_text(value, label)
        return
    if isinstance(value, Mapping):
        for item in value.values():
            _walk(item, depth=depth + 1, max_depth=max_depth, label=label, check_strings=check_strings)
        return
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        for item in value:
            _walk(item, depth=depth + 1, max_depth=max_depth, label=label, check_strings=check_strings)
