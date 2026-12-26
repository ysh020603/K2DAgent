"""Default deterministic Protoss services for the naive macro agent."""

from sc2.ids.unit_typeid import UnitTypeId
from sharpy.plans import BuildOrder, SequentialList
from sharpy.plans.acts import MorphWarpGates
from sharpy.plans.acts.protoss import ChronoAnyTech, ChronoBuilding
from sharpy.plans.build_step import Step
from sharpy.plans.tactics import (
    DistributeWorkers,
    PlanCancelBuilding,
    PlanFinishEnemy,
    PlanZoneAttack,
    PlanZoneDefense,
    PlanZoneGather,
    SpeedMining,
    WorkerScout,
)


RACE = "protoss"
ATTACK_THRESHOLD = 20
AUTOMATION_CONTEXT = """\
The deterministic Protoss service script, not the macro decision agent,
controls the following behavior:
* It cancels doomed structures, scouts with a Probe, redistributes workers,
  applies speed-mining, reacts to threats near owned zones, and chooses the
  army's gather position automatically.
* It spends Nexus energy automatically. It prioritizes active technology and
  also applies Chrono Boost to busy Nexus, Gateway, RoboticsFacility, and
  Stargate production when an eligible target is available.
* After WarpGateResearch is complete, it automatically morphs ready Gateways
  into WarpGates. The runtime also chooses legal powered warp-in positions for
  Gateway units.
* It may launch an attack when the combat-power threshold reaches 20. The
  attack service chooses targets and controls movement; after normal targets
  disappear it searches for and finishes remaining enemy assets.
These services are not controlled by the macro decision agent. Do not emit
tasks that command, time, position, or duplicate them. The script does not own
macro spending: Probes, Pylons, units, structures, expansions, production
capacity, and upgrades must still be requested through ordered_names."""


def create_race_plan() -> BuildOrder:
    return BuildOrder(
        SequentialList(
            [
                PlanCancelBuilding(),
                PlanZoneDefense(),
                WorkerScout(),
                ChronoAnyTech(0),
                ChronoBuilding(UnitTypeId.NEXUS, 10_000),
                ChronoBuilding(UnitTypeId.GATEWAY, 10_000),
                ChronoBuilding(UnitTypeId.ROBOTICSFACILITY, 10_000),
                ChronoBuilding(UnitTypeId.STARGATE, 10_000),
                MorphWarpGates(),
                DistributeWorkers(),
                Step(None, SpeedMining(), lambda ai: ai.client.game_step > 5),
                PlanZoneGather(),
                PlanZoneAttack(ATTACK_THRESHOLD),
                PlanFinishEnemy(),
            ]
        )
    )


__all__ = ["ATTACK_THRESHOLD", "AUTOMATION_CONTEXT", "RACE", "create_race_plan"]
