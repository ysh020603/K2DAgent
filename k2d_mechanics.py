"""Per-game SC2 4.10 compatibility. No mutation of shared engine or graph sources."""
from collections import Counter
import gzip
import json

def transfusion_target(caster, target):
    return (caster.tag != target.tag and target.is_ready and
            target.health_max - target.health > 70)

def install_sharpy():
    from sharpy.combat import GenericMicro, Action
    from sharpy.combat.zerg.micro_queens import MicroQueens
    from sharpy.combat.micro_step import MicroStep
    from sc2.ids.ability_id import AbilityId
    from sc2.ids.buff_id import BuffId
    from sc2.ids.unit_typeid import UnitTypeId
    if getattr(MicroQueens, '_arena_guard', False):
        return
    original_target = MicroStep.is_target
    def solve(self, unit, current_command):
        if self.cd_manager.is_ready(unit.tag, AbilityId.TRANSFUSION_TRANSFUSION):
            for other in self.cache.own_in_range(unit.position, 7):
                if transfusion_target(unit, other) and not other.has_buff(BuffId.TRANSFUSION):
                    return Action(other, False, AbilityId.TRANSFUSION_TRANSFUSION)
        return GenericMicro.unit_solve_combat(self, unit, current_command)
    def is_target(self, unit):
        return unit.type_id != UnitTypeId.INTERCEPTOR and original_target(self, unit)
    MicroQueens.unit_solve_combat = solve
    MicroQueens._arena_guard = True
    MicroStep.is_target = is_target

def install_client(bot, folder):
    """Pair engine replies with serialized commands, never zip uncombined game actions."""
    from sc2.data import ActionResult
    from sc2.ids.ability_id import AbilityId
    from sc2.ids.unit_typeid import UnitTypeId
    from sc2.unit_command import UnitCommand
    from k2d_support import atomic
    raw = bot.client._execute
    send = bot.client.actions
    counters = Counter()
    errors = Counter()
    stream = gzip.open(folder/'engine-receipts.jsonl.gz', 'wt', compresslevel=1)
    async def guarded(actions, return_successes=False):
        if not actions:
            return await send(actions, return_successes=return_successes)
        commands = actions if isinstance(actions, list) else [actions]
        if bot.race_name == 'zerg':
            commands, filtered = filter_intermediate_commands(commands)
            if filtered:
                counters['intermediate_blocked'] += len(filtered)
                bot.log('production_guard.jsonl', dict(t=bot.time, filtered=filtered))
        safe = []
        for cmd in commands:
            # K2DAgent's LowerDepots includes unfinished supply depots.
            # Only suppress attempts that have no legal transition yet.
            if (cmd.ability == AbilityId.MORPH_SUPPLYDEPOT_LOWER
                    and not cmd.unit.is_ready):
                counters['unfinished_depot_lower_blocked'] += 1
                continue
            tgt = getattr(cmd,'target',None)
            if (cmd.ability == AbilityId.ATTACK and
                    getattr(tgt,'type_id',None)==UnitTypeId.INTERCEPTOR):
                # Direct focus on an interceptor returns NotSupported on this SC2 build.
                cmd = UnitCommand(cmd.ability,cmd.unit,tgt.position,cmd.queue)
                counters['interceptor_to_attack_move'] += 1
            if (cmd.ability == AbilityId.TRANSFUSION_TRANSFUSION and
                    (not getattr(tgt,'is_ready',False) or tgt.tag==cmd.unit.tag)):
                counters['invalid_transfusion_blocked'] += 1
                continue
            safe.append(cmd)
        return await send(safe, return_successes=return_successes) if safe else []
    async def receive(*args, **kwargs):
        req = kwargs.get('action')
        reply = await raw(*args, **kwargs)
        if req is None or not req.actions:
            return reply
        items = req.actions
        codes = list(reply.action.result)
        if not any(item.action_raw.HasField('unit_command') for item in items):
            return reply
        paired = len(codes)==len(items)
        counters['batches'] += 1
        counters['wire_commands'] += len(items)
        counters['response_codes'] += len(codes)
        if not paired:
            counters['unmatched_batches'] += 1
        cmds = []
        for i,item in enumerate(items):
            cmd=item.action_raw.unit_command
            cmds.append([cmd.ability_id, list(cmd.unit_tags), cmd.target_unit_tag or None,
                         bool(cmd.queue_command), codes[i] if paired else None])
        errors.update(ActionResult(v).name for v in codes if v!=ActionResult.Success.value)
        stream.write(json.dumps([bot.state.game_loop,cmds, None if paired else codes],separators=(',',':'))+'\n')
        return reply
    bot.client._execute=receive
    bot.client.actions=guarded
    def finish():
        stream.close()
        atomic(folder/'engine-summary.json',dict(stats=dict(counters), rejections=dict(errors),
            schema='[frame, [[ability, unit_tags, target_tag, queued, result_or_null]], unmatched_codes_or_null]'))
    return finish

def intermediate(unit):
    n=unit.type_id.name
    return n=="EGG" or "COCOON" in n

def filter_intermediate_commands(actions):
    """Intermediates cannot move/attack; retain nonmovement commands such as cancel."""
    rejected=[];kept=[]
    for a in actions:
        u=getattr(a,"unit",None);name=getattr(getattr(a,"ability",None),"name","")
        if u is not None and intermediate(u) and (name.startswith("ATTACK") or name.startswith("MOVE") or name in ("STOP_STOP","HOLDPOSITION")):
            rejected.append({"tag":int(u.tag),"type":u.type_id.name,"ability":name})
        else:kept.append(a)
    return kept,rejected

