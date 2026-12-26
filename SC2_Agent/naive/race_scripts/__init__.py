"""Load the single deterministic service script for the bot's own race."""

from __future__ import annotations

import importlib
from types import ModuleType

from sharpy.plans import BuildOrder


RACE_SCRIPT_MODULES = {
    "terran": "SC2_Agent.naive.race_scripts.terran",
    "protoss": "SC2_Agent.naive.race_scripts.protoss",
    "zerg": "SC2_Agent.naive.race_scripts.zerg",
}


def race_script_module_name(race: str) -> str:
    normalized = str(race or "").strip().lower()
    try:
        return RACE_SCRIPT_MODULES[normalized]
    except KeyError as exc:
        raise ValueError(f"Unsupported race service script: {race!r}") from exc


def load_race_script(race: str) -> ModuleType:
    module = importlib.import_module(race_script_module_name(race))
    context = getattr(module, "AUTOMATION_CONTEXT", None)
    factory = getattr(module, "create_race_plan", None)
    if not isinstance(context, str) or not context.strip():
        raise ValueError(f"Race script has no AUTOMATION_CONTEXT: {module.__name__}")
    if not callable(factory):
        raise ValueError(f"Race script has no create_race_plan(): {module.__name__}")
    return module


def automation_context_for_race(race: str) -> str:
    return str(load_race_script(race).AUTOMATION_CONTEXT).strip()


def create_race_plan(race: str) -> BuildOrder:
    module = load_race_script(race)
    result = module.create_race_plan()
    if not isinstance(result, BuildOrder):
        raise TypeError(f"Race script factory did not return BuildOrder: {module.__name__}")
    return result


__all__ = [
    "RACE_SCRIPT_MODULES",
    "automation_context_for_race",
    "create_race_plan",
    "load_race_script",
    "race_script_module_name",
]
