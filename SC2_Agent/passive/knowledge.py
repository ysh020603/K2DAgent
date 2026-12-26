"""Passive knowledge providers for the shared decision runner."""
from __future__ import annotations
import json,re
from .state import state_view,relation_status,annotate_relations,canonical
from .supply import supply_budget,kb_population,static_population,number,supply_reminder
from .ordering import suggest_order
from .retrieval.graph_rag import GRAPH_VARIANTS, SOURCES

def concise_ordering_advice(advice,tasks):
    """Retain source facts and conditions without repeating three nested copies."""
    names={t['name'] for t in tasks};rows=[];cap=((advice.get('supply_budget') or {}).get('current') or {}).get('cap')
    for f in advice.get('facts',[]):
        row={'name':f['name'],'ref':f.get('ref'),'cost_each_command':f.get('cost'),
             'supply_effect_each_command':f.get('population')}
        for key in ['kind','owned','pending']:
            if key in f:row[key]=f[key]
        gain=number((f.get('population') or {}).get('capacity_gain_on_completion'))
        if gain is not None and cap is not None and gain>0:
            row['actual_capacity_gain_if_completed_now']=min(gain,max(0,200-cap))
            if cap==200:row['capacity_warning']='Adds ZERO capacity at the current cap. Do not request this solely for supply.'
        if f['name'] in names or f['name'] in (advice.get('ordering_suggestion') or {}).get('suggested_order',[]):
            for status in ['satisfied','in_progress','missing']:
                row['requires_'+status]=[r.get('entity') or r.get('any_of') for r in f.get('requirements',[]) if r.get('status')==status]
            row['full_requirements_known']=f.get('requirements_known',False)
            row['producer_conditions']=[{'any_of':r.get('any_of') or [r.get('entity')],'status':r.get('status')}
                for r in f.get('requirements',[]) if r.get('condition_kind')=='producer']
        rows.append(row)
    suggestion=dict(advice.get('ordering_suggestion') or {});grouped=[]
    for name in suggestion.pop('suggested_order',[]):
        if grouped and grouped[-1]['name']==name and grouped[-1]['count']<12:grouped[-1]['count']+=1
        else:grouped.append({'name':name,'count':1})
    suggestion['suggested_tasks']=grouped
    result={'source':advice.get('source'),'conditional_ordering_suggestion':suggestion,'facts':rows,
            'relation_meaning':'satisfied=already done, keep the relation but do not duplicate; in_progress=wait; missing=arrange first; unknown=unverified.'}
    if advice.get('source') in (SOURCES[v] for v in GRAPH_VARIANTS):
        # Retrieved entity descriptions already carry the static properties.
        relevant=names | set((advice.get('ordering_suggestion') or {}).get('suggested_order',[]))
        keys=('name','requires_satisfied','requires_in_progress','requires_missing','producer_conditions')
        result['facts']=[{k:r[k] for k in keys if k in r} for r in rows if r['name'] in relevant]
    if advice.get('documents'):result['documents']=advice['documents']
    if advice.get('uncertainties'):result['uncertainties']=advice['uncertainties']
    if advice.get('evidence_status'):result['evidence_status']=advice['evidence_status']
    if advice.get('supply_budget'):result['supply_reminder']=supply_reminder(advice['supply_budget'])
    return result

def ordering_packet(source,tasks,facts,obs,**extra):
    # Budget and relation reminders are supplied together before the final LLM call.
    view=state_view(obs)
    for fact in facts:
        for req in fact.get('requirements',[]):
            req['status']=relation_status(req.get('any_of') or req.get('entity'),view)
    relations=limited({'relations':annotate_relations(tasks,facts,obs)},6500)['relations']
    from SC2_Agent.naive.knowledge_tools import race_unit_names,race_upgrade_names
    allowed=race_unit_names(obs['own_race'])+race_upgrade_names(obs['own_race'])
    return {'source':source,'supply_budget':supply_budget(tasks,facts,obs),'relations':relations,'facts':facts,
        'ordering_suggestion':suggest_order(tasks,facts,obs,allowed),**extra}

def limited(value, max_chars=10000):
    """Remove complete low-rank records, never split JSON or evidence text."""
    data=json.loads(json.dumps(value))
    while len(json.dumps(data,ensure_ascii=False))>max_chars:
        lists=[v for k,v in data.items() if isinstance(v,list) and len(v)>1]
        if not lists: break
        max(lists,key=lambda v:len(json.dumps(v))).pop()
    return data

class KBProvider:
    source_name='structured_graph_passive'
    def __init__(self):
        from .knowledge_store import KnowledgeStore
        from .command_facts import CommandFacts
        self.store=KnowledgeStore();self.commands=CommandFacts(self.store);self.context={};self._cards={}
    def bind(self,obs):self.context=obs
    def card(self,name):
        if name not in self._cards:
            raw=self.store.entity(name) or {};cost=self.store.cost(name)
            if self.store.entity_types.get(name)=='Upgrade':
                raw={**raw,'supply':0,'cost':{**(raw.get('cost') or {}),'supply':0}}
            population=kb_population(raw,cost,self.store.entity(cost.get('consumed_entity')))
            self._cards[name]={'name':name,'kind':self.store.entity_types.get(name),'cost':{**cost,'supply':population['consume_per_command']},
                'population':population,
                'time_seconds':self.store.build_time_seconds(name),'attack_layers':self.store.weapon_layers(name),
                'is_worker':bool(raw.get('is_worker')),'is_townhall':bool(raw.get('is_townhall')),
                'needs_geyser':bool(raw.get('needs_geyser')),
                'description':' '.join(raw.get('description',[]) if isinstance(raw.get('description'),list) else [str(raw.get('description') or '')])[:400],
                'ref':'entity:'+name}
        item=dict(self._cards[name]);view=state_view(self.context)
        race=self.context.get('own_race') or self.store.race(name)
        item.update(self.commands.for_observation(name,view,race))
        item['owned']=view['complete'].get(name,0);item['pending']=view['pending'].get(name,0)
        return item
    def query_development_frontier(self,obs,allowed):
        self.bind(obs);view=state_view(obs);eco=view['economy'];candidates=[]
        attack_view=(obs.get('combat') or {}).get('automated_attack_selection') or {}
        excluded={canonical(obs['own_race'],n) for n,count in attack_view.get('excluded_nonworker_unit_counts',{}).items() if count>0}
        for name in allowed:
            if not self.store.resolve(name):continue
            item=self.card(name)
            if item['kind']=='Upgrade' and (item['owned'] or item['pending']):continue
            missing=sum(x['status']!='satisfied' for x in item['requirements'])
            if missing>3:continue
            score=100-15*missing
            if not item['requirements_known']:score-=50
            if float(item['cost'].get('gas') or 0)>0 and float(eco.get('vespene_per_min') or 0)<=0:score-=60
            if item['is_worker']:score+=35 if eco.get('supply_workers',0)<eco.get('ideal_worker_count',0) else -40
            # Provide frontier facts, without a fixed race build route.
            if name.lower() in {'supplydepot','pylon','overlord'}:score+=40 if eco.get('supply_left',0)<5 else 2
            if (item['population'].get('capacity_gain_on_completion') or 0)>0 and eco.get('supply_cap',0)>=200:score-=120
            if item['needs_geyser'] and eco.get('vespene_per_min',0)<=0:score+=12
            if item['attack_layers']:score+=10
            if item['attack_layers'] and name in excluded:score-=30
            if item['kind']=='Building' and item['owned']:score-=25
            candidates.append((score,name,item))
        candidates.sort(key=lambda r:(-r[0],r[1]));selected=[];categories={}
        # Preserve a mix of factual roles before filling the remaining budget.
        # Otherwise repeated building cards can push all basic army evidence out.
        essential=[]
        for predicate,limit in [(lambda c:c['is_worker'],1),
            (lambda c:(c['population'].get('capacity_gain_on_completion') or 0)>0 and not c['is_townhall'],1),
            (lambda c:c['kind']=='Unit' and bool(c['attack_layers']),2)]:
            essential.extend([r for r in candidates if predicate(r[2])][:limit])
        sequence=essential+[r for r in candidates if r[1] not in {v[1] for v in essential}]
        for _,name,item in sequence:
            kind=item['kind'];limit={'Building':6,'Unit':6,'Upgrade':3}.get(kind,3)
            if categories.get(kind,0)>=limit:continue
            compact={k:item[k] for k in ['name','ref','kind','cost','owned','pending','requirements_known']}
            compact['population']={k:item['population'].get(k) for k in ['consume_per_command','capacity_gain_on_completion','release_on_issue']}
            compact['requirements']=[{'any_of':r.get('any_of') or [r['entity']],
                'status':r['status'],'kind':r.get('condition_kind','technology')} for r in item['requirements']]
            compact['role']=('worker' if item['is_worker'] else 'supply_provider' if (item['population'].get('capacity_gain_on_completion') or 0)>0 else 'combat' if item['attack_layers'] else kind)
            if item['attack_layers'] and name in excluded:
                compact['automated_attack_note']='Observed as EXCLUDED from the common automatic attack script. May defend/support, but more of this unit does not grow the attack-eligible force.'
            compact['missing_requirements']=list(dict.fromkeys(r['entity'] for r in item['requirements'] if r['status']=='missing'))
            compact['gas_income_missing']=float(item['cost'].get('gas') or 0)>0 and float(eco.get('vespene_per_min') or 0)<=0
            if item['is_worker']:
                gap=max(0,float(eco.get('ideal_worker_count') or 0)-float(eco.get('supply_workers') or 0)-item['pending'])
                compact['worker_demand_from_observation']={'additional_workers_to_current_ideal':gap,
                    'population_needed_for_that_gap':gap*float(item['population'].get('consume_per_command') or 0),
                    'current_free_population':eco.get('supply_left'), 'note':'Workers harvest income. They are not produced automatically. Compare this gap with available production/resources.'}
            selected.append(compact);categories[kind]=categories.get(kind,0)+1
            if len(selected)>=10:break
        return limited({'source':self.source_name,'worker_gap_to_current_ideal':max(0,float(eco.get('ideal_worker_count') or 0)-float(eco.get('supply_workers') or 0)),
            'frontier':selected,'interpretation':'Candidate facts, not commands. Select a useful affordable subset for the next interval.'},9500)
    def analyze_enemy_and_counters(self,obs,allowed):
        self.bind(obs);enemy=obs.get('enemy_current_visible') or obs.get('enemy_observed') or {};view=state_view(obs)
        packets=[]
        for raw,n in list(enemy.items())[:8]:
            target=self.store.resolve(raw)
            if not target:continue
            options=[]
            for candidate in self.store.combat_units(obs['own_race'],allowed):
                score,refs=self.store.relation_score(candidate,target)
                if score<=0:continue
                item=self.card(candidate);missing=sum(x['status']!='satisfied' for x in item['requirements'])
                options.append((score-.3*missing,candidate,item,refs))
            options.sort(key=lambda r:(-r[0],r[1]))
            packets.append({'enemy':target,'count':n,'visible':raw in (obs.get('enemy_current_visible') or {}),
                'observation_age_seconds':obs.get('enemy_observation_age_seconds'),
                'counter_options':[{'unit':self.counter_card(x[2]),'relation_refs':x[3]} for x in options[:2]],
                'caution':'Counter relations depend on scale, upgrades and positioning; a sighting does not prove an imminent attack.'})
        return limited({'source':self.source_name,'enemy_evidence':packets,'unscouted':not bool(enemy)},9500)
    @staticmethod
    def counter_card(item):
        # The decision vocabulary is entity names. Raw execution ability IDs
        # belong to diagnostics, not to the model's candidate name field.
        card={k:v for k,v in item.items() if k not in {'command','execution_mode'}}
        card['requirements']=[{k:v for k,v in r.items() if k not in {'source_command','note'}} for r in item['requirements']]
        return card
    def advise(self,tasks,obs):
        from SC2_Agent.naive.knowledge_tools import race_unit_names,race_upgrade_names
        self.bind(obs);names=list(dict.fromkeys(t['name'] for t in tasks))
        providers=[]
        for n in race_unit_names(obs['own_race']):
            if not self.store.resolve(n):continue
            card=self.card(n);gain=number(card['population'].get('capacity_gain_on_completion'))
            if gain and gain>0:providers.append(card)
        providers.sort(key=lambda c:(sum(r['status']!='satisfied' for r in c['requirements']),
            (float(c['cost'].get('minerals') or 0)+float(c['cost'].get('gas') or 0))/c['population']['capacity_gain_on_completion']))
        names.extend(c['name'] for c in providers[:2])
        names.extend(n for n in state_view(obs)['pending'] if any(c['name']==n for c in providers))
        names=list(dict.fromkeys(names));allowed=set(race_unit_names(obs['own_race'])+race_upgrade_names(obs['own_race']))
        for n in names:
            if not self.store.resolve(n):continue
            for req in self.card(n)['requirements']:
                parent=req['entity']
                if req['status']=='missing' and parent in allowed and parent not in names and len(names)<40:names.append(parent)
        facts=[{k:v for k,v in self.card(n).items() if k in {'name','ref','cost','population','requirements','requirements_known','owned','pending','time_seconds','is_worker','is_townhall','kind','command','execution_mode'}}
            for n in dict.fromkeys(names) if self.store.resolve(n)]
        return ordering_packet(self.source_name,tasks,facts,obs)

class TextProvider:
    def __init__(self,variant):
        if variant=='bm25':
            from .retrieval.bm25_backend import BM25KnowledgeProvider
            self.provider=BM25KnowledgeProvider()
        elif variant=='dense':
            from .retrieval.dense_backend import DenseKnowledgeProvider
            self.provider=DenseKnowledgeProvider()
        else:
            from .retrieval.hybrid_backend import HybridKnowledgeProvider
            self.provider=HybridKnowledgeProvider()
        self.source_name=self.provider.source_name
    def bind(self,obs):self.provider.bind(obs)
    def fetch(self,obs,topic,tasks=()):
        self.bind(obs)
        names=' '.join(dict.fromkeys(t['name'] for t in tasks))
        own=' '.join(list(state_view(obs)['complete'])[:18])
        enemy=' '.join(list(obs.get('enemy_current_visible') or obs.get('enemy_observed') or {})[:12])
        intent={'development':'development economy supply production prerequisites costs next technology',
                'enemy':'enemy threats counters anti air detection feasible response',
                'ordering':'requirements built from production costs supply upgrade prerequisites'}[topic]
        query=f"StarCraft II {obs['own_race']} versus {obs.get('enemy_race')} {intent}. Own: {own}. Enemy: {enemy}. Tasks: {names}."
        packet=self.provider.retrieve(query,top_k=5,max_chars=6500)
        # Strip ranking diagnostics from LLM input; they remain in retrieval logs.
        docs=[{'ref':d['chunk_id'],'source_path':d['source_path'],'text':d['text']} for d in packet.get('documents',[])]
        unique=[];seen=set()
        for d in docs:
            fingerprint=d['text'][:160]
            if fingerprint not in seen:unique.append(d);seen.add(fingerprint)
        return limited({'source':self.source_name,'topic':topic,'documents':unique},7500)
    def query_development_frontier(self,obs,allowed):return self.fetch(obs,'development')
    def analyze_enemy_and_counters(self,obs,allowed):return self.fetch(obs,'enemy')
    def advise(self,tasks,obs):
        packet=self.fetch(obs,'ordering',tasks)
        facts=text_table_facts(packet.get('documents',[]),obs['own_race'])
        return ordering_packet(self.source_name,tasks,facts,obs,documents=packet['documents'],
            interpretation='Derive ordering only from supplied passages and observation. Unverified conditions remain unknown.')

def text_table_facts(documents,race):
    """Read only explicit fields in retrieved Markdown. Never consult a graph."""
    from SC2_Agent.naive.knowledge_tools import race_unit_names,race_upgrade_names
    catalog=race_unit_names(race)+race_upgrade_names(race)
    norm=lambda s:re.sub(r'[^a-z0-9]','',s.lower())
    lookup={norm(n):n for n in catalog}
    facts=[]
    for doc in documents:
        body=doc['text'];title=next((x.lstrip('# ').strip() for x in body.splitlines() if x.startswith('# ')),'')
        name=lookup.get(norm(title))
        if not name:continue
        fact={'name':name,'ref':doc['ref'],'cost':{},'requirements':[],'requirements_known':False}
        for line in body.splitlines():
            columns=[x.strip() for x in line.strip().strip('|').split('|')]
            if len(columns)!=2:continue
            field,value=columns
            if field.lower()=='cost':
                for label,key in [('Minerals','minerals'),('Gas','gas'),('Supply','supply')]:
                    match=re.search(r'\b'+label+r'\s*(-?[0-9]+(?:\.[0-9]+)?)',value,re.I)
                    if match:fact['cost'][key]=float(match.group(1))
            elif field.lower() in {'requirements','built from','produced from'}:
                # Preserve raw wording for ambiguous alternatives, spatial power, and conditions.
                fact.setdefault('raw_conditions',[]).append(value)
                if re.search(r'\bor\b|/|power|creep',value,re.I):continue
                normalized=norm(value)
                names=[n for n in catalog if norm(n) in normalized and n!=name]
                # Remove substring matches such as Gateway inside Warpgate-specific labels.
                names=[n for n in names if not any(norm(n)!=norm(other) and norm(n) in norm(other) for other in names)]
                fact['requirements'].extend({'entity':n,'evidence_quote':line} for n in names)
                fact['requirements_known']=bool(names)
        supply=fact['cost'].get('supply')
        provided=re.search(r'provides?\s+(?:the\s+\w+\s+player\s+with\s+)?(\d+)\s+(?:Psi\s+)?supply',body,re.I)
        if provided:supply=-float(provided.group(1))
        fact['population']=static_population(supply,body)
        fact['cost']['supply']=fact['population']['consume_per_command']
        if fact['cost'] or fact['requirements'] or fact.get('raw_conditions'):facts.append(fact)
    return facts

class NodeProvider:
    source_name='static_nodes_no_edges'
    def __init__(self):
        from .retrieval.node_only_backend import NodeOnlyKnowledgeProvider
        self.provider=NodeOnlyKnowledgeProvider()
    def bind(self,obs):self.provider.bind(obs)
    def fetch(self,obs,topic,tasks=()):
        self.bind(obs)
        p=self.provider
        names=[]
        keys=['enemy_current_visible','enemy_observed'] if topic=='enemy' else ['own_completed','own_under_construction','own_active_queues']
        raw_names=[t['name'] for t in tasks]
        for key in keys:raw_names.extend((obs.get(key) or {}).keys())
        raw_names.extend(obs.get('uncommitted_macro_queue') or [])
        for raw in raw_names:
            n=p._resolve(raw)
            if n and n not in names:names.append(n)
        nodes=[]
        for name in names[:16]:
            card=dict(p.nodes[name]);card['ref']='node:'+name
            desc=card.get('description')
            card['population']=static_population(card.get('supply'),desc,card.get('entity_type',''))
            card['supply']=card['population']['consume_per_command']
            if desc:card['description']=str(desc)[:500]
            nodes.append(card)
        return limited({'source':self.source_name,'topic':topic,'nodes':nodes,'edge_traversal':False},10000)
    def query_development_frontier(self,obs,allowed):return self.fetch(obs,'development')
    def analyze_enemy_and_counters(self,obs,allowed):return self.fetch(obs,'enemy')
    def advise(self,tasks,obs):
        packet=self.fetch(obs,'ordering',tasks)
        facts=[{'name':n['name'],'ref':n['ref'],'population':n['population'],'is_worker':n.get('is_worker'),'is_townhall':n.get('is_townhall'),
            'cost':{k:n.get(k) for k in ['minerals','gas','supply']}} for n in packet['nodes']]
        return ordering_packet(self.source_name,tasks,facts,obs,nodes=packet['nodes'],edge_traversal=False,
            relation_coverage='Graph prerequisites are unavailable; do not treat their absence as satisfied.')

class RecallProvider:
    source_name='llm_internal_knowledge_only'
    def bind(self,obs):pass

def make_provider(variant):
    if variant in GRAPH_VARIANTS:
        from .retrieval.graph_rag.provider import GraphProvider
        return GraphProvider(variant)
    if variant=='kb':return KBProvider()
    if variant=='recall':return RecallProvider()
    if variant=='node_only':return NodeProvider()
    return TextProvider(variant)
