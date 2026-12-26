import copy,json
from unittest.mock import patch
from SC2_Agent.passive.knowledge import KBProvider,ordering_packet
from SC2_Agent.passive.ordering import suggest_order
from SC2_Agent.passive.supply import candidate_quantities,final_supply_audit
from SC2_Agent.passive.state import compact_observation
from SC2_Agent.passive.runner import PassiveRunner,response_schema
from SC2_Agent.naive.data_tools import race_unit_names,race_upgrade_names

OBS={'own_race':'zerg','own_completed':{'Drone':12,'Hatchery':1,'Overlord':1,'Larva':3},
 'economy':{'minerals':50,'vespene':0,'minerals_per_min':720,'vespene_per_min':0,
 'supply_used':12,'supply_cap':14,'supply_left':2,'supply_workers':12,'ideal_worker_count':16}}

def test_kb_suggestion_caps_observed_worker_gap_and_places_supply():
    tasks=[{'name':'Drone','count':12,'priority':5}];original=copy.deepcopy(tasks)
    a=KBProvider().advise(tasks,OBS)
    assert a['ordering_suggestion']['suggested_order']==['Drone','Drone','Overlord','Drone','Drone']
    assert tasks==original and a['ordering_suggestion']['automatic_queue_repair'] is False

def test_missing_prerequisite_before_combat_and_satisfied_not_duplicated():
    a=KBProvider().advise([{'name':'Zergling','count':4}],OBS)
    order=a['ordering_suggestion']['suggested_order']
    assert order.index('SpawningPool')<order.index('Zergling')
    assert 'Larva' not in order and 'Drone' not in order and 'Hatchery' not in order
    assert order.count('Overlord')==1

def test_pending_provider_avoids_extra_proposal_and_false_audit_warning():
    obs=dict(OBS,own_under_construction={'Overlord':1},own_active_queues={'Overlord':1})
    a=KBProvider().advise([{'name':'Drone','count':4}],obs)
    assert a['ordering_suggestion']['suggested_order']==['Drone']*4
    assert final_supply_audit(['Drone']*4,a['facts'],obs)['blocked_prefixes']==[]

def test_cap200_defers_population_excess_and_supply_only_provider():
    obs=copy.deepcopy(OBS);obs['economy'].update(supply_used=199,supply_cap=200,supply_left=1,supply_workers=12,ideal_worker_count=16)
    a=KBProvider().advise([{'name':'Drone','count':4},{'name':'Overlord','count':12}],obs)
    assert a['ordering_suggestion']['suggested_order']==['Drone']
    assert a['ordering_suggestion']['deferred_or_unverified']

def test_no_knowledge_leak_for_empty_or_recalled_fact_sources():
    with patch('SC2_Agent.passive.knowledge.KBProvider',side_effect=AssertionError('graph leak')):
        a=ordering_packet('llm_recall',[{'name':'Drone','count':4}],[],OBS)
    assert a['ordering_suggestion']['suggested_order']==[]
    assert a['ordering_suggestion']['deferred_or_unverified'][0]['name']=='Drone'

def test_duplicates_add_within_branch_and_overlap_only_between_branches():
    rows=candidate_quantities([{'name':'Drone','count':4,'branch':'development'},
      {'name':'Drone','count':3,'branch':'development'},{'name':'Drone','count':2,'branch':'enemy'}])
    assert rows==[{'name':'Drone','count_if_merged':7,'count_if_all_added':9}]

def test_feedback_waiting_does_not_become_committed_pending():
    obs=dict(OBS,execution_feedback=[{'name':'Drone','state':'PENDING'},{'name':'Zergling','state':'WAITING'}])
    p=compact_observation(obs,['Drone','Zergling'])
    assert p['own_committed_pending']=={}
    assert [x['state'] for x in p['unstarted_queue_feedback']]==['unstarted_queued','unstarted_blocked']
    assert obs['execution_feedback'][0]['state']=='PENDING'

def test_json_grammar_does_not_choose_an_alternative_production_name():
    from API_Tools.json_protocol import plain_macro_schema
    names=race_unit_names('zerg')+race_upgrade_names('zerg')
    items=[plain_macro_schema(names)['properties']['ordered_names']['items'],
        response_schema('final_order',names)['json_schema']['schema']['properties']['ordered_tasks']['items']['properties']['name']]
    for item in items:
        assert 'enum' not in item and item['pattern'].startswith('^')
    assert 'enum' not in response_schema('plan_development',names)['json_schema']['schema']['properties']['tasks']['items']['properties']['name']

def test_invalid_name_retries_only_phase_and_never_changes_larva_to_lurker():
    calls=[]
    def caller(**kw):
        phase=kw['response_format']['json_schema']['name'];calls.append(phase)
        if phase=='final_order':
            data={'ordered_names':['Larva'] if calls.count(phase)==1 else ['Drone'],'reason':'test'}
        else:data={'tasks':[{'name':'Drone','count':1,'priority':5,'purpose':'worker','evidence_refs':[]}]}
        return {'content':json.dumps(data)}
    out=PassiveRunner(backend=KBProvider(),variant='kb',model_key='test',model_caller=caller).run(OBS,race='zerg',
        canonical_unit_names=race_unit_names('zerg'),canonical_upgrade_names=race_upgrade_names('zerg'))
    assert out.status=='recovered' and out.ordered_names==['Drone'] and out.rounds==4
    assert calls==['plan_development','plan_enemy','final_order','final_order']
    assert 'invalid_production_names:Larva' in out.errors[0]

def test_partial_name_validation_preserves_valid_order_without_extra_call():
    def caller(**kw):
        phase=kw['response_format']['json_schema']['name']
        data={'ordered_names':['Larva','Overlord','Drone'],'reason':'test'} if phase=='final_order' else {'tasks':[{'name':'Drone','count':1}]}
        return {'content':json.dumps(data)}
    out=PassiveRunner(backend=KBProvider(),variant='kb',model_key='test',model_caller=caller).run(OBS,race='zerg',
        canonical_unit_names=race_unit_names('zerg'),canonical_upgrade_names=race_upgrade_names('zerg'))
    assert out.status=='recovered' and out.rounds==3
    assert out.ordered_names==['Overlord','Drone']
    assert out.validation['name_validation'][0]['unsupported_names']==['Larva']

def test_final_quantity_groups_expand_without_reordering_or_inventing_counts():
    def caller(**kw):
        phase=kw['response_format']['json_schema']['name']
        data={'ordered_tasks':[{'name':'Drone','count':2},{'name':'Overlord','count':1},{'name':'Drone','count':2}],'reason':'test'} if phase=='final_order' else {'tasks':[]}
        return {'content':json.dumps(data)}
    out=PassiveRunner(backend=KBProvider(),variant='kb',model_key='test',model_caller=caller).run(OBS,race='zerg',
        canonical_unit_names=race_unit_names('zerg'),canonical_upgrade_names=race_upgrade_names('zerg'))
    assert out.status=='ok' and out.rounds==3
    assert out.ordered_names==['Drone','Drone','Overlord','Drone','Drone']
    assert out.validation['quantity_expansion'][0]['requested_commands']==5


def test_invalid_enemy_names_do_not_discard_valid_development_branch():
    calls=[]
    def caller(**kw):
        phase=kw['response_format']['json_schema']['name'];calls.append(phase)
        if phase=='plan_enemy':data={'tasks':[{'name':'Pylon','count':1}]}
        elif phase=='final_order':data={'ordered_tasks':[{'name':'Drone','count':1}],'reason':'retain useful valid branch'}
        else:data={'tasks':[{'name':'Drone','count':1}]}
        return {'content':json.dumps(data)}
    obs=dict(OBS,enemy_observed={'Zealot':1})
    out=PassiveRunner(backend=KBProvider(),variant='kb',model_key='test',model_caller=caller).run(obs,race='zerg',
        canonical_unit_names=race_unit_names('zerg'),canonical_upgrade_names=race_upgrade_names('zerg'))
    assert out.status=='recovered' and out.ordered_names==['Drone'] and out.rounds==4
    assert out.working_plan['branches']['enemy']['tasks']==[]
    assert out.validation['degraded_branches'][0]['branch']=='enemy'
    assert 'Pylon' not in out.ordered_names and calls[-1]=='final_order'


def test_api_failure_is_not_hidden_as_an_empty_task_branch():
    def caller(**kw):return {'content':'','error':'HTTP 400 invalid request'}
    out=PassiveRunner(backend=KBProvider(),variant='kb',model_key='test',model_caller=caller).run(OBS,race='zerg',
        canonical_unit_names=race_unit_names('zerg'),canonical_upgrade_names=race_upgrade_names('zerg'))
    assert out.status=='failed' and not out.ordered_names and out.rounds==1
