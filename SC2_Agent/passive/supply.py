"""Arithmetic over knowledge-source facts; no game database, queue repair, or LLM calls."""
from __future__ import annotations
import math
from .state import state_view

def number(value):
    if isinstance(value,(int,float)) and not isinstance(value,bool) and math.isfinite(value):
        return float(value)
    return None

def fmt(value):
    if value is None:return None
    return int(value) if float(value).is_integer() else round(value,3)

def kb_population(raw,command_cost,consumed_raw=None):
    """KB command deltas distinguish capacity, morphs, and consumed workers."""
    def raw_supply(entity):
        data=(entity or {}).get('cost')
        return number((data if isinstance(data,dict) else entity or {}).get('supply'))
    supply=raw_supply(raw);delta=number(command_cost.get('supply'))
    if supply is None or delta is None:
        return {'consume_per_command':None,'capacity_gain_on_completion':None,'release_on_issue':None,'provenance':'kb_missing_cost'}
    gain=max(0,-supply)-max(0,-(raw_supply(consumed_raw) or 0))
    # A zero-cost mode/townhall upgrade preserves the existing capacity.
    if delta==0 and supply<0:gain=0
    gain=max(0,gain);used_delta=delta+gain
    return {'consume_per_command':fmt(max(0,used_delta)), 'capacity_gain_on_completion':fmt(gain),
            'release_on_issue':fmt(max(0,-used_delta)), 'provenance':'kb_command_delta_and_consumed_entity'}

def static_population(supply,description='',entity_kind=''):
    """Interpret explicit static values; uncertain morph command effects stay unknown."""
    import re
    value=number(supply)
    result={'consume_per_command':None,'capacity_gain_on_completion':None,'release_on_issue':None,
            'provenance':'explicit_static_evidence_only'}
    if value is None:return result
    desc=str(description)
    # These phrases describe creation of this entity, not what it can later morph into.
    morph=bool(re.search(r'\b(?:morph(?:s|ed)? from|direct upgrade from|upgraded version of|merge together|transforms? from)\b',desc,re.I))
    if morph:
        result['uncertainty']='Result-entity supply is not the additional command delta; consumed entity is not verified.'
        return result
    result.update(consume_per_command=fmt(max(0,value)),capacity_gain_on_completion=fmt(max(0,-value)))
    if re.search(r'two\s+\w+\s+hatch from a single cocoon',desc,re.I) and value>0:
        result['consume_per_command']=fmt(value*2)
        result['command_outputs']=2
    # Do not infer unmentioned consumed-worker or morph refunds.
    return result

def candidate_quantities(tasks):
    """Duplicate branch demands form a range until the model reconciles them."""
    rows={}
    branches={}
    for index,t in enumerate(tasks):
        name=t['name'];count=int(t.get('count') or 0)
        if count<=0:continue
        row=rows.setdefault(name,{'name':name,'count_if_merged':0,'count_if_all_added':0})
        branch=t.get('branch') or str(index)
        subtotal=branches.setdefault(name,{})
        subtotal[branch]=subtotal.get(branch,0)+count
        row['count_if_merged']=max(subtotal.values())
        row['count_if_all_added']+=count
    return list(rows.values())

def supply_budget(tasks,facts,observation):
    """Expose current availability, future capacity, quantities and conditional deficits."""
    view=state_view(observation);eco=view['economy'];lookup={f['name']:f for f in facts}
    used=number(eco.get('supply_used'));cap=number(eco.get('supply_cap'));free=number(eco.get('supply_left'))
    if free is None and used is not None and cap is not None:free=cap-used
    current_free=free if free is not None else 0
    cap_headroom=max(0,200-cap) if cap is not None else None
    unknown=[];consumers=[];proposed_providers=[];consume_low=consume_high=planned_gain=0.0
    release=0.0;remaining=max(0,current_free);first_shortage=None
    for t in candidate_quantities(tasks):
        fact=lookup.get(t['name'],{});pop=fact.get('population') or {}
        consume=number(pop.get('consume_per_command'));gain=number(pop.get('capacity_gain_on_completion'))
        if consume is None or gain is None:unknown.append(t['name'])
        if consume is not None:
            consume_low+=consume*t['count_if_merged'];consume_high+=consume*t['count_if_all_added']
            if consume>0:
                fits=max(0,min(t['count_if_merged'],int(remaining//consume)))
                row={**t,'consumes_each':fmt(consume),'consumes_merged_total':fmt(consume*t['count_if_merged']),
                     'adds_capacity':fmt(gain),'can_fit_before_any_new_supply_completes':fits,'ref':fact.get('ref')}
                if fits<t['count_if_merged']:
                    row['must_wait_for_new_capacity_before_copy']=fits+1
                    if first_shortage is None:first_shortage={'name':t['name'],'copy':fits+1}
                consumers.append(row);remaining=max(0,remaining-consume*t['count_if_merged'])
        if gain is not None and gain>0:
            planned_gain+=gain*t['count_if_merged']
            proposed_providers.append({**t,'adds_capacity_each_on_completion':fmt(gain),'consumes_each':fmt(consume),'ref':fact.get('ref')})
        release+=max(0,number(pop.get('release_on_issue')) or 0)*t['count_if_merged']
    pending=[];pending_gain=0.0
    for name,count in view['pending'].items():
        fact=lookup.get(name,{});gain=number((fact.get('population') or {}).get('capacity_gain_on_completion'))
        if gain is not None and gain>0:
            amount=gain*count;pending_gain+=amount
            pending.append({'name':name,'count':count,'future_capacity':fmt(amount),'usable_now':False,'ref':fact.get('ref')})
    if cap_headroom is not None:
        pending_gain=min(pending_gain,cap_headroom)
        effective_planned=min(planned_gain,max(0,cap_headroom-pending_gain))
    else:effective_planned=planned_gain
    raw_gap=max(0,consume_low-current_free)
    after_pending=max(0,consume_low-current_free-pending_gain)
    after_planned=max(0,consume_low-current_free-pending_gain-effective_planned)
    cap_impossible=cap_headroom is not None and raw_gap>cap_headroom
    options=[]
    for fact in facts:
        pop=fact.get('population') or {};gain=number(pop.get('capacity_gain_on_completion'))
        if gain is None or gain<=0:continue
        reqs=fact.get('requirements') or []
        options.append({'name':fact['name'],'adds_capacity_each_on_completion':fmt(gain),
            'consumes_each':fmt(number(pop.get('consume_per_command'))),
            'copies_needed_after_existing_pending_finish':None if cap_impossible else math.ceil(after_pending/gain),
            'extra_copies_beyond_proposed_plan':None if cap_impossible else math.ceil(after_planned/gain),
            'requires':[{'entity':r.get('entity'),'status':r.get('status','unknown')} for r in reqs],
            'cost':{k:(fact.get('cost') or {}).get(k) for k in ['minerals','gas']},'ref':fact.get('ref')})
    options.sort(key=lambda x:sum(number(x['cost'].get(k)) if number(x['cost'].get(k)) is not None else 100000 for k in ['minerals','gas'])/x['adds_capacity_each_on_completion'])
    if free is None or cap is None:
        instruction='Current supply observation is incomplete. Numeric gaps below are conditional estimates, not proof that commands fit.'
    elif raw_gap==0:
        instruction='Current free supply covers the KNOWN merged demand. Do not add providers merely to clear an old provider queue.'
    elif cap_impossible:
        instruction='The 200 supply ceiling prevents fitting this demand. More providers cannot fix it; reduce/defer consumers. Do not invent future losses.'
    elif after_pending==0:
        instruction='Existing committed providers can cover the known demand AFTER completion. Wait for them; do not duplicate them solely for this gap.'
    else:
        instruction='Schedule enough provider COMPLETIONS before the marked excess copies. Consumers spend supply; they do NOT increase capacity. A provider placed later cannot supply an earlier command until it completes.'
    return {'instruction':instruction,'current':{'used':fmt(used),'cap':fmt(cap),'free_now':fmt(free),'maximum_cap':200},
        'known_demand':{'additional_consumption_if_overlaps_merged':fmt(consume_low),'if_all_branch_counts_added':fmt(consume_high),
            'capacity_gap_before_any_new_completion':fmt(raw_gap),'gap_after_committed_supply_completes':fmt(after_pending),
            'gap_after_committed_and_proposed_supply_complete':fmt(after_planned),'complete_knowledge':not unknown and free is not None and cap is not None},
        'first_consumer_needing_new_capacity':first_shortage,'consumers':consumers,'proposed_providers':proposed_providers,
        'committed_future_supply':pending,'provider_options':options[:2],'unknown_command_effects':unknown,
        'notes':{'overlapping_branches':'Merged count is a planning lower bound, not an automatic choice. Recompute if choosing larger quantities.',
                 'committed_supply':'Already in progress; adds no usable supply now. Only providers verified by this source are counted.',
                 'potential_release_from_consumed_units_not_credited_yet':fmt(release),
                 'availability':'Provider requirements and resources still apply. Unverified effects must not be assumed to be zero.',
                 'strategy_owner':'The LLM decides quantities and order; this module does not modify the queue.'}}

def final_supply_audit(names,facts,observation):
    """Diagnostic only: identify prefixes that wait for a later supply provider."""
    lookup={f['name']:f for f in facts};eco=observation.get('economy') or {}
    free=float(eco.get('supply_left') or 0);cap=float(eco.get('supply_cap') or 0)
    for name,count in state_view(observation)['pending'].items():
        gain=number(((lookup.get(name) or {}).get('population') or {}).get('capacity_gain_on_completion'))
        if gain and gain>0:
            committed_gain=min(count*gain,max(0,200-cap));cap+=committed_gain;free+=committed_gain
    waits=[];unknown=[];zero_gain_providers=[]
    for i,name in enumerate(names,1):
        pop=(lookup.get(name) or {}).get('population') or {}
        consume=number(pop.get('consume_per_command'));gain=number(pop.get('capacity_gain_on_completion'))
        if consume is None or gain is None:unknown.append(name);continue
        if consume>0 and free<consume:waits.append({'position':i,'name':name,'free_if_previous_supply_completes':fmt(free),'required':fmt(consume)})
        free-=consume
        actual_gain=min(gain,max(0,200-cap));cap+=actual_gain;free+=actual_gain
        if gain>0 and actual_gain==0:zero_gain_providers.append(i)
    return {'conditional_on_prior_and_committed_providers_completing':True,'blocked_prefixes':waits,'unknown_names':sorted(set(unknown)),
            'providers_that_add_nothing_at_cap':zero_gain_providers,'automatic_repair':False}

def supply_reminder(budget):
    """Short numerical advice for models that struggle with deeply nested evidence."""
    cur=budget['current'];demand=budget['known_demand']
    lines=[f"Supply now: used {cur['used']} / cap {cur['cap']}; FREE NOW = {cur['free_now']}."]
    for c in budget['consumers']:
        lines.append(f"{c['count_if_merged']} {c['name']} commands need {c['count_if_merged']} x {c['consumes_each']} = {c['consumes_merged_total']} supply; they add {c['adds_capacity']} capacity each.")
    lines.append(f"Known merged demand = {demand['additional_consumption_if_overlaps_merged']}; shortage before any new completion = {demand['capacity_gap_before_any_new_completion']}.")
    for c in budget['committed_future_supply']:
        lines.append(f"{c['count']} {c['name']} ALREADY IN PROGRESS: +{c['future_capacity']} only AFTER completion, not usable now.")
    first=budget['first_consumer_needing_new_capacity']
    if first:lines.append(f"In the candidate sequence, new capacity must complete BEFORE {first['name']} copy #{first['copy']}.")
    if cur['cap']==200:
        lines.append('CAP ALREADY 200: more providers add ZERO capacity. Remove unnecessary provider carry-over; limit/defer excess consumers.')
    elif demand['gap_after_committed_supply_completes']>0:
        for p in budget['provider_options'][:1]:
            lines.append(f"Supply option: {p['name']} adds {p['adds_capacity_each_on_completion']} on completion and consumes {p['consumes_each']}; {p['copies_needed_after_existing_pending_finish']} copies cover the gap after existing pending supply, including any copies already proposed. Cost each {p['cost']}. Conditions: {p['requires']}.")
    else:lines.append('No additional provider is needed for this KNOWN demand after existing pending supply; do not add one only because it appears in the knowledge.')
    if budget['unknown_command_effects']:lines.append('Unknown supply effects: '+', '.join(budget['unknown_command_effects'])+'. Do not assume zero.')
    lines.append(budget['instruction'])
    return '\n'.join(lines)
