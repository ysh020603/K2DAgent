"""Low-level combat control only. Imported in the isolated game worker."""
import os
from sc2.ids.unit_typeid import UnitTypeId as ID
from sc2.position import Point2
VERSION=os.environ.get('SC2_EXECUTOR','')
assert VERSION=='zerg_terran'
def advanced(ai):
    return ai.race_name=='protoss'

def flank(plan,army,power):
    """Limited harassment when a strong ground force is stalled by flyers.
    Never unlock main force, never change commands or pull defenders/workers.
    """
    ai=plan.ai
    if ai.race_name!='zerg' or ai.time<780 or ai.time<getattr(plan,'_raid_cooldown',0):return False
    if not getattr(plan,'_air_block',False) or power.power<56:return False
    if any(z.is_ours and z.assaulting_enemy_power.power>3 for z in plan.zone_manager.expansion_zones):return False
    bases=[z for z in plan.zone_manager.expansion_zones if z.is_enemys]
    if len(bases)<2:return False
    target=min(bases,key=lambda z:z.enemy_static_ground_power.power*5+z.center_location.distance_to(ai.start_location))
    if target.enemy_static_ground_power.power>6:return False
    if ai.all_enemy_units.closer_than(20,target.center_location).filter(lambda u:u.is_flying and u.can_attack_ground).exists:return False
    lings=army.of_type({ID.ZERGLING})
    if len(lings)<40:return False
    squad=lings.sorted_by_distance_to(target.center_location).take(min(len(lings)//3,30))
    plan._raid_tags={u.tag for u in squad}
    plan._raid_goal=target.center_location
    plan._raid_until=ai.time+65
    plan._raid_cooldown=ai.time+150
    log_event(ai,'flank',0,sent=len(squad),kept=len(lings)-len(squad))
    return True

def handle_flank(plan,units):
    # Only existing raiders get a combat order. Others remain with the gather/defense services.
    if not getattr(plan,'_raid_tags',None):return False
    ai=plan.ai
    if (not units or ai.time>=plan._raid_until or len(units)*2<len(plan._raid_tags)
        or any(z.is_ours and z.assaulting_enemy_power.power>3 for z in plan.zone_manager.expansion_zones)
        or ai.all_enemy_units.closer_than(14,units.center).filter(lambda u:u.is_flying and u.can_attack_ground).exists):
        log_event(ai,'recall',0,survivors=len(units))
        plan._raid_tags=None
        return True
    return False

SCOUTS=(ID.OBSERVER,ID.OVERSEER)
FRONT={'zerg':({ID.ZERGLING,ID.BANELING},{ID.ROACH,ID.HYDRALISK,ID.RAVAGER},10.),
       'protoss':({ID.ZEALOT},{ID.STALKER,ID.IMMORTAL,ID.SENTRY,ID.ARCHON},8.),
       'terran':({ID.MARINE,ID.MARAUDER},{ID.SIEGETANK,ID.SIEGETANKSIEGED,ID.THOR},11.)}

def log_event(ai,kind,interval=0,**kw):
    now=float(ai.time)
    if not hasattr(ai,'_exec_stats'):
        ai._exec_stats={};ai._exec_last={}
    stats=ai._exec_stats
    stats[kind]=stats.get(kind,0)+1
    if now-ai._exec_last.get(kind,-1e5)<interval:return
    ai._exec_last[kind]=now
    ai.log('executor.jsonl',dict(t=round(now,3),kind=kind,**kw))

def remove_scout_requirement(manager,power,values):
    # Only the air-presence term of the transient attack comparison is adjusted.
    amount=sum(max(0,manager.unit_count(u))*values.power_by_type(u) for u in SCOUTS)
    left=power.air_presence-amount
    power.air_presence=left if left>1e-8 else 0.
    return amount

def regroup_deadline(ai):
    if ai.race_name=='protoss':return ai.time+7
    return ai.time+4

def regroup(ai,attackers,point,until):
    if not advanced(ai) or ai.time>=until or not attackers:return False
    if ai.supply_used>190 or ai.all_enemy_units.closer_than(16,point).exists:return False
    if sum(u.distance_to(point)<14 for u in attackers)<0.6*len(attackers):return True
    if ai.race_name=='protoss':
        cap=sum(u.shield_max for u in attackers)
        return cap>0 and sum(u.shield for u in attackers)<.60*cap
    return False

def cohesion(plan,army,target,front):
    # Brief rendezvous, in transit only. Do not intercept defence or nearby fights.
    if not advanced(plan.ai) or len(army)<5:return target
    ai=plan.ai; now=ai.time
    fast,rear,leash=FRONT[ai.race_name]
    if front.type_id not in fast or now<getattr(plan,'_join_cool',0):return target
    if front.distance_to(target)<15 or ai.all_enemy_units.closer_than(13,front).exists:return target
    back=army.of_type(rear)
    if not back or (ai.race_name!='terran' and len(back)<2):return target
    lead=army.of_type(fast)
    if len(lead)<3:return target
    center=back.center
    if center.distance_to(target)-lead.center.distance_to(target)<=leash:return target
    if center.distance_to(target)<leash+2:return target
    # Use the same safe destination for the whole group, just ahead of the rear guard.
    meet=center.towards(target,leash*.70)
    if not ai.in_pathing_grid(meet):return target
    if not getattr(plan,'_join_until',0):plan._join_until=now+3.
    if now>=plan._join_until:
        plan._join_cool=now+8;plan._join_until=0
        return target
    log_event(ai,'cohesion',3,fast=len(lead),rear=len(back))
    return meet

def retreat_gate(plan,own,enemy,losing):
    if not advanced(plan.ai):return losing
    if not losing:
        plan._losing_since=None
        return False
    t=plan.ai.time
    if getattr(plan,'_losing_since',None) is None:plan._losing_since=t
    severe=enemy.power>=max(1.,1.65*own.power)
    if severe or t-plan._losing_since>=3.:
        log_event(plan.ai,'immediate_retreat' if severe else 'confirmed_retreat',own=own.power,enemy=enemy.power)
        return True
    log_event(plan.ai,'retreat_pending',3,own=own.power,enemy=enemy.power)
    return False

def precedence(ai,items):
    # Only move prerequisite requests from the CURRENT order, at most once
    # per dependency. Existing commands, builds in flight and indices stay intact.
    from SC2_Agent.naive.data_tools.prereq_runtime import missing_chain
    deps={}
    for item in items:
        if item.canonical_name not in deps:
            deps[item.canonical_name]=set(missing_chain(ai,item.action_name))
    return order_existing(items,deps)

def order_existing(items,deps):
    # Only providers in the order; no synthetic requests. Break cycles stably.
    byname={}
    for i,item in enumerate(items):byname.setdefault(item.canonical_name,i)
    order=[];seen=set();visiting=set()
    def visit(i):
        if i in seen or i in visiting:return
        visiting.add(i)
        for parent in sorted(byname[n] for n in deps.get(items[i].canonical_name,()) if n in byname):
            if parent!=i:visit(parent)
        visiting.remove(i)
        seen.add(i);order.append(i)
    for i in range(len(items)):visit(i)
    assert sorted(order)==list(range(len(items)))
    return [items[i] for i in order]


def disengage(plan, own, local, enemy, visible):
    """Preserve a depleted melee wave when reinforcements are outside the engagement."""
    ai=plan.ai
    peak=max(own.power,getattr(plan,'_peak_wave',0.))
    plan._peak_wave=peak
    def clear():
        plan._risk_since=None
        return False
    if (ai.race_name!='zerg' or peak<20 or own.power>0.73*peak or own.power<1 or
        own.melee_power<.55*own.power or not visible or enemy.power<6):
        return clear()
    # Don't count approaching reinforcements as if already in contact.
    exposed=max(local.power,.8*own.power)
    if enemy.ground_power<1.05*exposed:
        return clear()
    if getattr(plan,'_risk_since',None) is None:
        plan._risk_since=ai.time
    if ai.time-plan._risk_since<1.25:return False
    log_event(ai,'save_wave',0,peak=peak,own=own.power,near=local.power,enemy=enemy.ground_power)
    return True

def stage_lings(plan, free, center, front):
    """Permit idle Zergling reinforcements to leave in a pack. Never divert attackers."""
    a=plan.ai
    if a.race_name!='zerg':return set()
    # Existing role allocation and defense have priority. Moving units have already departed.
    from sharpy.managers.core.roles import UnitTask
    start=getattr(plan,'_pack_since',None)
    if (a.supply_used>=190 or getattr(plan,'_raid_tags',None) or
            a.time<getattr(plan,'_pack_open',0) or
            any(z.is_ours and z.assaulting_enemy_power.power>0 for z in plan.zone_manager.expansion_zones)):
        plan._pack_since=None
        return set()
    gather=plan.gather_point_solver.gather_point
    if gather.distance_to(center)<=20 or gather.distance_to(front.position)<=20:
        plan._pack_since=None
        return set()
    idle=[u for u in free if u.type_id==ID.ZERGLING and plan.roles.is_in_role(UnitTask.Idle,u)
         and u.distance_to(center)>20 and u.distance_to(front)>20]
    if not idle:
        plan._pack_since=None
        return set()
    if start is None:plan._pack_since=start=a.time
    ready=sum(u.distance_to(gather)<=8 for u in idle)
    if ready>=8 or a.time-start>=12:
        log_event(a,'pack_release',0,count=len(idle),near=ready,delay=round(a.time-start,3))
        plan._pack_since=None
        plan._pack_open=a.time+1.5
        return set()
    log_event(a,'pack_wait',3,count=len(idle),near=ready)
    return {u.tag for u in idle}


def zvt_support_only(plan, own, enemy, multiplier):
    """Allow a superior field army to push through *only* support-air vetoes.

    'enemy' already includes the existing force multiplier, base defences and
    minimum power floor. Do not edit that estimate or the shared enemy memory.
    """
    ai = plan.ai
    job = getattr(ai, 'job', None) or {}
    if (ai.race_name != 'zerg' or job.get('race') != 'zerg'
            or job.get('enemy_race') != 'terran' or ai.supply_used > 190):
        return False
    if (own.power < 1.25 * multiplier * enemy.power
            or own.ground_power < multiplier * enemy.ground_presence
            or own.air_power >= multiplier * enemy.air_presence):
        return False
    # Ground defences, income guard, support power, and all real air threats
    # keep their existing checks. Strict equality deliberately rejects mixed air.
    units = plan.enemy_units_manager
    ravens = max(0, units.unit_count(ID.RAVEN))
    medivacs = max(0, units.unit_count(ID.MEDIVAC))
    support = (ravens * plan.unit_values.power_by_type(ID.RAVEN)
               + medivacs * plan.unit_values.power_by_type(ID.MEDIVAC))
    if support <= 0 or abs(enemy.air_presence - multiplier * support) > 1e-7:
        return False
    if any(z.is_ours and z.assaulting_enemy_power.power > 0
           for z in plan.zone_manager.expansion_zones):
        return False
    log_event(ai, 'zvt_support_push', 0, own=own.power,
              required=enemy.power * multiplier,
              ground=own.ground_power, need_ground=enemy.ground_presence * multiplier,
              air=own.air_power, need_air=enemy.air_presence * multiplier,
              ravens=ravens, medivacs=medivacs, support=support)
    return True
