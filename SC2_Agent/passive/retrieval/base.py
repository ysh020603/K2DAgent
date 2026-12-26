"""Shared retrieval interface and deterministic evidence budget."""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Protocol, Sequence

RETRIEVAL_TOP_K = 6
RETRIEVAL_CONTEXT_MAX_CHARS = 12000


def _positive_env_int(name: str, default: int) -> int:
    try:
        value = int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default
    return value if value > 0 else default


def retrieval_top_k() -> int:
    """Return the shared runtime Top-K for all retrieval variants."""
    return _positive_env_int("SC2_RAG_TOP_K", RETRIEVAL_TOP_K)


def retrieval_context_max_chars() -> int:
    """Return the shared runtime evidence budget for all retrieval variants."""
    return _positive_env_int(
        "SC2_RAG_MAX_CHARS", RETRIEVAL_CONTEXT_MAX_CHARS
    )


class KnowledgeProvider(Protocol):
    source_name: str

    def bind(self, context: dict) -> None: ...

    def retrieve(self, query: str, *, top_k: int, max_chars: int) -> dict: ...


def serialized_chars(value: Dict[str, Any]) -> int:
    return len(json.dumps(value, ensure_ascii=False, sort_keys=True))


def apply_char_budget(
    ranked: Sequence[Dict[str, Any]],
    max_chars: int,
    *,
    text_key: str = "text",
) -> tuple[List[Dict[str, Any]], int]:
    """Take an in-order prefix; never skip a large result for a lower rank."""
    selected: List[Dict[str, Any]] = []
    used = 0
    for item in ranked:
        value = item.get(text_key)
        size = len(value) if isinstance(value, str) else serialized_chars(item)
        if used + size > max(0, int(max_chars)):
            break
        selected.append(item)
        used += size
    return selected, used

