"""Isolated checks for K2DAgent-261223. No model, SC2 or GPU service is contacted."""
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile

import pytest
from k2d_support import ROOT, MANIFEST, RACES, mode, digest, ExecutorFiles
from k2d_transport import DeepSeek, MODEL
from k2d_mechanics import filter_intermediate_commands, transfusion_target
from types import SimpleNamespace as N


def test_original_planner_and_knowledge():
    path = ROOT / 'provenance/source.tar.gz'
    assert digest(path) == MANIFEST['source_archive']
    count=0
    with tarfile.open(path) as archive:
        for entry in archive:
            n=entry.name[2:] if entry.name.startswith('./') else entry.name
            if not entry.isfile() or not n.startswith(('SC2_Agent/naive/race_scripts/',
                'SC2_Agent/passive/','SC2_Agent/naive/runtime.py','SC2_Agent/naive/data_tools/',
                'SC2_Agent/naive/knowledge_tools/','data_sc2_260901/')):
                continue
            live=ROOT/n
            assert live.read_bytes()==archive.extractfile(entry).read(), n
            count+=1
    assert count>=150
    names={(name[2:] if name.startswith('./') else name) for name in tarfile.open(path).getnames()}
    assert 'docs/FORMAL_V7.md' not in names
    assert not any(name.startswith('test_plan/') for name in names)
    assert 'config-local.ini' not in names
    assert 'provenance/config-local.ini.original' not in names


def test_release_pins():
    assert all(digest(ROOT/n)==h for n,h in MANIFEST['shared'].items())
    for v,expected in [('default','af08b33368698fd80c5f00e8164318458016446d8014f4d19e848e73f6b03a7f'),
                       ('zerg','d6ec6e6a280cafffb4517e98cc25202d01fb8274f3ccbfac5b3a0c76dcc79bae'),
                       ('zerg_terran','503ca0d234eaac4bfe6f10b836346cf4dceba793c5a34e4836bc0759d574a6df')]:
        m={k:h for k,h in MANIFEST['shared'].items() if not k.startswith('data/') and k!='config.ini'}
        m.update({k:h for k,h in MANIFEST['files'][v].items() if k!='executor_policy.py'})
        assert len(m)==337 and hashlib.sha256(json.dumps(m,sort_keys=True).encode()).hexdigest()==expected
        assert ExecutorFiles(v).modules


def test_matrix():
    assert [[mode(r,e) for e in RACES] for r in RACES]==[['default']*3,['default']*3,['zerg','zerg_terran','zerg']]
    with pytest.raises(ValueError):
        mode('zerg','random')


def test_zvt_and_routing_safety():
    code="""
from k2d_support import bootstrap
from types import SimpleNamespace as N
c,identity=bootstrap('zerg','terran')
import executor_policy as xp
assert identity['version']=='zerg_terran'
seen=[]
ai=N(race_name='zerg', job={'race':'zerg','enemy_race':'terran'}, time=15., supply_used=120, log=lambda n,x:seen.append(x))
plan=N(ai=ai,enemy_units_manager=N(unit_count=lambda u:int(u==xp.ID.MEDIVAC)),
       unit_values=N(power_by_type=lambda u:2.),zone_manager=N(expansion_zones=[]))
army=N(power=80,ground_power=65,air_power=0)
enemy=N(power=30,ground_presence=25,air_presence=2.)
assert xp.zvt_support_only(plan,army,enemy,1.) and seen[0]['kind']=='zvt_support_push'
enemy.air_presence=2.25
assert not xp.zvt_support_only(plan,army,enemy,1.)
enemy.air_presence=2.
ai.job['enemy_race']='protoss'
assert not xp.zvt_support_only(plan,army,enemy,1.)
ai.job['enemy_race']='terran'
plan.zone_manager.expansion_zones=[N(is_ours=True,assaulting_enemy_power=N(power=1))]
assert not xp.zvt_support_only(plan,army,enemy,1.)
assert len(seen)==1
try:
    bootstrap('protoss','terran')
except RuntimeError:
    pass
else:
    raise AssertionError('unsafe in-process route switch')
"""
    subprocess.run([sys.executable,'-B','-c',code],cwd=ROOT,check=True,timeout=90)


def test_zerg_intermediate_guard():
    unit=N(type_id=N(name='EGG'),tag=12)
    move=N(unit=unit,ability=N(name='MOVE'))
    cancel=N(unit=unit,ability=N(name='CANCEL'))
    attack=N(unit=N(type_id=N(name='ROACH'),tag=14),ability=N(name='ATTACK'))
    kept,blocked=filter_intermediate_commands([move,cancel,attack])
    assert kept==[cancel,attack] and blocked==[dict(tag=12,type='EGG',ability='MOVE')]
    queen=N(tag=1,is_ready=True,health_max=140,health=10)
    assert not transfusion_target(queen,queen)
    assert transfusion_target(queen,N(tag=2,is_ready=True,health_max=100,health=10))
    assert not transfusion_target(queen,N(tag=2,is_ready=False,health_max=100,health=10))


@pytest.mark.parametrize('bad',['reasoning','wrong_model','ok'])
def test_transport_shape(bad, monkeypatch):
    monkeypatch.setenv('K2D_API_KEY','TEST_ONLY_NOT_A_REAL_KEY')
    events=[]
    transport=DeepSeek('http://localhost/v1',lambda n,j:events.append(j))
    def reply(req,timeout):
        body=json.loads(req.data)
        assert body['chat_template_kwargs']=={'enable_thinking':False}
        assert not body['stream'] and body['response_format']['json_schema']['name']=='plan_enemy'
        assert req.get_header('Authorization')=='Bearer TEST_ONLY_NOT_A_REAL_KEY'
        obj=dict(model='not_the_model' if bad=='wrong_model' else transport.model,
                 choices=[dict(message=dict(content='{}'),finish_reason='stop')],
                 usage=dict(completion_tokens_details=dict(reasoning_tokens=int(bad=='reasoning'))))
        return io.BytesIO(json.dumps(obj).encode())
    transport.opener=N(open=reply)
    out=transport(model_key=MODEL,messages=[],response_format={'json_schema':{'name':'plan_enemy'}},max_tokens=512)
    assert bool(out.get('error'))==(bad!='ok') and events[-1]['ok']==(bad=='ok')
    assert 'TEST_ONLY_NOT_A_REAL_KEY' not in str(events)


def test_original_unmapped_order_keeps_queue():
    code="""
from run_vs_ai import create_agent
from tempfile import TemporaryDirectory
from pathlib import Path
from types import SimpleNamespace as N
from unittest.mock import Mock

with TemporaryDirectory() as tmp:
    b=create_agent(dict(race='zerg',enemy_race='terran',model='K2DAgent-Qwen3-1.7B',seed=1,interval=60.),Path(tmp),'http://127.0.0.1:8000/v1')
    from SC2_Agent.passive.runner import Outcome
    b.state=N(game_loop=0)
    b._llm_infer_emit=lambda x:None
    b._integrated_memory=N(update=lambda *a,**kw:{})
    b._visible_enemy_details=lambda:[]
    b._create_runner=lambda:N(run=lambda *a,**kw:Outcome(status='ok',ordered_names=['Frenzy']))
    b.scheduler=Mock()
    b.scheduler.uncommitted_canonical_names.return_value=['Drone']
    b.scheduler.all_planned_actions.return_value=[]
    b._run_decision_pipeline_blocking(trigger_reason='initial_decision')
    assert b.cycles[-1]['error']=='integrated_final_order_unmapped_keep_old_queue',b.cycles
    b.scheduler.replace_uncommitted_queue.assert_not_called()
    assert b._accepted_queue_count==0
"""
    subprocess.run([sys.executable,'-B','-c',code],cwd=ROOT,check=True,timeout=90)
