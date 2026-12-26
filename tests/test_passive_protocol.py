import json
from unittest.mock import patch
import pytest
from SC2_Agent.passive.runner import PassiveRunner,parse_json
from SC2_Agent.passive.state import state_view,annotate_relations
from SC2_Agent.passive.knowledge import RecallProvider

OBS={'own_race':'zerg','enemy_race':'terran','time_seconds':0,'own_completed':{'DRONE':12,'HATCHERY':1,'LARVA':3,'OVERLORD':1},'own_under_construction':{},'economy':{'minerals':50,'vespene':0,'supply_left':2,'vespene_per_min':0}}

class Provider:
    source_name='test_evidence'
    def query_development_frontier(self,*a):return {'facts':[{'name':'Drone','ref':'d1'}]}
    def analyze_enemy_and_counters(self,*a):return {'facts':[{'name':'Overlord','ref':'e1'}]}
    def advise(self,*a):return {'relations':[{'name':'Drone','status':'satisfied'}]}

def run(variant,caller,backend=None):
    from SC2_Agent.naive.data_tools import race_unit_names,race_upgrade_names
    return PassiveRunner(backend=backend or Provider(),model_key='test',variant=variant,model_caller=caller).run(OBS,race='zerg',
        canonical_unit_names=race_unit_names('zerg'),canonical_upgrade_names=race_upgrade_names('zerg'),old_uncommitted_names=[])

def good_caller(calls):
    def invoke(**kw):
        assert not {'tools','tool_choice','parallel_tool_calls'}&set(kw)
        assert [x['role'] for x in kw['messages']]==['system','user']
        calls.append(kw)
        content=kw['messages'][-1]['content']
        if 'Act as a source' in content:d={'facts':[{'name':'Drone','fact':'worker','confidence':'high'}]}
        elif 'Merge both task' in content:d={'ordered_names':['Overlord','Drone']}
        else:d={'tasks':[{'name':'Drone','count':2,'purpose':'economy','priority':5,'evidence_refs':['d1']}]}
        return {'content':json.dumps(d),'finish_reason':'stop'}
    return invoke

@pytest.mark.parametrize('variant',['kb','bm25','dense','hybrid','node_only'])
def test_three_plain_json_calls_and_final_without_reason(variant):
    calls=[];out=run(variant,good_caller(calls))
    assert out.status=='ok' and out.ordered_names==['Overlord','Drone']
    assert len(calls)==3 and out.rounds==3
    assert 'query_development_frontier' not in calls[-1]['messages'][-1]['content']

def test_recall_six_calls_without_external_provider():
    calls=[]
    with patch('SC2_Agent.passive.knowledge.KBProvider',side_effect=AssertionError('knowledge leak')):
        out=run('recall',good_caller(calls),RecallProvider())
    assert out.status=='ok' and len(calls)==6
    assert [c['phase'] for c in out.api_calls]==['recall_knowledge_development','plan_development','recall_knowledge_enemy','plan_enemy','recall_knowledge_ordering','final_order']

def test_satisfied_pending_missing_relations_remain_distinct():
    obs=dict(OBS,own_completed={'HATCHERY':1,'SPAWNINGPOOL':1},own_under_construction={'HYDRALISKDEN':1},own_active_queues={'HYDRALISKDEN':1})
    view=state_view(obs)
    assert view['pending']['HydraliskDen']==1
    facts=[{'name':'Hydralisk','ref':'h','requirements':[{'entity':'SpawningPool'},{'entity':'HydraliskDen'},{'entity':'Lair'}]}]
    rows=annotate_relations([{'name':'Hydralisk'},{'name':'Lair'}],facts,obs)
    requirements=[r for r in rows if r['relation']=='requires']
    assert [r['status'] for r in requirements]==['satisfied','in_progress','missing']
    assert requirements[-1]['planned_predecessor']==['Lair']

def test_no_fabricated_json_completion():
    with pytest.raises((ValueError,json.JSONDecodeError)):parse_json('{"ordered_names":["Drone"')

def test_explicit_stringified_array_normalizes_without_inventing_data():
    assert parse_json('{"tasks":"[{\\"name\\":\\"Drone\\",\\"count\\":2}]"}')['tasks'][0]['count']==2

def test_retry_is_bounded_to_failed_phase():
    calls=[];normal=good_caller(calls);first=True
    def invoke(**kw):
        nonlocal first
        if first:first=False;calls.append(kw);return {'content':'{"tasks":','finish_reason':'length'}
        return normal(**kw)
    out=run('kb',invoke)
    assert out.status=='recovered' and out.rounds==4
    assert [x['phase'] for x in out.api_calls].count('plan_development')==2

def test_budget_guard_rejects_before_completion():
    from API_Tools.token_budget import guard_request
    with patch('API_Tools.token_budget.count_request',return_value=(25000,32768,'test')):
        with pytest.raises(ValueError,match='input_budget_exceeded'):
            guard_request({'max_tokens':8192},base_url='unused',api_key='unused')

def test_no_automatic_kb_queue_repair():
    calls=[];out=run('kb',good_caller(calls))
    assert out.validation['automatic_order_repair'] is False
    assert out.ordered_names==['Overlord','Drone']

def test_retrieved_text_facts_do_not_read_graph():
    from SC2_Agent.passive.knowledge import text_table_facts
    with patch('SC2_Agent.passive.knowledge.KBProvider',side_effect=AssertionError('graph leak')):
        rows=text_table_facts([{'ref':'doc1','text':'# Marine\n\n| Cost | Minerals 50 Gas 0 Supply 1 |\n| Built From | Barracks |'}],'terran')
    assert rows[0]['cost']['minerals']==50
    assert rows[0]['requirements'][0]['entity']=='Barracks'

def test_quantity_supply_warning_accounts_for_repeated_commands():
    rows=annotate_relations([{'name':'Drone','count':4}],[{'name':'Drone','ref':'d','cost':{'supply':1}}],OBS)
    row=next(x for x in rows if x['relation']=='quantity_supply_constraint')
    assert row['max_before_additional_supply']==2


def test_shared_transport_bounds_naive_json_without_changing_messages():
    from API_Tools.json_protocol import ensure_plain_json
    messages=[{'role':'user','content':'unchanged naive prompt'}]
    request={'model':'test','messages':messages,'extra_body':{'chat_template_kwargs':{'enable_thinking':False}}}
    ensure_plain_json(request)
    assert request['messages'] is messages
    assert request['extra_body']['chat_template_kwargs']['enable_thinking'] is False
    assert 'grammar' in request['extra_body']['structured_outputs']
    assert not {'tools','tool_choice'}&set(request)


def test_shared_transport_preserves_enhanced_stage_schema():
    from API_Tools.json_protocol import ensure_plain_json
    request={'extra_body':{'structured_outputs':{'grammar':'specific stage grammar'}}}
    ensure_plain_json(request)
    assert request['extra_body']['structured_outputs']['grammar']=='specific stage grammar'


def test_json_schema_endpoint_uses_its_supported_constraint_dialect():
    from API_Tools.json_protocol import ensure_plain_json
    request={'messages':[]}
    ensure_plain_json(request,{'structured_output_mode':'json_schema'})
    assert request['response_format']['json_schema']['schema']['properties']['ordered_names']['maxItems']==32
    assert 'structured_outputs' not in request.get('extra_body',{})
