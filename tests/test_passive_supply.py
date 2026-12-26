"""Regression cases from population-blocked games and knowledge-source boundaries."""
import copy
from unittest.mock import patch
import pytest
from SC2_Agent.passive.supply import supply_budget,final_supply_audit,kb_population,static_population
from SC2_Agent.passive.knowledge import KBProvider,text_table_facts

OBS={'own_race':'zerg','own_completed':{'Drone':12,'Hatchery':1,'Larva':3,'Overlord':1},
     'economy':{'supply_used':12,'supply_cap':14,'supply_left':2,'minerals':50,'vespene':0}}

def fact(name,consume,gain,**extra):
    return {'name':name,'ref':'test:'+name,'cost':{'minerals':100,'gas':0},
            'population':{'consume_per_command':consume,'capacity_gain_on_completion':gain,'release_on_issue':0},**extra}

FACTS=[fact('Drone',1,0),fact('Overlord',0,8)]

def test_repeated_workers_need_provider_before_third_copy():
    b=supply_budget([{'name':'Drone','count':4}],FACTS,OBS)
    assert b['known_demand']['capacity_gap_before_any_new_completion']==2
    assert b['first_consumer_needing_new_capacity']=={'name':'Drone','copy':3}
    assert b['provider_options'][0]['extra_copies_beyond_proposed_plan']==1
    assert b['consumers'][0]['adds_capacity']==0

def test_committed_provider_is_not_ready_and_does_not_need_duplication():
    obs=dict(OBS,own_under_construction={'Overlord':1},own_active_queues={'Overlord':1})
    b=supply_budget([{'name':'Drone','count':4}],FACTS,obs)
    assert b['known_demand']['gap_after_committed_supply_completes']==0
    assert b['committed_future_supply'][0]['future_capacity']==8
    assert b['committed_future_supply'][0]['usable_now'] is False
    assert b['first_consumer_needing_new_capacity']['copy']==3
    assert b['provider_options'][0]['extra_copies_beyond_proposed_plan']==0

def test_branch_overlap_stays_range_until_llm_chooses():
    b=supply_budget([{'name':'Drone','count':4},{'name':'Drone','count':2}],FACTS,OBS)
    assert b['known_demand']['additional_consumption_if_overlaps_merged']==4
    assert b['known_demand']['if_all_branch_counts_added']==6

def test_negative_free_supply_requires_full_deficit_recovery():
    obs=dict(OBS,economy={'supply_used':14,'supply_cap':6,'supply_left':-8})
    b=supply_budget([{'name':'Drone','count':4}],FACTS,obs)
    assert b['known_demand']['capacity_gap_before_any_new_completion']==12
    assert b['provider_options'][0]['extra_copies_beyond_proposed_plan']==2

def test_at_cap_providers_do_not_create_capacity():
    obs=dict(OBS,economy={'supply_used':199,'supply_cap':200,'supply_left':1})
    b=supply_budget([{'name':'Drone','count':4},{'name':'Overlord','count':12}],FACTS,obs)
    assert b['known_demand']['gap_after_committed_and_proposed_supply_complete']==3
    assert b['provider_options'][0]['extra_copies_beyond_proposed_plan'] is None
    assert '200 supply ceiling' in b['instruction']

def test_unknown_is_not_zero_or_a_proof_of_feasibility():
    b=supply_budget([{'name':'Ravager','count':4}],FACTS,OBS)
    assert b['known_demand']['complete_knowledge'] is False
    assert b['unknown_command_effects']==['Ravager']
    missing=supply_budget([{'name':'Drone','count':4}],FACTS,{'own_race':'zerg'})
    assert missing['known_demand']['complete_knowledge'] is False

@pytest.mark.parametrize('name,consume,gain,release',[
    ('Drone',1,0,0),('Overlord',0,8,0),('Hatchery',0,6,1),('SpawningPool',0,0,1),
    ('Lair',0,0,0),('Overseer',0,0,0),('OrbitalCommand',0,0,0),
    ('Ravager',1,0,0),('Archon',0,0,0),('Zergling',1,0,0),('Pylon',0,8,0),('SupplyDepot',0,8,0)])
def test_kb_real_command_deltas_distinguish_morphs_and_paired_output(name,consume,gain,release):
    p=KBProvider().card(name)['population']
    assert (p['consume_per_command'],p['capacity_gain_on_completion'],p['release_on_issue'])==(consume,gain,release)

def test_kb_advice_includes_supply_option_even_when_llm_omits_it():
    packet=KBProvider().advise([{'name':'Drone','count':4}],OBS)
    provider=packet['supply_budget']['provider_options'][0]
    assert provider['name']=='Overlord' and provider['extra_copies_beyond_proposed_plan']==1
    assert provider['requires'][0]['status']=='satisfied'

def test_text_only_population_uses_passages_not_kb():
    with patch('SC2_Agent.passive.knowledge.KBProvider',side_effect=AssertionError('graph leaked')):
        rows=text_table_facts([
            {'ref':'a','text':'# Overlord\n| Cost | Minerals 100 Gas 0 Supply 0 |\nThe Overlord provides the Zerg player with 8 supply.'},
            {'ref':'b','text':'# Zergling\n| Cost | Minerals 25 Gas 0 Supply 0.5 |\nTwo Zerglings hatch from a single Cocoon.'},
            {'ref':'c','text':'# Ravager\n| Cost | Minerals 100 Gas 100 Supply 3 |\nIt morphs from the Roach.'}], 'zerg')
    assert rows[0]['population']['capacity_gain_on_completion']==8
    assert rows[1]['population']['consume_per_command']==1
    assert rows[2]['population']['consume_per_command'] is None

def test_static_result_supply_does_not_invent_morph_delta():
    p=static_population(-8,'The Overseer is morphed from an Overlord.')
    assert p['consume_per_command'] is None and p['capacity_gain_on_completion'] is None

def test_final_audit_only_reports_and_never_repairs_queue():
    names=['Drone']*4+['Overlord'];original=copy.deepcopy(names)
    bad=final_supply_audit(names,FACTS,OBS)
    assert [r['position'] for r in bad['blocked_prefixes']]==[3,4]
    assert names==original and bad['automatic_repair'] is False
    good=final_supply_audit(['Overlord']+['Drone']*4,FACTS,OBS)
    assert good['blocked_prefixes']==[]

def test_recall_numeric_evidence_goes_to_final_without_external_knowledge():
    import json
    from SC2_Agent.passive.runner import PassiveRunner
    from SC2_Agent.passive.knowledge import RecallProvider
    from SC2_Agent.naive.data_tools import race_unit_names,race_upgrade_names
    calls=[]
    def call(**kw):
        phase=kw['response_format']['json_schema']['name'];calls.append(kw)
        if phase=='recall_knowledge_ordering':
            data={'facts':[{'name':'Drone','fact':'remembered worker','confidence':'high',
                 'population':{'consume_per_command':2,'capacity_gain_on_completion':0,'release_on_issue':0},
                 'minerals':50,'gas':0,'requires':['Larva']}], 'uncertainties':[]}
        elif phase.startswith('recall_knowledge_'):data={'facts':[]}
        elif phase=='final_order':data={'ordered_names':['Drone'],'reason':'test'}
        else:data={'tasks':[{'name':'Drone','count':4,'priority':5,'purpose':'test','evidence_refs':[]}] if phase=='plan_development' else []}
        return {'content':json.dumps(data)}
    with patch('SC2_Agent.passive.knowledge.KBProvider',side_effect=AssertionError('graph leaked')):
        out=PassiveRunner(backend=RecallProvider(),model_key='test',variant='recall',model_caller=call).run(OBS,
            race='zerg',canonical_unit_names=race_unit_names('zerg'),canonical_upgrade_names=race_upgrade_names('zerg'))
    assert out.status=='ok' and len(calls)==6
    # Deliberately false recalled number must remain recalled, never silently replaced by KB's 1.
    assert out.validation['advice']['supply_budget']['known_demand']['additional_consumption_if_overlaps_merged']==8
    assert 'ordering_and_supply_advice' in calls[-1]['messages'][-1]['content']
