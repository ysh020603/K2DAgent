"""KB-only immediate command conditions; never flatten an entity's ancestry."""
import copy
from SC2_Agent.naive.knowledge_tools import action_candidates_for_entity,check_action_prerequisites,cost_for_action
from SC2_Agent.naive.knowledge_tools.check_action_prereqs import _entity_closure
from .state import relation_status


class CommandFacts:
    def __init__(self,store):
        self.store=store;self.cache={};self.closures={}

    def alternatives(self,choices,view):
        """Retain observed tech equivalents, separately from exact producers."""
        out=list(choices)
        for raw in list(view['complete'])+list(view['pending']):
            name=self.store.resolve(raw) or raw
            if name not in self.closures:self.closures[name]=_entity_closure({name})
            if set(choices)&self.closures[name] and name not in out:out.append(name)
        return out

    def templates(self,name,race):
        if race not in {'zerg','terran','protoss'}:return []
        key=(race,name)
        if key in self.cache:return self.cache[key]
        candidates=action_candidates_for_entity(race,name)
        rows=[]
        for candidate in candidates:
            report=check_action_prerequisites([],[candidate.ability_name])['ordered_reports'][0]
            if not report.get('known'):continue
            cost=cost_for_action(candidate.ability_name).get('cost') or {}
            rows.append({'command':candidate.ability_name,'execution_mode':candidate.execution_mode,
                         'report':report,'creation_cost':sum(float(cost.get(k) or 0) for k in ['minerals','gas'])})
        # Landing/unburrowing a previously owned entity is not creating an
        # additional one. Match the existing command-cost creation policy.
        if any(r['creation_cost']>0 for r in rows):rows=[r for r in rows if r['creation_cost']>0]
        self.cache[key]=rows
        return rows

    def for_observation(self,name,view,race):
        options=[]
        for template in self.templates(name,race):
            report=template['report'];conditions=[];seen=set()
            for raw in report.get('requirements',[]):
                choices=self.alternatives(raw.get('accepted_alternatives') or [raw['entity_name']],view)
                # Prefer a producible representative (e.g. BarracksTechLab)
                # while preserving all observed source alternatives.
                producible=[n for n in choices if action_candidates_for_entity(race,n)]
                preferred=raw['entity_name'] if raw['entity_name'] in producible else (producible or choices)[0]
                row={'entity':preferred,'any_of':choices,'condition_kind':'technology',
                     'source_command':template['command'],'status':relation_status(choices,view)}
                conditions.append(row);seen.add(tuple(sorted(choices)))
            producers=report.get('accepted_executors') or []
            if producers:
                producible=[n for n in producers if action_candidates_for_entity(race,n)]
                preferred=(producible or producers)[0]
                # Keep producer identity explicit even when also a tech condition.
                conditions.append({'entity':preferred,'any_of':producers,'condition_kind':'producer',
                    'source_command':template['command'],'status':relation_status(producers,view),
                    'note':'A producer must be available and able to execute this command; existence alone does not establish free slots or attachment.'})
            row={'command':template['command'],'execution_mode':template['execution_mode'],
                 'requirements':conditions,'requirements_known':True}
            score=(sum(c['status']=='missing' for c in conditions),sum(c['status']=='in_progress' for c in conditions),
                   template['creation_cost'],template['command'])
            options.append((score,row))
        if not options:return {'requirements':[],'requirements_known':False}
        return copy.deepcopy(min(options,key=lambda x:x[0])[1])
