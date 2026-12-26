"""Graph method boundaries, offline queue replay and shared executor selection."""

import json
import subprocess
import sys
from types import SimpleNamespace as NS

import pytest

from k2d_support import MANIFEST, ROOT, digest
from SC2_Agent.passive.knowledge import make_provider
from SC2_Agent.passive.retrieval.graph_rag import GRAPH_VARIANTS, PHASES, SOURCES
from SC2_Agent.passive.retrieval.graph_rag.common import external
from SC2_Agent.passive.retrieval.graph_rag.context import (
    retrieval_input,
    split_exact_text,
)
from SC2_Agent.passive.retrieval.graph_rag.passages import mention_pattern, pack
from SC2_Agent.passive.runner import PassiveRunner


class CharacterTokenizer:
    def encode(self, text, add_special_tokens=False):
        return NS(ids=list(text), offsets=[(i, i + 1) for i in range(len(text))])


def test_lossless_evidence_and_source_budget():
    tok = CharacterTokenizer()
    raw = "One sentence. Two sentences.\nAnother line with 中文."
    chunks = split_exact_text(raw, [tok], 14)
    assert "".join(s for a, b, s in chunks) == raw
    assert all(raw[a:b] == s and b - a <= 14 for a, b, s in chunks)
    assert not mention_pattern("Roach").search("approach the base")
    assert mention_pattern("Roach").search("a Roach")
    ranked = [
        dict(id=n, text=s, entities=[n], provenance="test", relationship_ids=[n], score=1)
        for n, s in [("Marine", "x" * 2000), ("Drone", "Worker unit")]
    ]
    data = dict(
        entities=[{"title": r["id"]} for r in ranked],
        static_cards={r["id"]: {"kind": "Unit"} for r in ranked},
    )
    result = pack(ranked, data, tok, 1000)
    assert result["tokens"] <= 1000
    assert [r["entity"] for r in result["records"]["entities"]] == ["Drone"]
    assert "Marine" not in result["context"]


def test_derived_graph_files_stay_outside_release(tmp_path):
    assert external(tmp_path / "graph") == (tmp_path / "graph").resolve()
    with pytest.raises(ValueError):
        external(ROOT / "game_records" / "graph")
    assert {p.suffix for p in (ROOT / "SC2_Agent/passive/retrieval/graph_rag").iterdir() if p.is_file()} == {
        ".py"
    }


def test_export_uses_release_entities_and_engine_compatible_cards():
    from SC2_Agent.passive.retrieval.graph_rag.export import export
    from SC2_Agent.naive.data_tools.engine_compat import UNSUPPORTED_UPGRADES

    data = export()
    assert data["knowledge_sha256"] == MANIFEST["knowledge"]["sha256"]
    assert len(data["relationships"]) == MANIFEST["knowledge"]["relations"]
    assert len(data["entities"]) == MANIFEST["knowledge"]["entities"] + MANIFEST["knowledge"]["sub_members"]
    cards = data["static_cards"]
    assert not UNSUPPORTED_UPGRADES.intersection(cards)
    reqs = cards["LiberatorAGRangeUpgrade"]["requirements"]
    assert {r["entity"] for r in reqs if r["condition_kind"] == "producer"} == {"StarportTechLab"}
    assert all(r["text_unit_ids"] for r in data["relationships"])


def test_explicit_seeds_are_phase_specific():
    state = {"enemy_observed": {"Marine": 3}, "own_completed": {"Drone": 12}}
    tasks = [dict(name=str(i), count=1) for i in range(10)]
    assert retrieval_input(state, tasks, "development")[1] == []
    assert retrieval_input(state, tasks, "enemy")[1] == ["Marine"]
    assert retrieval_input(state, tasks, "ordering")[1] == list("012345")


def worker_info(variant):
    return dict(
        source=SOURCES[variant],
        knowledge_sha256=MANIFEST["knowledge"]["sha256"],
        corpus_sha256=digest(ROOT / "rag_store/bm25/corpus.jsonl"),
        index_sha256="1" * 64,
        tokenizer_sha256="2" * 64,
        filter_model="fixture",
        budgets=dict.fromkeys(PHASES, 850),
    )


@pytest.mark.parametrize("variant", GRAPH_VARIANTS)
def test_identity_and_failure_do_not_fall_back_to_kb(monkeypatch, variant):
    view = make_provider(variant)
    info = worker_info(variant)
    monkeypatch.setattr(view, "_request", lambda path, body=None: dict(info, source=SOURCES["kb"]))
    with pytest.raises(ValueError):
        view.connect("fixture")
    monkeypatch.setattr(
        view,
        "_request",
        lambda path, body=None: info if path == "health" else dict(info, index_sha256="3" * 64),
    )
    if variant == "hipporag2":
        with pytest.raises(ValueError):
            view.connect("wrong-model")
    view.connect("fixture")
    with pytest.raises(RuntimeError, match="identity"):
        view.query_development_frontier(dict(own_race="zerg"), [])
    assert view.failure


@pytest.mark.parametrize("variant", GRAPH_VARIANTS)
def test_graph_planner_and_offline_replay(variant, monkeypatch, tmp_path):
    from SC2_Agent.naive import knowledge_tools as kb
    from SC2_Agent.naive.race_scripts import automation_context_for_race

    obs = dict(
        own_race="zerg",
        enemy_race="terran",
        time_seconds=20,
        own_completed={"Drone": 12},
        enemy_current_visible={"Marine": 2},
        economy={"minerals": 100, "supply_left": 2},
    )
    view = make_provider(variant)
    info = worker_info(variant)
    requests = []

    def exchange(path, body=None):
        if path == "health":
            return info
        requests.append(body)
        return dict(info, context="Evidence for " + body["phase"], entities=["Drone", "Drone", "unknown"])

    monkeypatch.setattr(view, "_request", exchange)
    view.connect("fixture")
    view.bind(obs)
    calls = []

    def reply(**req):
        phase = req["response_format"]["json_schema"]["name"]
        content = dict(tasks=[], summary="enemy")
        if phase == "plan_development":
            content = dict(
                tasks=[
                    dict(name=n, count=1, priority=5, purpose="production", evidence_refs=[])
                    for n in ["Drone", "Overlord"]
                ],
                summary="development",
            )
        if phase == "final_order":
            content = dict(ordered_tasks=[dict(name="Drone", count=1)], reason="economy")
        output = json.dumps(content)
        calls.append(
            dict(
                seq=len(calls) + 1,
                decision_cycle=1,
                phase=phase,
                max_tokens=req["max_tokens"],
                model_key="fixture",
                prompt=req["messages"],
                output=output,
                finish_reason="stop",
            )
        )
        return dict(content=output, finish_reason="stop")

    runner = PassiveRunner(backend=view, model_key="fixture", variant=variant, model_caller=reply)
    result = runner.run(
        obs,
        race="zerg",
        enemy_race="terran",
        decision_interval_seconds=60.0,
        canonical_unit_names=kb.race_unit_names("zerg"),
        canonical_upgrade_names=kb.race_upgrade_names("zerg"),
        race_automation_context=automation_context_for_race("zerg"),
        old_uncommitted_names=[],
    )
    assert result.ordered_names == ["Drone"] and len(calls) == 3
    assert [r["phase"] for r in requests] == list(PHASES)
    assert all(
        "Evidence for " + phase in call["prompt"][-1]["content"]
        for phase, call in zip(PHASES, calls, strict=True)
    )
    if variant == "graphrag":
        assert [r["entity_seeds"] for r in requests] == [[], ["Marine"], ["Drone", "Overlord"]]
    else:
        assert all("entity_seeds" not in r for r in requests)
    assert [f["name"] for f in result.validation["advice"]["facts"]] == ["Drone"]
    job = dict(race="zerg", enemy_race="terran", model="fixture", interval=60.0, variant=variant)
    event = dict(
        cycle=1,
        observation_structured=obs,
        old_uncommitted_canonical_names=[],
        knowledge_preparations=result.tool_results,
        retrieval_queries=view.queries,
        decision_event_trigger="initial_decision",
        dataagent_status=result.status,
        queue_id=1,
        decision={"accepted_ordered_names": result.ordered_names},
    )
    for name, data in [
        ("identity", {"job": job}),
        ("Replay_test", {"interactions": [event]}),
        ("k2d.llm_calls", {"calls": calls}),
    ]:
        (tmp_path / (name + ".json")).write_text(json.dumps(data))
    check = subprocess.run(
        [sys.executable, "-B", str(ROOT / "validation/replay_planner.py"), str(tmp_path)],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    )
    assert json.loads(check.stdout)[0]["exact_prompts"] == 3


@pytest.mark.parametrize("variant", GRAPH_VARIANTS)
def test_release_bot_uses_original_executor(variant):
    code = """
from run_vs_ai import create_agent
from tempfile import TemporaryDirectory
from pathlib import Path
import sys
with TemporaryDirectory() as tmp:
    bot=create_agent(dict(race='zerg',enemy_race='terran',model='fixture',variant=sys.argv[1],
                          seed=1,interval=60.),Path(tmp),'http://127.0.0.1:8000/v1')
    from SC2_Agent.passive.runner import PassiveRunner
    from SC2_Agent.passive.retrieval.graph_rag import SOURCES
    identity=bot.binding()
    assert identity['executor']['version']=='zerg_terran'
    assert identity['knowledge']==SOURCES[sys.argv[1]]
    assert type(bot._create_runner()) is PassiveRunner
    assert not any(m in sys.modules for m in ['graphrag','hipporag'])
"""
    subprocess.run([sys.executable, "-B", "-c", code, variant], cwd=ROOT, check=True, timeout=90)
