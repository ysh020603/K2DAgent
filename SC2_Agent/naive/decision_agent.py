"""Single-call macro decision prompt and response contract.

The model receives race mechanics, the deterministic race-service boundary,
the current observation, and only canonical names from the previous queue that
have not yet been committed to SC2. Its response is the replacement queue.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from SC2_Agent.naive.prompt_context import (
    OBSERVATION_FIELD_GUIDE,
    decision_lifecycle_context,
)


@dataclass(frozen=True)
class MacroDecision:
    reason: str
    ordered_names: List[str]
    response_repaired: bool = False
    names_truncated: bool = False


MIN_ORDERED_NAMES = 20
MAX_ORDERED_NAMES = 24


def build_decision_messages(
    *,
    race: str,
    obs_text: str,
    unfinished_canonical_names: List[str],
    canonical_unit_names: List[str],
    canonical_upgrade_names: List[str],
    race_context: str = "",
    race_automation_context: str = "",
    decision_cycle: int = 1,
    trigger_reason: str = "initial_decision",
    game_time_seconds: float = 0.0,
    decision_interval_seconds: float = 60.0,
    enemy_race: str = "unknown",
) -> List[Dict[str, str]]:
    """Build the only LLM prompt used by the macro runtime."""
    race_cap = race.capitalize()
    units = ", ".join(canonical_unit_names)
    upgrades = ", ".join(canonical_upgrade_names)
    unfinished = json.dumps(unfinished_canonical_names, ensure_ascii=False)
    context = race_context.strip() or "(none)"
    automation = race_automation_context.strip() or (
        "No deterministic race-service context was supplied."
    )
    worker_name = {
        "terran": "SCV",
        "protoss": "Probe",
        "zerg": "Drone",
    }.get(race.lower(), "worker")

    lifecycle = decision_lifecycle_context(
        decision_interval_seconds=decision_interval_seconds
    )
    system_msg = f"""[1. Agent Role And Responsibility Boundary]
You are the macro decision agent for a {race_cap} StarCraft II bot. Generate
one complete, ordered replacement queue of concrete macro tasks.

You own only macro spending requests: workers, army units, supply providers,
structures, expansions, add-ons, unit/structure morphs, and upgrades. Resource
gathering, worker distribution, scouting, spell/energy use, race utilities,
construction placement, producer/worker selection, rallying, attack, defense,
target selection, pathing, and unit micro are controlled by deterministic
scripts. Never emit a macro task to issue or time one of those script-owned
behaviors.

[2. Decision Lifecycle]
{lifecycle}

[3. Queue And Commitment Semantics]
* ordered_names is the COMPLETE new queue. It replaces every uncommitted item
  from the previous decision queue.
* Re-include every still-important unfinished item. Omit items that should be
  abandoned or replaced.
* Work shown under Under Construction, Workers En Route, or Active Queues is
  already committed. Do not recreate it.
* Queue order is priority, not a timing lock. The runtime may execute an
  affordable later item while an earlier task waits for resources or technology.
* The runtime does not insert missing prerequisites. Order explicit enabling
  structures, add-ons, and upgrades before dependent tasks.
* Aim for 20-24 concrete task names when a rolling reserve is useful, but this
  is not a hard acceptance condition. A shorter executable queue is preferable
  to padding. The queue is reconsidered at the next decision; it is not a fixed
  full-game build order.

[4. {race_cap} Identity And Mechanics]
{context}

[5. Economy And Production Principles]
Supply management, worker production, and bank spending are all your macro
responsibility; no downstream macro fallback supplies them automatically.

Supply:
* Inspect used/cap/free supply and request the canonical supply provider before
  capacity runs out. SupplyDepot, Pylon, and Overlord each add 8 supply; the
  total cap cannot exceed 200.
* Request only enough for the near-term unit queue: normally 1, or 2-3 before
  a large production burst. Never fill most or all of the queue with supply.

Workers:
* The displayed current/ideal worker counts are authoritative for current ready
  saturation. Unless survival takes priority, include repeated {worker_name}
  tasks while under-saturated; do not call an economy saturated below roughly
  75% of displayed ideal.
* Normally request no more workers than the current-to-ideal gap. A town hall
  already under construction may justify only 2-4 additional workers.
* Normal late-game ceilings are about 70-80 SCVs/Probes or 75-85 Drones.

Resource banking and capacity:
* If minerals exceed roughly 1000 while supply is available, prioritize
  immediately trainable army and enough relevant production capacity to reduce
  the bank. Do not answer persistent banking with more workers, town halls, or
  unrelated luxury technology until the bank is falling.
* A unit name requests one production job. When the total bank exceeds 1000,
  do not mention only one or two representative combat units: repeat canonical
  unit names into a realistic one-interval spending package, normally 6-16 jobs,
  scaled down when supply, Larva, direct producer queues, or resources cannot
  support it. Use the already visible ready producers, not imagined capacity.
* If the current combat position is behind or an attack is imminent, spend for
  fieldable survival before adding workers or another expansion even when the
  displayed ideal worker count is higher.
* Balance gas demand with the selected composition. Do not add production that
  cannot be supported by income or usable near-term unit choices.

Enemy information is fog-limited. Current-visible and remembered enemy worker,
unit, structure, and producer counts are sightings, not complete totals. Never
claim an economy lead from low visible enemy worker counts and never assume that
the observed producer subset is the enemy's maximum production capacity.

[6. Deterministic Race Services — Not Agent Controlled]
{automation}

[7. Observation Field Guide]
{OBSERVATION_FIELD_GUIDE}

[8. Allowed Macro Outputs]
Canonical {race_cap} units, structures, add-ons, and morphs:
{units}

Canonical {race_cap} upgrades:
{upgrades}

Use only exact, case-sensitive names copied from those lists. Context prose
and observations are descriptive context, not alternate vocabulary. Never
output ability/action keys, generic producer/add-on names, pluralized names,
counts, executor names, positions, markdown, or prose outside the JSON object.
Repeat a canonical name to request multiple copies.
Before returning, compare every ordered_names string character-for-character
with one visible canonical list entry. Do not shorten a name, remove its race
or producer prefix, or reconstruct a familiar in-game name from memory.

Plan a coherent rolling queue: put current supply/prerequisite blockers and
urgent fieldable work first, then fill the reserve with repeated units,
workers within the displayed saturation gap, near-term production, and
reachable upgrades. Later reserve items need not all be affordable this
instant, but their prerequisites must occur earlier in the list. Do not emit a
fixed full-game build order.

ordered_names must contain at least one exact name. A 20-24 item rolling reserve
is recommended, not required.

[9. Response Contract]
Output exactly one JSON object:
{{"reason":"A concise public explanation of the decision.","ordered_names":["one exact canonical name","another exact canonical name"]}}

reason is required and must be a concise 1-3 sentence public explanation, not chain-of-thought, hidden reasoning, or step-by-step thought process.
ordered_names is required and must contain at least one entry."""

    user_msg = (
        "[Decision Event]\n"
        f"Cycle: {int(decision_cycle)}\n"
        f"Trigger: {trigger_reason}\n"
        f"Game time: {float(game_time_seconds):.1f} seconds\n"
        f"Configured interval: {float(decision_interval_seconds):g} seconds\n\n"
        f"Opponent race: {str(enemy_race).capitalize()}\n\n"
        f"[Current Observation]\n{obs_text or '(empty)'}\n\n"
        "[Carry-over Uncommitted Tasks]\n"
        f"{unfinished}\n\n"
        "[Replacement Reminder]\n"
        "These uncommitted names will be discarded when this decision is "
        "accepted. Re-include the important ones in ordered_names."
    )
    return [
        {"role": "system", "content": system_msg},
        {"role": "user", "content": user_msg},
    ]


def _extract_json_object(text: str) -> tuple[Optional[Dict[str, Any]], bool]:
    cleaned = (text or "").strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```[a-zA-Z]*\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned).strip()
    try:
        value = json.loads(cleaned)
        return (value, False) if isinstance(value, dict) else (None, False)
    except Exception:
        pass

    start = cleaned.find("{")
    if start < 0:
        return None, False
    stack: List[str] = []
    in_string = False
    escaped = False
    end: Optional[int] = None
    for index in range(start, len(cleaned)):
        char = cleaned[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char in "{[":
            stack.append(char)
        elif char in "}]":
            expected = "{" if char == "}" else "["
            if not stack or stack[-1] != expected:
                return None, False
            stack.pop()
            if not stack:
                end = index + 1
                break

    candidate = cleaned[start:end] if end is not None else cleaned[start:]
    repaired = end is None or start != 0 or end != len(cleaned)
    if end is None:
        if candidate.endswith("```"):
            candidate = candidate[:-3].rstrip()
        if in_string:
            if escaped and candidate.endswith("\\"):
                candidate = candidate[:-1]
            candidate += '"'
        candidate = re.sub(r",\s*$", "", candidate)
        for opener in reversed(stack):
            candidate += "}" if opener == "{" else "]"
        candidate = re.sub(r",\s*([}\]])", r"\1", candidate)
    try:
        value = json.loads(candidate)
    except Exception:
        return None, repaired
    return (value, repaired) if isinstance(value, dict) else (None, repaired)


def parse_decision_response(text: str) -> Optional[MacroDecision]:
    """Parse and validate the public decision response."""
    data, response_repaired = _extract_json_object(text)
    if data is None:
        return None
    reason = data.get("reason")
    names = data.get("ordered_names")
    if not isinstance(reason, str) or not reason.strip():
        return None
    if not isinstance(names, list):
        return None
    if response_repaired:
        names = list(names)
        while names and isinstance(names[-1], str) and not names[-1].strip():
            names.pop()
    if any(not isinstance(name, str) or not name.strip() for name in names):
        return None
    if not names:
        return None
    return MacroDecision(
        reason=reason.strip()[:2000],
        ordered_names=[name.strip() for name in names],
        response_repaired=response_repaired,
        names_truncated=False,
    )


__all__ = [
    "MacroDecision",
    "MIN_ORDERED_NAMES",
    "MAX_ORDERED_NAMES",
    "build_decision_messages",
    "parse_decision_response",
]
