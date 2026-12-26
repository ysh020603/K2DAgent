import copy,json
from pathlib import Path
import pytest
from SC2_Agent.passive.ordering import suggest_order
from SC2_Agent.passive.knowledge import ordering_packet

OBS={'own_race':'terran','own_completed':{},'economy':{'minerals':500,'vespene':0,'supply_used':14,'supply_cap':14,'supply_left':0}}

def fact(name,minerals,gas,consume,gain):
    return {'name':name,'ref':'test:'+name,'cost':{'minerals':minerals,'gas':gas},
            'population':{'consume_per_command':consume,'capacity_gain_on_completion':gain},
            'requirements_known':True,'requirements':[]}

@pytest.mark.parametrize('field,missing',[('minerals',False),('gas',False),('minerals',True),('gas',True)])
def test_unknown_provider_cost_is_not_affordable_or_zero(field,missing):
    provider=fact('SupplyDepot',100,0,0,8)
    if missing:provider['cost'].pop(field)
    else:provider['cost'][field]=None
    facts=[fact('Marine',50,0,1,0),provider];before=copy.deepcopy(facts)
    result=suggest_order([{'name':'Marine','count':1}],facts,OBS,['Marine','SupplyDepot'])
    assert result['suggested_order']==[]
    assert facts==before
    assert result['automatic_queue_repair'] is False
    assert any('provider' in row['reason'] or 'population' in row['reason'] for row in result['deferred_or_unverified'])

def test_unknown_provider_does_not_hide_known_affordable_alternative():
    facts=[fact('Marine',50,0,1,0),fact('SupplyDepot',None,0,0,8),fact('CommandCenter',400,0,0,15)]
    result=suggest_order([{'name':'Marine','count':1}],facts,OBS,['Marine','SupplyDepot','CommandCenter'])
    assert result['suggested_order']==['CommandCenter','Marine']

def test_known_zero_gas_cost_still_allows_provider():
    facts=[fact('Marine',50,0,1,0),fact('SupplyDepot',100,0,0,8)]
    result=suggest_order([{'name':'Marine','count':1}],facts,OBS,['Marine','SupplyDepot'])
    assert result['suggested_order']==['SupplyDepot','Marine']

def test_actual_recall_failure_keeps_original_unknown_facts():
    p=Path('tests/fixtures/recall_unknown_provider_cost.json')
    f=json.loads(p.read_text());before=copy.deepcopy(f['facts'])
    result=ordering_packet('llm_recall',f['tasks'],f['facts'],f['observation'])
    assert result['source']=='llm_recall'
    assert any(v is None for fact in before for v in fact['cost'].values())
    for original,returned in zip(before,result['facts']):
        assert original['cost']==returned['cost'] and original['population']==returned['population']
        assert returned['ref'].startswith('recall:')
