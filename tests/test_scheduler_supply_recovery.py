"""Regression of real waiter/queue gates that blocked supply recovery in recorded games."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from sc2_runtime import ensure_bundled_python_sc2
ensure_bundled_python_sc2()
from SC2_Agent.naive.execution import scheduler as module
from SC2_Agent.naive.execution.command import PlannedAction,DONE,WAITING

def harness(monkeypatch,free_supply,minerals=500):
    s=module.ExecutionScheduler();s.ai=SimpleNamespace(time=10,minerals=minerals,vespene=0,supply_left=free_supply)
    monkeypatch.setattr(module,'is_available_now',lambda *a:True)
    for name in ['_select_runtime_action','_mark_satisfied_actions','_abandon_waiter_if_timed_out','_abandon_stuck_running']:
        monkeypatch.setattr(s,name,lambda *a:None)
    monkeypatch.setattr(s,'_mark_done_if_already_satisfied',lambda *a:False)
    monkeypatch.setattr(s,'_direct_build_done_before_resource_gate',AsyncMock(return_value=False))
    monkeypatch.setattr(s,'_live_cost',lambda p:(p.cost_minerals,p.cost_gas))
    monkeypatch.setattr(s,'_live_supply_cost',lambda p:p.cost_supply)
    issued=[]
    async def issue(pa,now):issued.append(pa.canonical_name);pa.state=DONE;return True
    monkeypatch.setattr(s,'_try_issue',issue)
    return s,issued

def action(name,supply,minerals,position=0):
    return PlannedAction('LARVATRAIN_'+name.upper(),'train',canonical_name=name,cost_minerals=minerals,cost_supply=supply,queue_position=position)

@pytest.mark.parametrize('free_supply',[0,-8])
def test_supply_provider_overtakes_supply_blocked_worker_without_reordering(monkeypatch,free_supply):
    s,issued=harness(monkeypatch,free_supply)
    worker=action('Drone',1,50);provider=action('Overlord',0,100,1)
    s.actions=[worker,provider]
    asyncio.run(s.execute())
    assert issued==['Overlord']
    assert s.waiter is worker and worker.state==WAITING
    assert provider.state==DONE

def test_supply_provider_waiter_can_recover_negative_supply(monkeypatch):
    s,issued=harness(monkeypatch,-8)
    provider=action('Overlord',0,100);provider.state=WAITING;s.waiter=provider
    asyncio.run(s.execute())
    assert issued==['Overlord'] and s.waiter is None

def test_recovery_does_not_bypass_mineral_reservations(monkeypatch):
    s,issued=harness(monkeypatch,0,minerals=120)
    s.actions=[action('Drone',1,50),action('Overlord',0,100,1)]
    asyncio.run(s.execute())
    assert not issued and s.waiter.canonical_name=='Drone'

def test_normal_queue_order_and_positive_supply_reservation_remain(monkeypatch):
    s,issued=harness(monkeypatch,1)
    s.actions=[action('Drone',1,50),action('Drone',1,50,1),action('Overlord',0,100,2)]
    asyncio.run(s.execute())
    assert issued==['Drone','Overlord']
    assert s.waiter.canonical_name=='Drone'
