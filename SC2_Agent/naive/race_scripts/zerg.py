"""Default deterministic Zerg services for the naive macro agent."""

from sharpy.plans import BuildOrder, SequentialList
from sharpy.plans.build_step import Step
from sharpy.plans.tactics import (
    DistributeWorkers,
    PlanCancelBuilding,
    PlanFinishEnemy,
    PlanZoneAttack,
    PlanZoneDefense,
    PlanZoneGather,
    SpeedMining,
)
from sharpy.plans.tactics.zerg import InjectLarva, OverlordScout, SpreadCreep


RACE = "zerg"
ATTACK_THRESHOLD = 28
AUTOMATION_CONTEXT = """\
The deterministic Zerg service script, not the macro decision agent, controls
the following behavior:
* It cancels doomed structures, scouts with Overlords, redistributes workers,
  applies speed-mining, reacts to threats near owned zones, and chooses the
  army's gather position automatically.
* Queens automatically inject Larva when an eligible Hatchery and enough Queen
  energy are available. Queens also spread creep when a valid tumor placement
  and enough energy are available.
* It may launch an attack when the combat-power threshold reaches 28. The
  attack service chooses targets and controls movement; after normal targets
  disappear it searches for and finishes remaining enemy assets.
These services are not controlled by the macro decision agent. Do not emit
tasks that command, time, position, or duplicate them. The script does not own
macro spending: Drones, Overlords, units, structures, expansions, morphs, and
upgrades must still be requested through ordered_names."""


def create_race_plan() -> BuildOrder:
    return BuildOrder(
        SequentialList(
            [
                PlanCancelBuilding(),
                PlanZoneDefense(),
                OverlordScout(),
                InjectLarva(),
                SpreadCreep(),
                DistributeWorkers(),
                Step(None, SpeedMining(), lambda ai: ai.client.game_step > 5),
                PlanZoneGather(),
                PlanZoneAttack(ATTACK_THRESHOLD),
                PlanFinishEnemy(),
            ]
        )
    )


__all__ = ["ATTACK_THRESHOLD", "AUTOMATION_CONTEXT", "RACE", "create_race_plan"]
