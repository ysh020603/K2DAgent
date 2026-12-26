"""Observation-only state semantics shared by all knowledge sources."""
from __future__ import annotations
import re
from SC2_Agent.naive.knowledge_tools import canonical_race_entity_name

def canonical(race, raw):
    text=str(raw or '')
    result=canonical_race_entity_name(race,text)
    if result: return result
    for token in re.findall(r'[A-Za-z][A-Za-z0-9_]*',text):
        result=canonical_race_entity_name(race,token)
        if result: return result
    return None

def counts(race, raw):
    out={}
    if isinstance(raw,list): raw={str(x):1 for x in raw if isinstance(x,str)}
    for name,number in (raw or {}).items():
        name=canonical(race,name) or str(name)
        try: number=max(0,int(number))
        except (TypeError,ValueError): continue
        if name and number: out[name]=out.get(name,0)+number
    return out

def state_view(obs):
    race=obs.get('own_race','terran')
    complete=counts(race,obs.get('own_completed'))
    complete.update(counts(race,obs.get('upgrades')))
    pending={}
    for key in ['own_under_construction','own_active_queues','own_workers_en_route']:
        for name,n in counts(race,obs.get(key)).items():
            pending[name]=max(pending.get(name,0),n)  # overlapping views of committed work
    return {'complete':complete,'pending':pending,'economy':dict(obs.get('economy') or {})}

def relation_status(condition, view, planned=()):
    alternatives=condition if isinstance(condition,list) else [condition]
    norm=lambda s:re.sub(r'[^a-z0-9]','',str(s).lower())
    ready={norm(k):v for k,v in view['complete'].items()};pending={norm(k):v for k,v in view['pending'].items()}
    if any(ready.get(norm(x),0)>0 for x in alternatives): return 'satisfied'
    if any(pending.get(norm(x),0)>0 for x in alternatives): return 'in_progress'
    return 'missing'

def compact_observation(obs, old_names=()):
    view=state_view(obs)
    packet={k:obs.get(k) for k in ['time_seconds','own_race','enemy_race','economy',
        'enemy_current_visible','enemy_observed','enemy_observation_age_seconds','combat','memory_flags','map_control']}
    feedback=[]
    for raw in obs.get('execution_feedback',[])[:8]:
        row=dict(raw);row['state']={'PENDING':'unstarted_queued','WAITING':'unstarted_blocked'}.get(row.get('state'),row.get('state'))
        feedback.append(row)
    packet.update(own_completed=view['complete'],own_committed_pending=view['pending'],
                  carry_over_uncommitted=list(old_names)[:32],unstarted_queue_feedback=feedback)
    return packet

def annotate_relations(tasks, facts, obs):
    view=state_view(obs);planned={t['name'] for t in tasks};result=[]
    for fact in facts:
        target=fact.get('name')
        if target not in planned: continue
        if not fact.get('requirements') and not fact.get('requirements_known'):
            result.append({'name':target,'relation':'requirements','status':'unknown','knowledge_ref':fact.get('ref'),
                           'advice':'This evidence does not establish the full prerequisite chain.'})
        for relation in fact.get('requirements',[]):
            choices=relation.get('any_of') or [relation.get('entity')]
            choices=[x for x in choices if x]
            status=relation_status(choices,view) if choices else 'unknown'
            result.append({'name':target,'relation':'requires','any_of':choices,'status':status,
                'planned_predecessor':[x for x in choices if x in planned],
                'blocking_now':status!='satisfied','knowledge_ref':fact.get('ref'),
                'advice':{'satisfied':'Condition already satisfied; retain relation, do not duplicate solely for this dependency.',
                          'in_progress':'Already committed; wait for completion, do not duplicate. ETA unknown unless observed.',
                          'missing':'Arrange this prerequisite first or defer dependent; planned is not completed.',
                          'unknown':'This source does not establish the condition.'}[status]})
        cost=fact.get('cost') or {}
        eco=view['economy']
        demand=sum(int(t.get('count') or 0) for t in tasks if t['name']==target)
        supply_each=cost.get('supply')
        if isinstance(supply_each,(int,float)) and supply_each>0 and demand*supply_each>float(eco.get('supply_left') or 0):
            result.append({'name':target,'relation':'quantity_supply_constraint','knowledge_ref':fact.get('ref'),
                'candidate_quantity':demand,'supply_per_command':supply_each,'current_free_supply':eco.get('supply_left',0),
                'max_before_additional_supply':max(0,int(float(eco.get('supply_left') or 0)//supply_each)),
                'advice':'The full repeated quantity cannot fit now. Merge overlapping demand, and put enough supply completion before the excess commands.'})
        blockers=[]
        for key,actual in [('minerals','minerals'),('gas','vespene'),('supply','supply_left')]:
            need=cost.get(key)
            if isinstance(need,(int,float)) and need>max(0,float(eco.get(actual) or 0)):
                blockers.append({'resource':key,'required':need,'current':eco.get(actual,0),'status':'missing'})
        if float(cost.get('gas') or 0)>0 and float(eco.get('vespene_per_min') or 0)<=0:
            blockers.append({'resource':'gas_income','status':'missing','advice':'No gas income: provide gas infrastructure/workers or defer gas-consuming tasks.'})
        if blockers:result.append({'name':target,'relation':'resource_constraints','conditions':blockers,'knowledge_ref':fact.get('ref')})
        if view['pending'].get(target):result.append({'name':target,'relation':'already_committed','count':view['pending'][target],
            'advice':'Count this toward total-target demand; it is not yet a completed capability.'})
    known={f.get('name') for f in facts}
    result.extend({'name':name,'relation':'requirements','status':'unknown','advice':'No verified requirements available from this knowledge source.'} for name in sorted(planned-known))
    eco=view['economy']
    if float(eco.get('supply_left') or 0)<=0:
        result.insert(0,{'relation':'observed_supply_block','status':'missing','source':'observation',
            'advice':'Current free supply is nonpositive. Prioritize a feasible way to restore supply before more supply-consuming tasks; pending supply is not available yet.'})
    return result
