import copy
from SC2_Agent.passive.knowledge import KBProvider


def observation(race,own,**eco):
    return {'own_race':race,'own_completed':own,'economy':{'minerals':3000,'vespene':1500,
        'supply_used':20,'supply_cap':100,'supply_left':80,'minerals_per_min':600,'vespene_per_min':200,**eco}}


def test_existing_drone_can_build_without_larva_or_original_ancestry():
    obs=observation('zerg',{'Drone':8,'Hatchery':1,'SpawningPool':1})
    kb=KBProvider();kb.bind(obs)
    for name in ['Hatchery','SpawningPool','Queen']:
        fact=kb.card(name)
        assert all(r['status']=='satisfied' for r in fact['requirements'])
        assert not any('Larva' in r['any_of'] for r in fact['requirements'])
    assert kb.advise([{'name':'Hatchery','count':1}],obs)['ordering_suggestion']['suggested_order']==['Hatchery']


def test_larva_is_a_live_producer_for_zergling_and_never_a_macro_task():
    obs=observation('zerg',{'Drone':8,'Hatchery':1,'SpawningPool':1})
    kb=KBProvider();kb.bind(obs);fact=kb.card('Zergling')
    conditions=[r for r in fact['requirements'] if r['condition_kind']=='producer']
    assert conditions[0]['any_of']==['Larva'] and conditions[0]['status']=='missing'
    advice=kb.advise([{'name':'Zergling','count':4}],obs)
    assert advice['ordering_suggestion']['suggested_order']==[]
    assert 'not a direct production command' in advice['ordering_suggestion']['deferred_or_unverified'][0]['reason']


def test_creation_orbital_never_uses_landing_path():
    obs=observation('terran',{'SCV':12,'CommandCenter':1})
    kb=KBProvider();kb.bind(obs);fact=kb.card('OrbitalCommand')
    assert fact['command']=='UPGRADETOORBITAL_ORBITALCOMMAND'
    assert not any('OrbitalCommandFlying' in r['any_of'] for r in fact['requirements'])
    assert any(r['entity']=='Barracks' and r['status']=='missing' for r in fact['requirements'])
    order=kb.advise([{'name':'OrbitalCommand','count':1}],obs)['ordering_suggestion']['suggested_order']
    assert order.index('SupplyDepot')<order.index('Barracks')<order.index('OrbitalCommand')
    assert 'OrbitalCommandFlying' not in order


def test_ready_producer_does_not_require_rebuilding_destroyed_ancestor():
    obs=observation('terran',{'SCV':12,'Barracks':1})
    kb=KBProvider();kb.bind(obs);f=kb.card('Marine')
    assert all(r['status']=='satisfied' for r in f['requirements'])
    assert not any('SupplyDepot' in r['any_of'] for r in f['requirements'])
    assert kb.advise([{'name':'Marine','count':2}],obs)['ordering_suggestion']['suggested_order']==['Marine','Marine']


def test_technology_equivalence_does_not_turn_into_exact_morph_producer():
    obs=observation('zerg',{'Drone':12,'Lair':1,'SpawningPool':1,'Larva':3})
    kb=KBProvider();kb.bind(obs)
    assert all(r['status']=='satisfied' for r in kb.card('Queen')['requirements'])
    # A completed Lair is not an unmorphed Hatchery that can be upgraded again.
    producer=next(r for r in kb.card('Lair')['requirements'] if r['condition_kind']=='producer')
    assert producer['status']=='missing'


def test_missing_specific_addon_expands_to_its_producible_name():
    obs=observation('terran',{'SCV':12,'CommandCenter':1,'SupplyDepot':1,'Barracks':1})
    advice=KBProvider().advise([{'name':'Marauder','count':2}],obs)
    order=advice['ordering_suggestion']['suggested_order']
    assert order==['BarracksTechLab','Marauder','Marauder']
    assert 'TechLab' not in order


def test_research_counts_are_not_repeated_units_in_suggestion():
    obs=observation('protoss',{'Nexus':1,'Probe':12,'Pylon':1,'Forge':1})
    tasks=[{'name':'ProtossGroundWeaponsLevel1','count':12}];original=copy.deepcopy(tasks)
    advice=KBProvider().advise(tasks,obs)
    assert advice['ordering_suggestion']['suggested_order']==['ProtossGroundWeaponsLevel1']
    assert tasks==original
    obs['upgrades']=['ProtossGroundWeaponsLevel1']
    assert KBProvider().advise(tasks,obs)['ordering_suggestion']['suggested_order']==[]


def test_frontier_budget_retains_workers_supply_and_mobile_army_evidence():
    import json
    from SC2_Agent.naive.data_tools import race_unit_names,race_upgrade_names
    obs=observation('zerg',{'Drone':12,'Hatchery':1,'Overlord':1,'Larva':3},minerals=50,vespene=0,
        supply_workers=12,ideal_worker_count=16,supply_left=2,supply_cap=14,supply_used=12,vespene_per_min=0)
    packet=KBProvider().query_development_frontier(obs,race_unit_names('zerg')+race_upgrade_names('zerg'))
    assert {'Drone','Overlord','Zergling'} <= {r['name'] for r in packet['frontier']}
    assert len(json.dumps(packet,ensure_ascii=False))<=9500
    assert 'LARVATRAIN_' not in json.dumps(packet)


def test_enemy_counter_evidence_uses_entity_names_without_ability_catalog():
    import json
    from SC2_Agent.naive.data_tools import race_unit_names,race_upgrade_names
    obs=observation('terran',{'SCV':12,'CommandCenter':1,'Barracks':1,'SupplyDepot':1})
    obs['enemy_observed']={'Zealot':1}
    packet=KBProvider().analyze_enemy_and_counters(obs,race_unit_names('terran')+race_upgrade_names('terran'))
    assert packet['enemy_evidence'][0]['counter_options']
    assert 'BARRACKSTRAIN_' not in json.dumps(packet) and 'source_command' not in json.dumps(packet)
