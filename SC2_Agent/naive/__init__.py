"""Naive SC2 macro decision agent and deterministic execution runtime."""

from sc2_runtime import ensure_bundled_python_sc2

ensure_bundled_python_sc2()

from .decision_agent import (
    MacroDecision,
    build_decision_messages,
    parse_decision_response,
)
__all__ = [
    "MacroDecision",
    "build_decision_messages",
    "parse_decision_response",
]
