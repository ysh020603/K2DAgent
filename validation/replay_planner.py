"""Replay recorded planner inputs and model outputs offline."""
import argparse, hashlib, json, subprocess, sys, tarfile, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT/'provenance/source.tar.gz'
MANIFEST = json.loads((ROOT/'provenance/manifest.json').read_text())


def check(folder):
    ref=Path.cwd()
    sys.path.insert(0, str(ref))
    from sc2_runtime import ensure_bundled_python_sc2
    ensure_bundled_python_sc2()
    from SC2_Agent.naive.race_scripts import automation_context_for_race
    from SC2_Agent.naive import knowledge_tools as kb
    from SC2_Agent.passive.knowledge import make_provider
    from SC2_Agent.passive.retrieval.graph_rag import GRAPH_VARIANTS, SOURCES
    from SC2_Agent.passive.runner import PassiveRunner
    info=json.loads((folder/'identity.json').read_text())
    race=info['job']['race']
    enemy=info['job']['enemy_race']
    path,=[p for p in folder.glob('Replay_*.json') if '.llm_calls.' not in p.name]
    interactions=json.loads(path.read_text())['interactions']
    full=max(folder.glob('*.llm_calls.json'),key=lambda p:p.stat().st_size)
    logs=json.loads(full.read_text())['calls']
    variant=info['job'].get('variant','kb')
    assert variant in SOURCES
    view=make_provider(variant)
    assert Path(view.store.database_path).resolve().is_relative_to(ref)
    sent=0
    accepted=0
    for event in interactions:
        obs=event['observation_structured']
        assert (obs['own_race'],obs['enemy_race'])==(race,enemy)
        calls=[c for c in logs if c['decision_cycle']==event['cycle']]
        seen=[]
        def playback(messages,model_key,response_format,max_tokens):
            row=calls[len(seen)]
            assert row['phase']==response_format['json_schema']['name']
            assert model_key==row['model_key'] and max_tokens==row['max_tokens']
            if row['prompt']!=messages:
                idx=0 if row['prompt'][0]!=messages[0] else 1
                old=row['prompt'][idx]['content']
                new=messages[idx]['content']
                offset=next((i for i,(a,b) in enumerate(zip(old,new)) if a!=b),min(len(old),len(new)))
                raise AssertionError((folder.name,event['cycle'],row['phase'],row['prompt'][0]==messages[0],offset,old[offset:offset+50],new[offset:offset+50]))
            seen.append(row['seq'])
            return dict(content=row['output'],finish_reason=row['finish_reason'],model=model_key)
        view.bind(obs)
        if variant in GRAPH_VARIANTS:
            view.replay(event['knowledge_preparations'])
        r=PassiveRunner(backend=view,model_key=info['job']['model'],variant=variant,model_caller=playback)
        result=r.run(obs,race=race, enemy_race=enemy,decision_interval_seconds=info['job']['interval'],
             canonical_unit_names=kb.race_unit_names(race),canonical_upgrade_names=kb.race_upgrade_names(race),
             race_automation_context=automation_context_for_race(race),race_context=kb.race_prompt_context(race),
             old_uncommitted_names=event['old_uncommitted_canonical_names'],decision_cycle=event['cycle'],
             trigger_reason=event['decision_event_trigger'])
        if variant in GRAPH_VARIANTS:
            assert view.queries==event['retrieval_queries']
            assert result.tool_results==event['knowledge_preparations']
        if len(seen)!=len(calls) or result.status!=event['dataagent_status']:
            raise AssertionError((event['cycle'],result.errors,seen,len(calls)))
        if 'queue_id' in event:
            assert result.ordered_names==event['decision']['accepted_ordered_names']
            accepted+=1
        sent+=len(seen)
    assert len(logs)==sent and accepted>0
    return dict(matchup=folder.name,exact_prompts=sent,cycles=len(interactions),exact_accepted_queues=accepted)


def materialize(target):
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()!=MANIFEST['source_archive']:
        raise RuntimeError('K2D archive mismatch')
    with tarfile.open(ARCHIVE) as arc:
        for file in arc:
            if not file.isfile():
                continue
            if file.name.endswith(('.json','.py','.ini','.txt','.md')) and not file.name.startswith(('tests/','rag_store/')):
                dest=target/file.name
                if not dest.resolve().is_relative_to(target):
                    raise RuntimeError('Unsafe archive entry')
                dest.parent.mkdir(parents=True,exist_ok=True)
                dest.write_bytes(arc.extractfile(file).read())


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Use standard Python with asserts enabled')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('paths', type=Path, nargs='+', metavar='MATCH_DIR')
    args = parser.parse_args()
    if args.worker:
        print(json.dumps([check(name) for name in args.paths]))
    else:
        with tempfile.TemporaryDirectory(prefix='k2d-replay-') as tmp:
            materialize(Path(tmp))
            subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),'--worker',
                            *[str(s.resolve()) for s in args.paths]],cwd=tmp,check=True)
