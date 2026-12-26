"""Return mineral, gas, and supply cost for an action via its result entity.

Vendored from DATA_TOOLS/tools/action_cost.py (import path adapted for the
``SC2_Agent.naive.data_tools`` package).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

try:  # package import (normal runtime)
    from .sc2_data_common import (
        action_result_names,
        build_ability_index,
        build_entity_indexes,
        build_executor_index,
        canonical_ability_name,
        load_database,
        target_kind_and_result,
    )
except ImportError:  # pragma: no cover - allow running as a loose script
    from sc2_data_common import (  # type: ignore
        action_result_names,
        build_ability_index,
        build_entity_indexes,
        build_executor_index,
        canonical_ability_name,
        load_database,
        target_kind_and_result,
    )


ACTION_COST_OVERRIDES = {
    # The database stores the resulting townhall's full unit cost.  For morphs
    # the scheduler needs the command cost, otherwise Orbital morphs look like
    # 550-mineral supply providers and can block the whole queue.
    "UPGRADETOORBITAL_ORBITALCOMMAND": {
        "minerals": 150,
        "gas": 0,
        "supply": 0,
        "time": 560.0,
    },
    "UPGRADETOPLANETARYFORTRESS_PLANETARYFORTRESS": {
        "minerals": 150,
        "gas": 150,
        "supply": 0,
        "time": 800.0,
    },
}


def _unit_cost(unit: dict[str, Any]) -> dict[str, Any]:
    return {
        "minerals": unit.get("minerals", 0),
        "gas": unit.get("gas", 0),
        "supply": unit.get("supply", 0),
        "time": unit.get("time", 0),
    }


def _upgrade_cost(upgrade: dict[str, Any]) -> dict[str, Any]:
    cost = upgrade.get("cost") or {}
    return {
        "minerals": cost.get("minerals", 0),
        "gas": cost.get("gas", 0),
        "supply": cost.get("supply", 0),
        "time": cost.get("time", 0),
    }


def _subtract_consumed_entity(
    result_cost: dict[str, Any], consumed_cost: dict[str, Any]
) -> dict[str, Any]:
    """Convert cumulative result stats into the resource delta of one command."""
    cost = dict(result_cost)
    for key in ("minerals", "gas", "supply"):
        try:
            value = float(result_cost.get(key, 0) or 0) - float(
                consumed_cost.get(key, 0) or 0
            )
        except (TypeError, ValueError):
            value = 0.0
        if key != "supply":
            value = max(0.0, value)
        cost[key] = int(value) if value.is_integer() else value
    return cost


def _derive_command_cost(
    *,
    canonical_action: str,
    target_kind: str | None,
    target_result: str | None,
    primary_cost: dict[str, Any],
    units: dict[str, dict[str, Any]],
    executors: set[str],
) -> dict[str, Any]:
    """Return paid command cost rather than cumulative result-entity cost."""
    if canonical_action == "MORPH_ARCHON":
        # Two existing templar merge; the command spends no new resources or supply.
        return {**primary_cost, "minerals": 0, "gas": 0, "supply": 0}

    cost = dict(primary_cost)
    consumed_name = ""
    if target_kind in {"Morph", "MorphPlace"}:
        candidates = []
        for executor in executors:
            entity = units.get(executor)
            if not entity or executor == target_result:
                continue
            executor_cost = _unit_cost(entity)
            if (
                float(executor_cost.get("minerals", 0) or 0)
                <= float(cost.get("minerals", 0) or 0)
                and float(executor_cost.get("gas", 0) or 0)
                <= float(cost.get("gas", 0) or 0)
            ):
                candidates.append((executor, executor_cost))
        if candidates:
            consumed_name, consumed_cost = max(
                candidates,
                key=lambda row: (
                    float(row[1].get("minerals", 0) or 0)
                    + float(row[1].get("gas", 0) or 0),
                    row[0],
                ),
            )
            cost = _subtract_consumed_entity(cost, consumed_cost)
    elif target_kind in {"Build", "BuildOnUnit", "BuildInstant"} and "Drone" in executors:
        # Zerg structure entity stats include the consumed Drone.
        consumed_name = "Drone"
        cost = _subtract_consumed_entity(cost, _unit_cost(units["Drone"]))

    if canonical_action == "LARVATRAIN_ZERGLING":
        # One Larva command creates two per-unit database entities.
        for key in ("minerals", "gas", "supply"):
            cost[key] = float(cost.get(key, 0) or 0) * 2
            if float(cost[key]).is_integer():
                cost[key] = int(cost[key])
    cost["consumed_entity"] = consumed_name
    return cost


def cost_for_action(action_name: str, *, data_path: str | Path | None = None) -> dict[str, Any]:
    data = load_database(data_path)
    ability_index = build_ability_index(data)
    executor_index = build_executor_index(data, race=None)
    units, upgrades = build_entity_indexes(data)

    canonical_action = canonical_ability_name(data, action_name)
    ability = ability_index.get(canonical_action)
    if ability is None:
        return {
            "action_name": action_name,
            "known": False,
            "results": [],
            "cost": None,
        }

    target_kind, target_result = target_kind_and_result(ability)
    result_names = action_result_names(ability)
    if target_result and target_result not in result_names:
        result_names.append(target_result)

    cost_override = ACTION_COST_OVERRIDES.get(canonical_action)
    results = []
    for result_name in result_names:
        if result_name in units:
            entity_type = "Unit"
            cost = _unit_cost(units[result_name])
        elif result_name in upgrades:
            entity_type = "Upgrade"
            cost = _upgrade_cost(upgrades[result_name])
        else:
            entity_type = None
            cost = None

        results.append(
            {
                "entity_name": result_name,
                "entity_type": entity_type,
                "cost": cost,
            }
        )

    primary_cost = results[0]["cost"] if results else None
    if cost_override is not None:
        primary_cost = dict(cost_override)
        if results:
            results[0]["cost"] = dict(cost_override)
    if primary_cost is not None:
        if cost_override is None:
            primary_cost = _derive_command_cost(
                canonical_action=canonical_action,
                target_kind=target_kind,
                target_result=(results[0]["entity_name"] if results else target_result),
                primary_cost=primary_cost,
                units=units,
                executors=set(executor_index.get(canonical_action, set())),
            )
        if results:
            results[0]["cost"] = primary_cost
    # Public SC2 4.10 mechanism facts, frozen before the cross-race batch.
    # Applies identically to v1/v3; never changes the original graph asset.
    from functools import lru_cache
    facts = _engine_costs()
    fact = facts.get(canonical_action)
    if fact and primary_cost is not None:
        actual = fact.get("engine_ability_cost")
        if actual and actual.get("time") is not None:
            primary_cost = {**primary_cost, **actual}
        elif fact.get("mode") == "warp_in" and fact.get("raw_cost"):
            primary_cost = {**primary_cost, **fact["raw_cost"]}
        if results:
            results[0]["cost"] = dict(primary_cost)
    return {
        "action_name": action_name,
        "ability_name": canonical_action,
        "known": True,
        "target_kind": target_kind,
        "target_result": target_result,
        "results": results,
        "cost": primary_cost,
        "note": (
            "Command cost is derived from result-entity stats; consumed morph/Drone "
            "cost is subtracted and multi-output actions are expanded."
        ),
    }


from functools import lru_cache
@lru_cache(maxsize=1)
def _engine_costs():
    import json
    path = Path(__file__).resolve().parents[3] / "data/mechanics/engine-75689.json"
    return json.loads(path.read_text())["facts"]
