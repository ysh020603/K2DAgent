"""Shared lifecycle and observation guidance for the naive prompt."""

from __future__ import annotations


OBSERVATION_FIELD_GUIDE = """\
* Time: current in-game clock for this decision, not wall-clock/API time.
* Resources: current minerals and vespene. Income is the estimated amount per
  in-game minute; it is a rate, not resources already available.
* Supply used/cap/free: used army+worker supply, current maximum, and
  cap-minus-used. Supply providers under construction do not count in cap yet.
* Workers current/ideal: living workers versus the displayed saturation slots
  of ready town halls and gas structures. It is an economic saturation guide,
  not a mandatory final worker target.
* Army supply: supply currently occupied by combat units; it is not the same
  as unit count or the combat analyzer's power value.
* Completed: ready own units/structures. Under Construction includes unfinished
  foundations, morphs, and units already in production.
* Workers En Route: a worker has received a build order but the structure
  foundation is not visible yet. Treat it as committed work and do not duplicate it.
* Active Queues: production, morph, or research orders already accepted by the
  SC2 engine. Do not request the same work solely because it is absent from Completed.
* Enemy Intelligence: remembered/historically observed enemy counts, not
  omniscient live vision. Stale units may already be dead or elsewhere.
* Map Control: owned/enemy/contested zones inferred by the zone manager.
* Army/Income Advantage: relative comparison estimates. Positive favors us;
  negative favors the enemy.
* Power: an abstract combat-analyzer strength estimate used by automated
  attack/defense logic. It is not supply, unit count, or a guaranteed outcome.
* Losses: observed cumulative resource-value losses.
* Research & Technology lists completed upgrades. Research currently running
  appears in Active Queues instead.
* Threat Flags: detector/build-analyzer warnings. They are evidence to react to,
  not certainty about unseen enemy plans."""


def decision_lifecycle_context(*, decision_interval_seconds: float) -> str:
    interval = f"{decision_interval_seconds:g}"
    return f"""\
* A decision is triggered once at game start.
* It is triggered again every configured {interval} in-game seconds.
* It may also trigger early when a previously non-empty macro queue becomes
  drained, but never sooner than 5 in-game seconds after the previous decision.
* Each decision receives a fresh observation and only canonical names from the
  previous queue that have not yet been committed to the SC2 engine.
* The previous explanation, full prompt, and completed queue history are not
  carried into the next decision. Infer continuity from the fresh observation
  and uncommitted names.
* An accepted response atomically replaces all uncommitted tasks. Work already
  accepted by the SC2 engine remains untouched.
* Invalid JSON, or a non-empty answer with no executable mapped tasks, is
  rejected and the old uncommitted queue remains active."""


__all__ = ["OBSERVATION_FIELD_GUIDE", "decision_lifecycle_context"]
