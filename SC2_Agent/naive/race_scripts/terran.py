"""Default deterministic Terran services for the naive macro agent."""

from sc2.ids.unit_typeid import UnitTypeId
from sharpy.plans import BuildOrder, SequentialList
from sharpy.plans.acts import MineOpenBlockedBase
from sharpy.plans.build_step import Step
from sharpy.plans.require import Time, UnitExists
from sharpy.plans.tactics import (
    DistributeWorkers,
    PlanCancelBuilding,
    PlanFinishEnemy,
    PlanZoneAttack,
    PlanZoneDefense,
    SpeedMining,
    WorkerScout,
)
from sharpy.plans.tactics.terran import (
    CallMule,
    ContinueBuilding,
    LowerDepots,
    ManTheBunkers,
    PlanZoneGatherTerran,
    ScanEnemy,
)


RACE = "terran"
ATTACK_THRESHOLD = 26
AUTOMATION_CONTEXT = """\
The deterministic Terran service script, not the macro decision agent, controls
the following behavior:
* It clears a blocked opening base, cancels doomed construction, lowers ready
  SupplyDepots, redistributes workers, applies speed-mining, sends idle SCVs to
  continue unfinished structures, and mans available bunkers automatically.
* It starts the worker scout only after at least one SupplyDepot exists.
* It spends Orbital energy automatically: before 5:00 it may call a MULE at 50
  energy; from 5:00 onward it uses a conservative 100-energy MULE condition and
  may scan the enemy when the scan service has enough energy.
* It reacts to threats near owned zones, chooses a safe Terran gather point,
  and controls defensive and rally movement automatically.
* It may launch an attack when the combat-power threshold reaches 26. The
  attack service chooses targets and controls movement; after normal targets
  disappear it searches for and finishes remaining enemy assets.
These services are not controlled by the macro decision agent. Do not emit
tasks that command, time, position, or duplicate them. The script does not own
macro spending: workers, supply, units, structures, expansions, add-ons, and
upgrades must still be requested through ordered_names."""


def create_race_plan() -> BuildOrder:
    return BuildOrder(
        SequentialList(
            [
                MineOpenBlockedBase(),
                PlanCancelBuilding(),
                LowerDepots(),
                PlanZoneDefense(),
                Step(None, WorkerScout(), skip_until=UnitExists(UnitTypeId.SUPPLYDEPOT, 1)),
                Step(None, CallMule(50), skip=Time(5 * 60)),
                Step(None, CallMule(100), skip_until=Time(5 * 60)),
                Step(None, ScanEnemy(), skip_until=Time(5 * 60)),
                DistributeWorkers(),
                Step(None, SpeedMining(), lambda ai: ai.client.game_step > 5),
                ManTheBunkers(),
                ContinueBuilding(),
                PlanZoneGatherTerran(),
                Step(None, PlanZoneAttack(ATTACK_THRESHOLD)),
                PlanFinishEnemy(),
            ]
        )
    )


__all__ = ["ATTACK_THRESHOLD", "AUTOMATION_CONTEXT", "RACE", "create_race_plan"]
