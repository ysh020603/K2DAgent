"""Conditional ordering suggestions from the supplied source, never queue mutation."""
from .state import state_view
from .supply import number,fmt,candidate_quantities

def suggest_order(tasks,facts,observation,allowed):
    view=state_view(observation);eco=view['economy'];lookup={f['name']:f for f in facts}
    allowed=set(allowed);order=[];notes=[];deferred=[];planned={};inserted=set()
    cap=number(eco.get('supply_cap'));free=number(eco.get('supply_left'))
    bank={k:number(eco.get(k)) or 0 for k in ['minerals','vespene']}
    # This is explicitly a one-minute income estimate, not current-bank availability.
    budget={'minerals':bank['minerals']+(number(eco.get('minerals_per_min')) or 0),
            'gas':bank['vespene']+(number(eco.get('vespene_per_min')) or 0)}
    pending_gain=0
    if cap is not None and free is not None:
        for name,count in view['pending'].items():
            gain=number(((lookup.get(name) or {}).get('population') or {}).get('capacity_gain_on_completion'))
            if gain and gain>0:
                delta=min(gain*count,max(0,200-cap));pending_gain+=delta;cap+=delta;free+=delta
        if pending_gain:notes.append(f'Existing committed supply must COMPLETE before using its +{fmt(pending_gain)} capacity; do not build a duplicate for that capacity.')
    providers=[f for f in facts if f['name'] in allowed and (number((f.get('population') or {}).get('capacity_gain_on_completion')) or 0)>0
        and all(number((f.get('cost') or {}).get(k)) is not None for k in ['minerals','gas'])
        and f.get('requirements_known') and all(r.get('status')=='satisfied' for r in f.get('requirements',[]))]
    providers.sort(key=lambda f:(sum(number((f.get('cost') or {}).get(k)) or 0 for k in ['minerals','gas']))/f['population']['capacity_gain_on_completion'])

    def add(name,quantity,path=()):
        nonlocal cap,free
        if len(order)>=32:return False
        f=lookup.get(name)
        if name in path or name not in allowed or not f:
            deferred.append({'name':name,'reason':'No verified producible prerequisite path in this source.'});return False
        if not f.get('requirements_known'):
            deferred.append({'name':name,'reason':'Full prerequisites are unknown; inspect source before accepting.'});return False
        cost=f.get('cost') or {};pop=f.get('population') or {}
        consume=number(pop.get('consume_per_command'));gain=number(pop.get('capacity_gain_on_completion'))
        if consume is None or gain is None or any(number(cost.get(k)) is None for k in ['minerals','gas']):
            deferred.append({'name':name,'reason':'Command cost/population effect unknown.'});return False
        for req in f.get('requirements',[]):
            status=req.get('status');choices=req.get('any_of') or [req.get('entity')]
            parent=next((n for n in choices if planned.get(n)),req.get('entity'))
            if status=='satisfied':continue
            if status=='in_progress':
                notes.append(f'{parent} is ALREADY IN PROGRESS: wait for completion before {name}; do not duplicate it.');continue
            if not parent or parent in path or parent==name:
                deferred.append({'name':name,'reason':'Unknown/ambiguous prerequisite or cycle.'});return False
            if req.get('condition_kind')=='producer' and not any(n in allowed for n in choices):
                deferred.append({'name':name,'reason':f'Producer {" or ".join(choices)} is unavailable now and is not a direct production command. Wait for its recovery; do not issue it as a task.'});return False
            if not planned.get(parent):
                if not add(parent,1,path+(name,)):
                    deferred.append({'name':name,'reason':f'{parent} must COMPLETE first; no safe suggestion for it.'});return False
                inserted.add(parent)
            notes.append(f'{parent} is missing now and must COMPLETE BEFORE {name}. Listing it earlier is a proposal, not a completed condition.')
        for _ in range(quantity):
            if len(order)>=32:break
            if cap is not None and cap>=200 and gain>0 and not f.get('is_townhall'):
                deferred.append({'name':name,'reason':'No population capacity gain at cap 200; retain only for a separately justified non-supply role.'});return False
            if any(cost[k]>budget[k] for k in ['minerals','gas']):
                deferred.append({'name':name,'reason':'Beyond current bank plus one minute of observed income; defer or reduce quantity.'});return False
            if consume>0:
                if free is None or cap is None:
                    deferred.append({'name':name,'reason':'Current supply observation unknown.'});return False
                while free<consume:
                    if not providers or cap>=200 or len(order)>=31:
                        deferred.append({'name':name,'reason':'Cannot cover remaining population with verified providers; reduce/defer consumers.'});return False
                    provider=next((p for p in providers if all((p.get('cost') or {}).get(k,1e20)<=budget[k] for k in ['minerals','gas'])),None)
                    if not provider or not add(provider['name'],1,path+(name,)):
                        deferred.append({'name':name,'reason':'No affordable verified population provider.'});return False
                    inserted.add(provider['name'])
                    notes.append(f"{provider['name']} must COMPLETE before the next {name}; capacity is unavailable until then.")
            order.append(name);planned[name]=planned.get(name,0)+1
            for key in ['minerals','gas']:budget[key]-=cost[key]
            if free is not None:free-=consume
            if cap is not None and free is not None:
                actual=min(gain,max(0,200-cap));cap+=actual;free+=actual
        return True

    rows=candidate_quantities(tasks)
    priorities={name:max(int(t.get('priority') or 3) for t in tasks if t['name']==name) for name in {t['name'] for t in tasks}}
    rows.sort(key=lambda r:(not bool((lookup.get(r['name']) or {}).get('is_worker')),-priorities[r['name']],
        sum(q.get('status')=='missing' for q in (lookup.get(r['name']) or {}).get('requirements',[]))))
    for row in rows:
        name=row['name'];quantity=row['count_if_merged'];f=lookup.get(name) or {}
        if f.get('kind')=='Upgrade':
            if view['complete'].get(name) or view['pending'].get(name):
                notes.append(f'{name} is already completed or committed; do not request this same research again.');quantity=0
            elif quantity>1:
                notes.append(f'{name} is one research level, not a batch of units; one completion suffices.');quantity=1
        if f.get('is_worker') and number(eco.get('ideal_worker_count')) is not None and number(eco.get('supply_workers')) is not None:
            gap=max(0,int(eco['ideal_worker_count']-eco['supply_workers'])-view['pending'].get(name,0))
            if quantity>gap:notes.append(f'{name}: candidate {quantity}; current worker target needs only {gap} additional after committed workers. Larger growth needs a new justification.')
            quantity=min(quantity,gap)
        if name in inserted:quantity=max(0,quantity-planned.get(name,0))
        if quantity:add(name,quantity)
    return {'suggested_order':order,'conditional':True,'automatic_queue_repair':False,
        'assumptions':['Uses candidate quantities with branch overlaps merged; the LLM may choose differently.',
            'Income budget is bank plus 60 seconds at the observed rate, not cash available now.',
            'All earlier proposed and already committed prerequisites/providers must finish before their dependents.',
            'Producer throughput, spatial conditions and consumed-unit availability may impose further waits. No future worker release is credited.'],
        'critical_reminders':list(dict.fromkeys(notes))[:12],'deferred_or_unverified':deferred[:12],
        'source_refs':[lookup[n].get('ref') for n in dict.fromkeys(order)]}
