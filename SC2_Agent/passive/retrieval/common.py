"""Configuration shared by retrieval backends."""

from __future__ import annotations

import os
from pathlib import Path

DEFAULT_TOP_K = 6
DEFAULT_MAX_CHARS = 12000


def project_root() -> Path:
    return Path(__file__).resolve().parents[3]


def rag_root(explicit: str | Path | None = None) -> Path:
    return Path(explicit or os.environ.get("SC2_RAG_ROOT") or project_root() / "rag_store")


def embed_base_url(explicit: str | None = None) -> str:
    return explicit or os.environ.get("SC2_EMBED_BASE_URL", "http://127.0.0.1:8001/v1")


def embed_model(explicit: str | None = None) -> str:
    return explicit or os.environ.get("SC2_EMBED_MODEL", "Qwen3-Embedding-8B")


def env_int(name: str, default: int, *, minimum: int = 1) -> int:
    try:
        return max(minimum, int(os.environ.get(name, default)))
    except (TypeError, ValueError):
        return default

