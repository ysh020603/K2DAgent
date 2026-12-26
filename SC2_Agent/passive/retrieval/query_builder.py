"""Deterministic, strategy-neutral retrieval query construction."""

from __future__ import annotations

import json
from typing import Any, Mapping


def compact_named_counts(value: Any) -> str:
    if isinstance(value, Mapping):
        pairs = []
        for name, count in sorted(value.items(), key=lambda item: str(item[0])):
            try:
                number = int(count)
            except (TypeError, ValueError):
                continue
            if number:
                pairs.append(f"{name} x{number}")
        return ", ".join(pairs) or "(none)"
    if isinstance(value, (list, tuple, set)):
        values = []
        for item in value:
            if isinstance(item, Mapping):
                name = item.get("name") or item.get("unit") or item.get("entity")
                count = item.get("count", 1)
                if name:
                    values.append(f"{name} x{count}")
            elif item:
                values.append(str(item))
        return ", ".join(values) or "(none)"
    return str(value).strip() if value not in (None, "") else "(none)"


def compact_json(value: Any, max_chars: int = 6000) -> str:
    try:
        text = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    except (TypeError, ValueError):
        text = repr(value)
    return text if len(text) <= max_chars else text[: max_chars - 1] + "…"


def _first(mapping: Mapping[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in mapping and mapping[key] not in (None, "", [], {}):
            return mapping[key]
    return {}


def build_retrieval_query(*, event: dict, race: str, enemy_race: str) -> str:
    observation = event.get("structured_observation")
    if not isinstance(observation, Mapping):
        observation = event if isinstance(event, Mapping) else {}
    economy = observation.get("economy") or {}
    if not isinstance(economy, Mapping):
        economy = {"value": economy}

    own_units = _first(observation, "own_units", "own_completed_units")
    own_buildings = _first(observation, "own_buildings", "own_completed_buildings")
    own_all = _first(observation, "own_completed")
    own_upgrades = _first(observation, "own_upgrades", "completed_upgrades", "upgrades")
    enemy_units = _first(
        observation, "enemy_current_visible_units", "enemy_units", "enemy_observed_units"
    )
    enemy_buildings = _first(
        observation,
        "enemy_current_visible_buildings",
        "enemy_buildings",
        "enemy_observed_buildings",
    )
    enemy_all = _first(observation, "enemy_current_visible", "enemy_observed")
    queue = _first(
        event,
        "carry_over_uncommitted_tasks",
        "uncommitted_macro_queue",
    ) or _first(observation, "uncommitted_macro_queue", "own_active_queues")
    game_time = _first(observation, "time_seconds") or _first(event, "game_time_seconds")

    lines = [
        "StarCraft II macro decision.",
        f"Own race: {race or '(unknown)'}.",
        f"Opponent race: {enemy_race or '(unknown)'}.",
        f"Game time: {game_time or 0} seconds.",
        f"Own economy: {compact_json(economy, 1000)}.",
        f"Own units: {compact_named_counts(own_units)}.",
        f"Own buildings: {compact_named_counts(own_buildings)}.",
        f"Own observed entities: {compact_named_counts(own_all)}.",
        f"Own upgrades: {compact_named_counts(own_upgrades)}.",
        f"Observed enemy units: {compact_named_counts(enemy_units)}.",
        f"Observed enemy buildings: {compact_named_counts(enemy_buildings)}.",
        f"Observed enemy entities: {compact_named_counts(enemy_all)}.",
        f"Current uncommitted queue: {compact_named_counts(queue)}.",
        "",
        "Retrieve knowledge relevant to:",
        "our next development path,",
        "enemy threats and counters,",
        "technology prerequisites,",
        "production requirements,",
        "unit/building/upgrade costs,",
        "and near-term macro planning.",
    ]
    return "\n".join(lines)

