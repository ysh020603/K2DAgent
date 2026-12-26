"""Small per-match observation history for timing and production inference."""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional


def _counts(value: Any) -> Dict[str, int]:
    if not isinstance(value, Mapping):
        return {}
    result: Dict[str, int] = {}
    for key, raw in value.items():
        try:
            count = int(raw)
        except (TypeError, ValueError):
            continue
        if count > 0:
            result[str(key)] = count
    return result


class ObservationMemory:
    """Tracks only evidence needed by the DataAgent; bounded for prompt safety."""

    def __init__(self) -> None:
        self.previous_own: Dict[str, int] = {}
        self.previous_enemy: Dict[str, int] = {}
        self.enemy_history: Dict[str, Dict[str, Any]] = {}
        self.last_time = 0.0
        self.previous_suggestion: Dict[str, Any] = {}

    def update(
        self,
        snapshot: Optional[Dict[str, Any]],
        *,
        visible_enemy: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        data = snapshot if isinstance(snapshot, dict) else {}
        now = float(data.get("time") or 0.0)
        own_forces = data.get("own_forces") or {}
        own_completed = _counts(own_forces.get("completed"))
        own_under = _counts(own_forces.get("under_construction"))
        own_queues = _counts(own_forces.get("active_queues"))
        own_committed = dict(own_completed)
        for source in (own_under, own_queues):
            for name, count in source.items():
                own_committed[name] = own_committed.get(name, 0) + count

        enemy = data.get("enemy") or {}
        enemy_counts = _counts(enemy.get("composition"))
        deltas: Dict[str, int] = {}
        for name, count in enemy_counts.items():
            delta = count - self.previous_enemy.get(name, 0)
            if delta:
                deltas[name] = delta
            item = self.enemy_history.setdefault(
                name,
                {"first_seen": round(now, 1), "last_seen": round(now, 1), "max_count": 0},
            )
            item["last_seen"] = round(now, 1)
            item["max_count"] = max(int(item.get("max_count", 0)), count)
            item["current_count"] = count
            item["delta"] = delta

        own_deltas = {
            name: count - self.previous_own.get(name, 0)
            for name, count in own_committed.items()
            if count != self.previous_own.get(name, 0)
        }
        self.previous_own = own_committed
        self.previous_enemy = enemy_counts
        self.last_time = now

        visible = []
        visible_counts: Dict[str, int] = {}
        for item in (visible_enemy or [])[:24]:
            if not isinstance(item, dict):
                continue
            visible_name = str(item.get("name") or "")
            visible_count = int(item.get("count") or 0)
            visible.append(
                {
                    "name": visible_name,
                    "count": visible_count,
                    "min_build_progress": round(float(item.get("min_build_progress") or 0.0), 2),
                    "max_build_progress": round(float(item.get("max_build_progress") or 0.0), 2),
                }
            )
            if visible_name and visible_count > 0:
                visible_counts[visible_name] = visible_counts.get(visible_name, 0) + visible_count

        return {
            "time_seconds": round(now, 1),
            "economy": data.get("economy") or {},
            "own_completed": own_completed,
            "own_under_construction": own_under,
            "own_active_queues": own_queues,
            "own_workers_en_route": _counts(own_forces.get("workers_en_route")),
            "own_count_changes": own_deltas,
            "enemy_observed": enemy_counts,
            # Keep current vision separate from the recorder's remembered
            # composition.  Threat tools must not treat an old sighting as a
            # unit that is still attacking now.
            "enemy_current_visible": visible_counts,
            "enemy_count_changes": deltas,
            "enemy_history": dict(list(self.enemy_history.items())[-40:]),
            "enemy_visible_build_progress": visible,
            "enemy_observation_age_seconds": enemy.get("seconds_since_last_seen"),
            "map_control": data.get("map_control") or {},
            "combat": data.get("combat") or {},
            "memory_flags": data.get("memory_flags") or {},
            "upgrades": data.get("upgrades") or [],
            "previous_suggestion": self.previous_suggestion,
        }

    def remember_suggestion(self, suggestion: Dict[str, Any]) -> None:
        self.previous_suggestion = {
            "primary_route": suggestion.get("primary_route"),
            "own_plan": suggestion.get("own_plan"),
            "enemy_forecast": suggestion.get("enemy_forecast"),
            "timing_and_counters": suggestion.get("timing_and_counters"),
            "validated_order_prefix": suggestion.get("validated_order_prefix"),
            "validated_candidate_order": suggestion.get("validated_candidate_order"),
        }
