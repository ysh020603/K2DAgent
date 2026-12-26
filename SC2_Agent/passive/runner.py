"""Fixed 3-decision-call pipeline; Recall adds exactly 3 knowledge calls."""
from __future__ import annotations
import json,time,re
from dataclasses import dataclass,field
from API_Tools.llm_caller import call_openai_detailed
from .state import canonical,compact_observation,annotate_relations
from .knowledge import limited,ordering_packet,concise_ordering_advice
from .supply import final_supply_audit
from .prompt import system_prompt,TASK_CONTRACT,FINAL_CONTRACT,RECALL_CONTRACT,RECALL_ORDERING_CONTRACT

PROTOCOL='passive_json_v1'

def compact_json_options(phase,names):
    # The shared transport chooses the endpoint's verified JSON constraint dialect.
    return {'response_format':response_schema(phase,names)}

def response_schema(phase,names):
    text={'type':'string','maxLength':240}
    entity_name={'type':'string','pattern':'^[A-Za-z][A-Za-z0-9_]{0,63}$'}
    if phase=='final_order':
        command={'type':'object','properties':{'name':entity_name,'count':{'type':'integer','minimum':1,'maximum':12}},
                 'required':['name','count'],'additionalProperties':False}
        properties={'reason':text,'ordered_tasks':{'type':'array','items':command,'minItems':1,'maxItems':16}}
    elif phase.startswith('recall_knowledge_'):
        fact={'type':'object','properties':{'name':{'type':'string','maxLength':60},'fact':text,'confidence':{'type':'string','enum':['high','medium','low']}},
              'required':['name','fact','confidence'],'additionalProperties':False}
        properties={'facts':{'type':'array','items':fact,'minItems':0,'maxItems':8},'uncertainties':{'type':'array','items':text,'maxItems':3}}
        if phase=='recall_knowledge_ordering':
            numeric={'anyOf':[{'type':'number','minimum':0,'maximum':1000},{'type':'null'}]}
            population={'type':'object','properties':{k:numeric for k in ['consume_per_command','capacity_gain_on_completion','release_on_issue']},
                        'required':['consume_per_command','capacity_gain_on_completion','release_on_issue'],'additionalProperties':False}
            fact['properties'].update(population=population,minerals=numeric,gas=numeric,
                requires={'type':'array','items':{'type':'string','maxLength':60},'maxItems':4})
            fact['properties']['fact']={'type':'string','maxLength':120}
            fact['required']=list(fact['properties'])
            properties['facts']['maxItems']=18
    else:
        task={'type':'object','properties':{'name':entity_name,'count':{'type':'integer','minimum':1,'maximum':12},
                'priority':{'type':'integer','minimum':1,'maximum':5},'purpose':{'type':'string','maxLength':100},
                'evidence_refs':{'type':'array','items':{'type':'string','maxLength':80},'maxItems':3}},
              'required':['name','count','priority','purpose','evidence_refs'],'additionalProperties':False}
        properties={'summary':text,'tasks':{'type':'array','items':task,'maxItems':8}}
    return {'type':'json_schema','json_schema':{'name':phase,'strict':True,'schema':{'type':'object','properties':properties,'required':list(properties),'additionalProperties':False}}}

def parse_json(text):
    s=str(text or '').strip()
    if s.startswith('```'):s=re.sub(r'^```(?:json)?\s*','',s,flags=re.I);s=re.sub(r'\s*```$','',s)
    try:data=json.loads(s)
    except json.JSONDecodeError:
        start=s.find('{')
        if start<0:raise ValueError('missing_json_object')
        data,end=json.JSONDecoder().raw_decode(s[start:])
        if s[start+end:].strip():raise ValueError('trailing_non_json_content')
    if not isinstance(data,dict):raise ValueError('expected_json_object')
    for key in ['tasks','ordered_names','facts']:
        if isinstance(data.get(key),str) and data[key].lstrip().startswith('['):data[key]=json.loads(data[key])
    return data

@dataclass
class Outcome:
    status:str='failed'
    reason:str=''
    ordered_names:list=field(default_factory=list)
    rounds:int=0
    working_plan:dict=field(default_factory=dict)
    validation:dict=field(default_factory=dict)
    tool_results:list=field(default_factory=list)  # historical record field, internal preparation only
    api_calls:list=field(default_factory=list)
    errors:list=field(default_factory=list)
    pipeline_attempts:list=field(default_factory=list)

class PassiveRunner:
    def __init__(self,*,backend,model_key,variant,model_caller=call_openai_detailed):
        self.backend=backend;self.model_key=model_key;self.variant=variant;self.caller=model_caller;self.calls=[];self.errors=[]
    def invoke(self,phase,system,payload,instruction,max_tokens=3072):
        # New independent messages each phase. The payload never contains old assistant turns.
        payload=limited(payload,24000)
        last=None
        for attempt in range(2):
            messages=[{'role':'system','content':system},{'role':'user','content':'INPUT DATA:\n'+json.dumps(payload,ensure_ascii=False,separators=(',',':'))+'\nYOUR TASK:\n'+instruction}]
            if attempt and last:
                messages[-1]['content']+='\nThe previous response was invalid: '+last[:160]+'. Return the required complete JSON object.'
            start=time.monotonic()
            response=self.caller(messages=messages,model_key=self.model_key,max_tokens=max_tokens,
                                 **compact_json_options(phase,self.allowed))
            row={'phase':phase,'attempt':attempt+1,'messages':messages,'output':response.get('content',''),
                 'model_key':self.model_key,'model':response.get('model',''),'finish_reason':response.get('finish_reason',''),
                 'error':response.get('error',''),'usage':response.get('usage',{}),'token_budget':response.get('token_budget',{}),
                 'wall_elapsed_seconds':round(time.monotonic()-start,3),'max_tokens':max_tokens,'native_tool_call_count':0,'native_tools_used':False}
            self.calls.append(row)
            try:
                if row['error']:raise ValueError(row['error'])
                if response.get('tool_calls'):raise ValueError('unexpected_tool_response')
                data=parse_json(row['output'])
                if phase.startswith('plan_') and not isinstance(data.get('tasks'),list):raise ValueError('tasks_must_be_array')
                if phase=='final_order' and isinstance(data.get('ordered_tasks'),list):
                    expanded=[]
                    for task in data['ordered_tasks']:
                        if not isinstance(task,dict) or not isinstance(task.get('count'),int) or isinstance(task.get('count'),bool) or not 1<=task['count']<=12:
                            raise ValueError('ordered_tasks_count_must_be_integer_1_to_12')
                        expanded.extend([task.get('name')]*task['count'])
                    data['ordered_names']=expanded[:32]
                    row['quantity_expansion']={'requested_commands':len(expanded),'accepted_prefix_limit':32,'truncated':len(expanded)>32}
                if phase=='final_order' and not isinstance(data.get('ordered_names'),list):raise ValueError('ordered_tasks_must_be_array')
                if phase.startswith('recall_knowledge_') and not isinstance(data.get('facts'),list):raise ValueError('facts_must_be_array')
                emitted=data.get('ordered_names',[]) if phase=='final_order' else [t.get('name') for t in data.get('tasks',[]) if isinstance(t,dict)] if phase.startswith('plan_') else []
                invalid=[str(n) for n in emitted if canonical(self.race,n) not in self.allowed]
                if invalid:
                    detail='invalid_production_names:'+','.join(dict.fromkeys(invalid))[:100]+'; these are not legal production commands; do not replace them with similar-looking names'
                    row['name_validation']={'unsupported_names':invalid,'replacement_names_invented':False}
                    if len(invalid)==len(emitted):raise ValueError(detail)
                    # Match the naive front end: retain valid commands in their original
                    # order and log unsupported labels, never substitute another action.
                    if phase=='final_order':data['ordered_names']=[n for n in emitted if canonical(self.race,n) in self.allowed]
                    else:data['tasks']=[t for t in data['tasks'] if isinstance(t,dict) and canonical(self.race,t.get('name')) in self.allowed]
                    self.errors.append(phase+':'+detail)
                row['json_valid']=True
                return data
            except (ValueError,TypeError) as exc:
                last=str(exc);row['validation_error']=last;row['json_valid']=False
                self.errors.append(phase+':'+last)
                if 'input_budget_exceeded' in last:
                    # Shrink complete evidence lists rather than resend an unchanged oversized request.
                    payload=self.shrink(payload)
                elif row['error'] and not any(x in row['error'].lower() for x in ['timeout','connection','503','502','429']):break
        raise ValueError(f'{phase}_failed:{last}')
    @staticmethod
    def shrink(payload):
        value=json.loads(json.dumps(payload))
        def visit(x):
            if isinstance(x,dict):
                for k,v in x.items():
                    if k in {'documents','frontier','nodes','enemy_evidence','facts','relations'} and isinstance(v,list):x[k]=v[:max(1,len(v)//2)]
                    else:visit(v)
            elif isinstance(x,list):
                for y in x:visit(y)
        visit(value);return value
    def task_list(self,data,race,branch,valid_refs):
        result=[]
        for row in data.get('tasks',[])[:8]:
            if not isinstance(row,dict):continue
            name=canonical(race,row.get('name'))
            try:n=int(row.get('count',1));priority=int(row.get('priority',3))
            except (ValueError,TypeError):continue
            if not name or not 1<=n<=12:continue
            refs=row.get('evidence_refs') if isinstance(row.get('evidence_refs'),list) else []
            verified=[str(x) for x in refs if str(x) in valid_refs or str(x).startswith('obs:')]
            item={'task_id':branch+str(len(result)+1),'name':name,'count':n,'priority':max(1,min(priority,5)),
                  'purpose':str(row.get('purpose',''))[:160],'evidence_refs':verified,'branch':branch}
            if refs and not verified:item['evidence_status']='unverified_model_citation'
            if row.get('quantity_mode')=='target_total':
                try:item.update(quantity_mode='target_total',target_total=max(0,int(row['target_total'])))
                except (TypeError,ValueError,KeyError):pass
            result.append(item)
        return result
    def run(self,observation,**kwargs):
        self.calls=[];self.errors=[];out=Outcome();race=kwargs['race'];self.race=race;allowed=kwargs['canonical_unit_names']+kwargs['canonical_upgrade_names'];self.allowed=allowed
        system=system_prompt(race,allowed,kwargs.get('race_automation_context',''),kwargs.get('decision_interval_seconds',60))
        state=compact_observation(observation,kwargs.get('old_uncommitted_names',[]));all_tasks=[];branches={};preparations=[];degraded=[]
        try:
            for topic,method in [('development','query_development_frontier'),('enemy','analyze_enemy_and_counters')]:
                no_enemy=topic=='enemy' and not (observation.get('enemy_current_visible') or observation.get('enemy_observed'))
                phase_system='You report tasks responding to observed StarCraft II enemies. Output only the requested JSON.' if no_enemy else system
                phase_state={k:state.get(k) for k in ['own_race','time_seconds','enemy_current_visible','enemy_observed']} if no_enemy else state
                if self.variant=='recall':
                    recall_instruction=RECALL_CONTRACT
                    if no_enemy:recall_instruction='Act as a source of remembered enemy knowledge. No enemies have been observed. Return {"facts":[],"uncertainties":["Enemy army unknown"]}. Do not infer an enemy composition.'
                    knowledge=self.invoke('recall_knowledge_'+topic,phase_system,{'observation':phase_state,'topic':topic},recall_instruction,2048)
                    knowledge['source']='llm_recall';knowledge['ref']='recall:'+topic
                else:knowledge=getattr(self.backend,method)(observation,allowed)
                preparations.append({'phase':topic,'source':self.backend.source_name,'knowledge':knowledge,'passive':True})
                refs=set()
                def collect(x):
                    if isinstance(x,dict):
                        if x.get('ref'):refs.add(str(x['ref']))
                        for y in x.values():collect(y)
                    elif isinstance(x,list):
                        for y in x:collect(y)
                collect(knowledge)
                instruction=f'Generate {topic} macro tasks.\n'+TASK_CONTRACT
                if topic=='development':
                    instruction+='\nChoose additional production for the next interval: useful workers, enough supply, affordable production and an army. Compare worker count with ideal_worker_count. Avoid gas spending with no gas income, distant upgrades and redundant buildings. Do not merely summarize the knowledge cards.'
                if no_enemy:
                    instruction='No enemies have been observed. This branch only responds to observed enemies; development and general army production are handled separately. Return {"tasks":[],"summary":"No observed enemy threat"}.'
                try:
                    data=self.invoke('plan_'+topic,phase_system,{'observation':phase_state,'knowledge':knowledge},instruction)
                except ValueError:
                    # An invalid name-only branch must not discard a usable
                    # independent branch. Keep the failure visible; invent no tasks.
                    last=self.calls[-1] if self.calls else {}
                    if last.get('error') or not str(last.get('validation_error','')).startswith('invalid_production_names:'):raise
                    data={'tasks':[],'summary':'This branch produced no valid own-race production commands; its tasks were discarded.'}
                    degraded.append({'branch':topic,'reason':last['validation_error']})
                tasks=self.task_list(data,race,topic,refs);branches[topic]={'tasks':tasks,'summary':str(data.get('summary',''))[:300]};all_tasks.extend(tasks)
            if self.variant=='recall':
                recalled=self.invoke('recall_knowledge_ordering',system,{'observation':state,'tasks':all_tasks,'topic':'ordering'},RECALL_ORDERING_CONTRACT,4096)
                facts=[]
                for i,fact in enumerate(recalled['facts']):
                    if not isinstance(fact,dict):continue
                    name=canonical(race,fact.get('name'))
                    if not name:continue
                    population=fact.get('population') or {}
                    facts.append({'name':name,'ref':f'recall:ordering:{i+1}','fact':fact.get('fact',''),
                        'confidence':fact.get('confidence','low'),'population':{**population,'provenance':'unverified_llm_recall'},
                        'cost':{'minerals':fact.get('minerals'),'gas':fact.get('gas'),'supply':population.get('consume_per_command')},
                        'requirements':[{'entity':n} for n in fact.get('requires',[])], 'requirements_known':bool(fact.get('requires'))})
                advice=ordering_packet('llm_recall',all_tasks,facts,observation,uncertainties=recalled.get('uncertainties',[]),
                    evidence_status='All numerical effects and relations are unverified LLM memories. Arithmetic does not verify them.')
            else:advice=self.backend.advise(all_tasks,observation)
            out.working_plan={'tasks':all_tasks,'branches':branches}
            out.validation={'advice':advice,'strategy_owner':'llm','automatic_order_repair':False,'degraded_branches':degraded}
            preparations.append({'phase':'ordering','source':self.backend.source_name,'knowledge':advice,'passive':True})
            final_tasks=[{k:t[k] for k in ['name','count','priority','branch']} for t in all_tasks]
            final=self.invoke('final_order',system,{'observation':state,'candidate_additional_tasks':final_tasks,
                'ordering_and_supply_advice':concise_ordering_advice(advice,all_tasks),
                'discarded_invalid_branches':degraded},FINAL_CONTRACT)
            names=[canonical(race,n) for n in final.get('ordered_names',[])[:32] if isinstance(n,str)]
            out.ordered_names=[n for n in names if n]
            if not out.ordered_names:raise ValueError('empty_canonical_final_order')
            if None in names:self.errors.append('unrecognized_names_dropped')
            out.reason=str(final.get('reason') or 'Plain JSON macro order accepted; explanation omitted.')[:700]
            out.validation['final_supply_audit']=final_supply_audit(out.ordered_names,advice.get('facts',[]),observation)
            out.status='recovered' if self.errors else 'ok'
        except Exception as exc:self.errors.append(str(exc))
        out.api_calls=self.calls;out.rounds=len(self.calls);out.errors=self.errors
        out.validation['name_validation']=[{'phase':c['phase'],**c['name_validation']} for c in self.calls if c.get('name_validation')]
        out.validation['quantity_expansion']=[c['quantity_expansion'] for c in self.calls if c.get('quantity_expansion')]
        out.tool_results=preparations
        out.pipeline_attempts=[{'status':out.status,'normal_llm_calls':6 if self.variant=='recall' else 3,'actual_llm_calls':out.rounds}]
        return out
