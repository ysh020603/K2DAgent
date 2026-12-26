from sharpy.combat import Action, GenericMicro
from sc2.unit import Unit
from sc2.units import Units
from sharpy.interfaces.combat_manager import MoveType, retreat_move_types, retreat_or_push_move_types
from sharpy.managers.core import UnitValue
from sc2.ids.unit_typeid import UnitTypeId as ID
from sc2.position import Point2
import executor_policy as xp
from math import hypot

def screen(step,unit):
    """Send the closest ling to intercept. Peel other clustered lings away from visible splash."""
    if unit.type_id!=ID.ZERGLING or step.ai.race_name!='zerg':return None
    hazards=getattr(step,'_visible_banes',())
    if not hazards:return None
    bane=min(hazards,key=lambda b:b.distance_to(unit))
    if bane.distance_to(unit)>5.75:return None
    if bane.tag not in step._screening:
        cluster=[a for a in step.cache.own_in_range(bane.position,5.75) if a.type_id==ID.ZERGLING]
        lead=min(cluster,key=lambda a:(bane.distance_to(a),a.tag)).tag if len(cluster)>=4 else None
        step._screening[bane.tag]=lead
    lead=step._screening[bane.tag]
    if lead is None:return None
    if unit.tag==lead:
        xp.log_event(step.ai,'intercept',4)
        return Action(bane,True)
    x=unit.position.x-bane.position.x;y=unit.position.y-bane.position.y
    r=hypot(x,y)
    if r<.01:return None
    x,y=x/r,y/r
    # Move at most a few tiles. Abort when the step would lead off the playable map.
    for f,g in [(1.,0.),(.8,.6),(.8,-.6)]:
        goal=Point2((unit.position.x+(x*f-y*g)*2.75,unit.position.y+(y*f+x*g)*2.75))
        if step.ai.in_map_bounds(goal) and step.ai.in_pathing_grid(goal):
            xp.log_event(step.ai,'splash_split',4)
            return Action(goal,False)
    return None


class MicroZerglings(GenericMicro):
    def group_solve_combat(self, units: Units, current_command: Action) -> Action:

        self._screening={}
        self._visible_banes=()
        if self.ai.race_name=='zerg' and self.move_type not in retreat_or_push_move_types:
            self._visible_banes=tuple(e for e in self.ai.all_enemy_units if e.type_id==ID.BANELING
                and e.is_visible and not e.is_snapshot and e.can_be_attacked and not e.is_hallucination)
        if self.move_type in retreat_or_push_move_types:
            return current_command

        if self.engage_ratio > 0.5 and self.closest_group:
            if self.ready_to_attack_ratio > 0.8 or self.closest_group_distance < 2:
                return Action(self.closest_group.center, True)
            if self.ready_to_attack_ratio < 0.25:
                return Action(self.closest_group.center, True)
            return Action(self.closest_group.center.towards(self.center, -3), False)
        # if self.engage_percentage == 0
        return current_command

    def unit_solve_combat(self, unit: Unit, current_command: Action) -> Action:
        # if self.knowledge.enemy_race == Race.Protoss:
        #     if self.engage_percentage < 0.25:
        #         buildings = self.enemies_near_by.sorted_by_distance_to(unit)
        #         if buildings:
        #             if buildings.first.health + buildings.first.shield < 200:
        #                 return Action(buildings.first, True)
        #             pylons = buildings(UnitTypeId.PYLON)
        #             if pylons:
        #                 return Action(buildings.first, True)

        if self.move_type in retreat_move_types:
            return current_command

        if self.move_type not in retreat_or_push_move_types:
            response=screen(self,unit)
            if response is not None:return response

        if self.move_type == MoveType.Push and unit.distance_to(current_command.target) > 3:
            # MoveType.Push and we didn't reach the target
            if self.ready_to_shoot(unit):
                # focus_fire takes care of not attacking things behind us
                focus_action = self.melee_focus_fire(unit, current_command, self.prio_dict)
                if isinstance(focus_action.target, Unit):
                    return focus_action

            # If not ready to attack, or focus_fire() didn't find a target, move command forward.
            position = self.pather.find_influence_ground_path(unit.position, current_command.target, 4)
            return Action(position, False)

        # u: Unit
        enemies = self.cache.enemy_in_range(unit.position, unit.radius + unit.ground_range + 1).filter(
            lambda u: not u.is_flying and u.type_id not in self.unit_values.combat_ignore
        )
        if enemies:
            current_command = Action(enemies.center, True)
            return self.melee_focus_fire(unit, current_command, self.prio_dict)
        return current_command
