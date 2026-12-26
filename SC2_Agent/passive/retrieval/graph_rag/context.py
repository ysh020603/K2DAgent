"""Deterministic, outcome-independent adaptation to a bounded context window."""

import json
import re


def compact_entity_description(entity, card):
    if not card:
        # Non-producible ontology nodes retain a short factual description.
        return entity["description"][:200]
    cost = card.get("cost") or {}
    pop = card.get("population") or {}
    conditions = []
    for r in card.get("requirements", []):
        choices = r.get("any_of") or [r.get("entity")]
        conditions.append("/".join(str(v) for v in choices if v))
    conditions = list(dict.fromkeys(conditions))
    return (
        f"{card.get('kind', entity.get('type', 'Entity'))}; "
        f"cost minerals={cost.get('minerals')}, gas={cost.get('gas')}; "
        f"supply consume={pop.get('consume_per_command')}, "
        f"capacity gain={pop.get('capacity_gain_on_completion')}, "
        f"release={pop.get('release_on_issue')}; "
        f"requires={' AND '.join(conditions) or 'unspecified'}; "
        f"complete requirements={bool(card.get('requirements_known'))}."
    )


def split_exact_text(text, tokenizers, limit=96):
    """Lossless character spans, each fitting EVERY generation tokenizer."""
    spans = []
    start = 0
    while start < len(text):
        remaining = text[start:]
        offsets = tokenizers[0].encode(remaining, add_special_tokens=False).offsets
        end = len(text) if len(offsets) <= limit else start + offsets[limit - 1][1]
        end = max(start + 1, end)
        while any(len(t.encode(text[start:end], add_special_tokens=False).ids) > limit for t in tokenizers):
            end -= 1
            if end <= start:
                raise ValueError("A character exceeds the chunk token limit")
        # Prefer a complete sentence or line while retaining every character.
        if end < len(text):
            boundaries = [m.end() for m in re.finditer(r"\n|(?<=[.!?。！？])\s+", text[start:end])]
            usable = [n for n in boundaries if n >= (end - start) * 0.55]
            if usable:
                end = start + usable[-1]
        spans.append((start, end, text[start:end]))
        start = end
    return spans


def retrieval_input(observation, tasks, phase, max_seeds=6):
    """Use observed facts and explicit task names, with no build-order rules."""
    intent = {
        "development": "Plan economy, supply, production and technology development.",
        "enemy": "Retrieve counters and strategic interactions for observed enemy units.",
        "ordering": "Retrieve prerequisites, producers, costs and supply effects for candidate commands.",
    }[phase]
    keys = [
        "own_race",
        "enemy_race",
        "time_seconds",
        "own_completed",
        "own_committed_pending",
        "enemy_current_visible",
        "enemy_observed",
    ]
    state = {k: observation.get(k) for k in keys}
    economy = observation.get("economy") or {}
    state["economy"] = {
        k: economy.get(k)
        for k in [
            "minerals",
            "vespene",
            "supply_left",
            "supply_workers",
            "ideal_worker_count",
            "minerals_per_min",
            "vespene_per_min",
        ]
    }
    seeds = []
    if phase == "ordering":
        state["candidate_tasks"] = [{"name": t["name"], "count": t["count"]} for t in tasks]
        seeds = list(dict.fromkeys(t["name"] for t in tasks))[:max_seeds]
    elif phase == "enemy":
        enemies = observation.get("enemy_current_visible") or observation.get("enemy_observed") or {}
        if isinstance(enemies, dict):
            seeds = list(enemies)[:max_seeds]
    query = intent + " State: " + json.dumps(state, ensure_ascii=False, separators=(",", ":"))
    return query, seeds
