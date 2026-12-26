"""Shared model transport limits; these do not alter strategic behavior."""

from __future__ import annotations

DEFAULT_LLM_TIMEOUT_SECONDS = 120.0
HIGH_LATENCY_LLM_TIMEOUT_SECONDS = 900.0
KIMI_LLM_TIMEOUT_SECONDS = 1800.0
LOCAL_QWEN3_LLM_TIMEOUT_SECONDS = 600.0
QWEN35_27B_LLM_TIMEOUT_SECONDS = 60.0


def timeout_for_model(model_key: str) -> float:
    """Allow observed high-latency endpoints to survive concurrent game load."""
    normalized = str(model_key or "").lower()
    if "kimi" in normalized:
        return KIMI_LLM_TIMEOUT_SECONDS
    if "qwen3.5-27b" in normalized or "qwen35-27b" in normalized:
        return QWEN35_27B_LLM_TIMEOUT_SECONDS
    if "local-qwen3-" in normalized:
        return LOCAL_QWEN3_LLM_TIMEOUT_SECONDS
    if "qwen3.5-35b-a3b" in normalized:
        return HIGH_LATENCY_LLM_TIMEOUT_SECONDS
    return DEFAULT_LLM_TIMEOUT_SECONDS


__all__ = [
    "DEFAULT_LLM_TIMEOUT_SECONDS",
    "HIGH_LATENCY_LLM_TIMEOUT_SECONDS",
    "KIMI_LLM_TIMEOUT_SECONDS",
    "LOCAL_QWEN3_LLM_TIMEOUT_SECONDS",
    "QWEN35_27B_LLM_TIMEOUT_SECONDS",
    "timeout_for_model",
]
