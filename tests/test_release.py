"""Public release regression checks. No live endpoints or game client required."""
import asyncio
import hashlib
import inspect
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
from types import SimpleNamespace as NS

import pytest

import native_path
from API_Tools.llm_caller import pool_api_key
from k2d_support import MANIFEST, ROOT, verify_knowledge
from k2d_transport import ChatTransport
from run_vs_ai import check_engine, resolve_base_url


@pytest.mark.parametrize("override, expected", [(None, 1200), (90, 90)])
def test_match_time_limit(monkeypatch, override, expected):
    import run_vs_ai
    from tools import run_experiment

    assert inspect.signature(run_vs_ai.play).parameters["limit"].default == 1200
    limits = []

    def capture(**kwargs):
        limits.append(kwargs["limit"])

    monkeypatch.setattr(run_vs_ai, "play", capture)
    monkeypatch.setattr(run_experiment, "play", capture)
    args = [] if override is None else ["--limit", str(override)]
    monkeypatch.setattr(sys, "argv", ["run_vs_ai.py", *args])
    run_vs_ai.main()
    run_experiment.main([] if override is None else ["--game-time-limit", str(override)])
    assert limits == [expected, expected]


def test_early_drain_is_pending_and_consumed_once():
    from SC2_Agent.naive.runtime import UniversalLLMBot

    triggers = []

    class Dummy:
        _decision_trigger = UniversalLLMBot._decision_trigger
        _queue_had_work_since_decision = True
        _decision_cycle_count = 1
        _last_decision_time = 0.0
        decision_interval_seconds = 60
        MIN_RETRIGGER_SECONDS = 5
        scheduler = NS(is_drained=lambda: True)

        def _run_decision_pipeline_blocking(self, trigger_reason):
            # A rejected refresh leaves the queue empty.
            triggers.append((self.time, trigger_reason))

    bot = Dummy()
    for bot.time in (2, 4.9, 5, 5.1, 10, 59, 60, 65):
        asyncio.run(UniversalLLMBot.pre_step_execute(bot))
    assert triggers == [(5, 'queue_drained'), (65, 'interval_elapsed')]
    bot._queue_had_work_since_decision = True
    assert bot._decision_trigger(now=75, drained=False) is None
    assert bot._decision_trigger(now=75, drained=True) == 'queue_drained'
    assert bot._decision_trigger(now=125, drained=True) == 'interval_elapsed'


def test_check_engine_rejects_wrong_build_and_empty_files(tmp_path):
    binary = 'SC2_x64'
    wrong = tmp_path / 'Versions' / 'Base90000' / binary
    wrong.parent.mkdir(parents=True)
    wrong.write_bytes(b'fake')
    wrong.chmod(0o755)
    with pytest.raises(RuntimeError, match='Base75689'):
        check_engine(tmp_path, binary, 75689)
    target = tmp_path / 'Versions' / 'Base75689' / binary
    target.parent.mkdir()
    target.touch(mode=0o755)
    with pytest.raises(RuntimeError, match='Base75689'):
        check_engine(tmp_path, binary, 75689)
    target.write_bytes(b'nonempty')
    assert check_engine(tmp_path, binary, 75689) == target


def test_snapshot_checks_content_and_loaded_counts(tmp_path, monkeypatch):
    import k2d_support
    frozen = MANIFEST['knowledge']
    from SC2_Agent.passive.knowledge_store import KnowledgeStore
    store = KnowledgeStore()
    assert verify_knowledge(store) == frozen
    store.relations.clear()
    with pytest.raises(RuntimeError, match='relations'):
        verify_knowledge(store)
    monkeypatch.setattr(k2d_support, 'ROOT', tmp_path)
    database = tmp_path / frozen['path']
    database.parent.mkdir()
    database.write_text('{}')
    with pytest.raises(RuntimeError, match='snapshot'):
        verify_knowledge(KnowledgeStore(database))


def test_anonymous_archive():
    with tarfile.open(ROOT / 'provenance/source.tar.gz') as archive:
        for member in archive:
            assert member.isfile() and not member.issym()
            assert member.uid == member.gid == member.mtime == 0
            assert not member.uname and not member.gname
            assert not set(member.pax_headers) - {'path'}
            path = Path(member.name)
            assert not path.is_absolute() and '..' not in path.parts
            assert not any(p.startswith('.') or p.endswith('.egg-info') for p in path.parts)
            assert path.name not in ('config-local.ini', 'config.json')
            assert path.parts[0] not in ('API_config', 'game_records', 'provenance')


def test_pool_only_alias_and_request_receipt(tmp_path, monkeypatch):
    cfg = tmp_path / 'pool.json'
    cfg.write_text(json.dumps({'llm_agents_pool': {'my-key': {
        'model_name': 'served-model', 'api_key': 'EMPTY',
        'api_urls': ['http://localhost:7001/v1', 'http://localhost:7002/v1']}}}))
    monkeypatch.setenv('SC2_AGENT_POOL_CONFIG', str(cfg))
    monkeypatch.setenv('LLM_API_KEY', 'local-test-only')
    monkeypatch.delenv('K2D_BASE_URL', raising=False)
    monkeypatch.delenv('LLM_MAX_CONCURRENT_REQUESTS', raising=False)
    assert pool_api_key({'api_key': 'YOUR_SECRET_API_KEY'}) == 'local-test-only'
    assert resolve_base_url() is None
    with pytest.raises(ValueError, match='only one'):
        resolve_base_url('http://localhost:7001/v1')
    events, requests = [], []
    adapter = ChatTransport.from_settings(None, lambda n, e: events.append((n, e)), 'my-key')

    def reply(request, timeout):
        requests.append(request)
        assert request.get_header('Authorization') == 'Bearer local-test-only'
        assert json.loads(request.data)['model'] == 'served-model'
        return io.BytesIO(json.dumps({
            'model': 'served-model',
            'choices': [{'message': {'content': '{}'}, 'finish_reason': 'stop'}],
        }).encode())

    adapter.opener = NS(open=reply)
    for _ in range(2):
        result = adapter(model_key='my-key', messages=[], max_tokens=256,
                         response_format={'json_schema': {'name': 'final_order'}})
        assert result['model'] == 'served-model'
    assert len({r.full_url for r in requests}) == 2
    assert adapter.success == len(events) == 2 and adapter.errors == 0
    assert events[0][0] == 'requests.jsonl'
    assert events[0][1]['payload_sha256'] == hashlib.sha256(requests[0].data).hexdigest()
    assert 'local-test-only' not in str(events)
    with pytest.raises(ValueError, match='Missing model'):
        ChatTransport.from_settings(None, print, 'unknown')


def test_native_platform_fallback(monkeypatch):
    monkeypatch.setattr(native_path.platform, 'system', lambda: 'Darwin')
    monkeypatch.setenv('K2D_NATIVE', '1')
    assert not native_path.enabled()
    monkeypatch.setattr(native_path.platform, 'system', lambda: 'Linux')
    monkeypatch.setenv('K2D_NATIVE', '0')
    assert not native_path.enabled()


def test_offline_replay_matches_live_planner(tmp_path):
    # Generate the calls with the exact catalog used by the runtime.
    from SC2_Agent.passive import runtime
    from SC2_Agent.naive.race_scripts import automation_context_for_race
    from SC2_Agent.passive.knowledge import KBProvider
    from SC2_Agent.passive.runner import PassiveRunner

    race = 'zerg'
    job = dict(race=race, enemy_race='terran', interval=60., model='fixture')
    obs = dict(own_race=race, enemy_race='terran', time_seconds=0,
               own_completed={'DRONE': 12, 'HATCHERY': 1, 'LARVA': 3, 'OVERLORD': 1},
               own_under_construction={}, economy={'minerals': 50, 'vespene': 0, 'supply_left': 2})
    calls = []

    def reply(**request):
        phase = request['response_format']['json_schema']['name']
        content = {'tasks': [], 'summary': 'no enemy'}
        if phase == 'plan_development':
            content = dict(summary='economy', tasks=[dict(name='Drone', count=1, priority=5,
                                                          purpose='economy', evidence_refs=[])])
        if phase == 'final_order':
            content = dict(reason='economy', ordered_tasks=[dict(name='Drone', count=1)])
        output = json.dumps(content)
        calls.append(dict(seq=len(calls)+1, decision_cycle=1, phase=phase,
                          max_tokens=request['max_tokens'], model_key=request['model_key'],
                          prompt=request['messages'], output=output, finish_reason='stop'))
        return dict(content=output, finish_reason='stop')

    store = KBProvider()
    store.bind(obs)
    runner = PassiveRunner(backend=store, model_key=job['model'], variant='kb', model_caller=reply)
    result = runner.run(obs, race=race, enemy_race='terran', decision_interval_seconds=60.,
                        canonical_unit_names=runtime.race_unit_names(race),
                        canonical_upgrade_names=runtime.race_upgrade_names(race),
                        race_automation_context=automation_context_for_race(race),
                        race_context=runtime.race_prompt_context(race), old_uncommitted_names=[],
                        decision_cycle=1, trigger_reason='initial_decision')
    assert len(calls) == 3 and result.ordered_names == ['Drone']
    event = dict(cycle=1, observation_structured=obs, old_uncommitted_canonical_names=[],
                 decision_event_trigger='initial_decision', dataagent_status=result.status,
                 queue_id=1, decision={'accepted_ordered_names': result.ordered_names})
    for name, data in [('identity', {'job': job}), ('Replay_test', {'interactions': [event]}),
                       ('k2d.llm_calls', {'calls': calls})]:
        (tmp_path / (name + '.json')).write_text(json.dumps(data))
    check = subprocess.run([sys.executable, '-B', str(ROOT / 'validation/replay_planner.py'),
                            str(tmp_path)], cwd=tmp_path, check=True, capture_output=True, text=True)
    assert json.loads(check.stdout)[0]['exact_prompts'] == 3
