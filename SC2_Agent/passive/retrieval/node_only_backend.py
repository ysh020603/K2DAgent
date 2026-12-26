"""Observation-seeded entity cards with deliberately no graph access."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping

from SC2_Agent.naive.knowledge_tools.race_catalog import canonical_race_entity_name
from SC2_Agent.passive.retrieval.base import serialized_chars

from .common import project_root

FORBIDDEN_KEYS = {
    "relations",
    "tech_chain",
    "members",
    "unit_members",
    "building_members",
    "parents",
    "legacy_parents",
}

_STATIC_KEYS = {
    "name",
    "entity_type",
    "race",
    "description",
    "cost",
    "minerals",
    "gas",
    "supply",
    "time",
    "max_health",
    "max_shield",
    "max_energy",
    "start_energy",
    "armor",
    "sight",
    "speed",
    "speed_creep_mul",
    "size",
    "radius",
    "cargo_size",
    "cargo_capacity",
    "attributes",
    "attack_type",
    "weapons",
    "detection_range",
    "is_flying",
    "is_structure",
    "is_addon",
    "is_worker",
    "is_townhall",
    "accepts_addon",
    "needs_power",
    "needs_creep",
    "needs_geyser",
    "power_radius",
}

_ENEMY_KEYS = (
    "enemy_current_visible",
    "enemy_current_visible_units",
    "enemy_current_visible_buildings",
    "enemy_observed",
    "enemy_observed_units",
    "enemy_observed_buildings",
)
_OWN_KEYS = (
    "own_completed",
    "own_units",
    "own_buildings",
    "own_upgrades",
    "completed_upgrades",
    "upgrades",
    "own_under_construction",
)
_QUEUE_KEYS = ("uncommitted_macro_queue", "own_active_queues")


def _normalized(value: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value or "").lower())


def _names(value: Any) -> Iterable[str]:
    if isinstance(value, Mapping):
        for name, count in value.items():
            if isinstance(count, (int, float)) and count <= 0:
                continue
            if isinstance(count, Mapping):
                nested_name = count.get("name") or count.get("unit") or name
                if nested_name:
                    yield str(nested_name)
            else:
                yield str(name)
    elif isinstance(value, (list, tuple, set)):
        for item in value:
            if isinstance(item, Mapping):
                name = item.get("name") or item.get("unit") or item.get("entity")
                if name:
                    yield str(name)
            elif item:
                yield str(item)
    elif isinstance(value, str) and value.strip():
        yield value.strip()


def _strip_forbidden(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {
            key: _strip_forbidden(item)
            for key, item in value.items()
            if key not in FORBIDDEN_KEYS
        }
    if isinstance(value, list):
        return [_strip_forbidden(item) for item in value]
    if isinstance(value, tuple):
        return [_strip_forbidden(item) for item in value]
    return value


def _contains_forbidden(value: Any) -> bool:
    if isinstance(value, Mapping):
        return bool(FORBIDDEN_KEYS.intersection(value)) or any(
            _contains_forbidden(item) for item in value.values()
        )
    if isinstance(value, (list, tuple)):
        return any(_contains_forbidden(item) for item in value)
    return False


class NodeOnlyKnowledgeProvider:
    source_name = "structured_node_only_no_edges"

    def __init__(self, database_path: str | Path | None = None) -> None:
        self.database_path = Path(
            database_path
            or project_root() / "data_sc2_260901" / "data_base_sc2_260901.json"
        )
        payload = json.loads(self.database_path.read_text(encoding="utf-8"))
        self.nodes: Dict[str, Dict[str, Any]] = {}
        self.aliases: Dict[str, str] = {}
        for entity_type in ("Building", "Unit", "Upgrade"):
            for raw in payload.get(entity_type, []):
                name = str(raw.get("name") or "")
                if not name:
                    continue
                card = _strip_forbidden(
                    {key: value for key, value in raw.items() if key in _STATIC_KEYS}
                )
                card["name"] = name
                card["entity_type"] = entity_type
                self.nodes[name] = card
                self.aliases.setdefault(_normalized(name), name)
                for alias_key in ("unit_alias_name", "tech_alias_names", "normal_mode_name"):
                    aliases = raw.get(alias_key) or []
                    if isinstance(aliases, str):
                        aliases = [aliases]
                    for alias in aliases:
                        self.aliases.setdefault(_normalized(alias), name)
        self.context: Dict[str, Any] = {}

    def bind(self, context: dict) -> None:
        self.context = dict(context)

    def _resolve(self, value: Any) -> str | None:
        text = str(value or "")
        direct = text if text in self.nodes else self.aliases.get(_normalized(text))
        if direct:
            return direct
        candidates = {
            resolved
            for race in ("terran", "protoss", "zerg")
            if (resolved := canonical_race_entity_name(race, text))
            and resolved in self.nodes
        }
        return next(iter(candidates)) if len(candidates) == 1 else None

    def _seed_entities(self) -> List[str]:
        observation = self.context.get("structured_observation")
        if not isinstance(observation, Mapping):
            observation = self.context
        ordered: List[str] = []
        for keys in (_ENEMY_KEYS, _OWN_KEYS, _QUEUE_KEYS):
            for key in keys:
                for raw_name in _names(observation.get(key)):
                    name = self._resolve(raw_name)
                    if name and name not in ordered:
                        ordered.append(name)
        # A runner event may carry the queue outside structured_observation.
        for raw_name in _names(self.context.get("carry_over_uncommitted_tasks")):
            name = self._resolve(raw_name)
            if name and name not in ordered:
                ordered.append(name)
        return ordered

    def retrieve(self, query: str, *, top_k: int, max_chars: int) -> dict:
        del query
        started = time.perf_counter()
        seeds = self._seed_entities()
        selected_names: List[str] = []
        cards: List[Dict[str, Any]] = []
        used = 0
        for name in seeds[: max(0, int(top_k))]:
            card = dict(self.nodes[name])
            if _contains_forbidden(card):
                raise AssertionError("node-only card contains forbidden keys")
            size = serialized_chars(card)
            if used + size > max(0, int(max_chars)):
                break
            cards.append(card)
            selected_names.append(name)
            used += size
        return {
            "source": self.source_name,
            "seed_entities": selected_names,
            "nodes": cards,
            "forbidden_fields_removed": sorted(FORBIDDEN_KEYS),
            "edge_traversal": False,
            "top_k": int(top_k),
            "candidate_count": len(seeds),
            "selected_count": len(cards),
            "selected_chars": used,
            "retrieved_chars": used,
            "latency_ms": round((time.perf_counter() - started) * 1000.0, 3),
        }

