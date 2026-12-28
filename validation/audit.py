"""Offline verification of each accepted order, executed queue slot, API and engine receipt."""
import argparse
from collections import Counter
import gzip
import mpyq
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from k2d_support import DEFAULT_GAME_TIME_LIMIT, digest, mode, MANIFEST, PHASES, RACES, atomic
from k2d_transport import payload_bytes
from sc2_runtime import ensure_bundled_python_sc2
ensure_bundled_python_sc2()
from sc2.data import ActionResult
from sc2.ids.ability_id import AbilityId
from SC2_Agent.passive.runner import response_schema
from SC2_Agent.passive.retrieval.graph_rag import GRAPH_VARIANTS, SOURCES
from SC2_Agent.naive.data_tools import action_candidates_for_entity


def read(p):
    return json.loads(p.read_text())


def lines(p):
    return [json.loads(s) for s in p.read_text().splitlines()]


def audit(d):
    seal=read(d/'FINISHED.json')
    assert seal['verified'] and not (d/'error.txt').exists()
    names={p.name for p in d.iterdir() if p.suffix in ('.json','.jsonl','.gz','.SC2Replay') and p.name!='FINISHED.json'}
    assert names==set(seal['files']) and all(digest(d/name)==h for name,h in seal['files'].items())
    result=read(d/'result.json')
    pre,ident=read(d/'preflight.json'),read(d/'identity.json')
    job=result['job']
    assert job==pre['job']==ident['job']
    race,enemy=job['race'],job['enemy_race']
    v=mode(race,enemy)
    assert ident['executor']==pre['executor']
    assert ident['executor']['version']==v==result['executor']
    variant=job.get('variant','kb')
    assert ident['engine']['base_build']==75689 and ident['knowledge']==SOURCES[variant]
    if variant in GRAPH_VARIANTS:
        worker=ident['retrieval']
        assert worker==pre['retrieval'] and worker['source']==SOURCES[variant]
        assert worker['knowledge_sha256']==MANIFEST['knowledge']['sha256']
        assert worker['corpus_sha256']==digest(ROOT/'rag_store/bm25/corpus.jsonl')
        assert worker['index_sha256'] and worker['tokenizer_sha256']
        if variant=='hipporag2':
            assert worker['filter_model']==ident['served_model']
    modules=ident['executor']['loaded']
    assert set(modules.keys())=={f[:-3].replace('/','.') for f in MANIFEST['files'][v]}
    for key,file in modules.items():
        assert digest(ROOT/file)==MANIFEST['files'][v][key.replace('.','/')+'.py']
    assert job['model'] and job['fog'] and job['build']=='RandomBuild'
    served = ident.get('served_model', job['model'])
    assert served and served == pre.get('served_model', job['model'])
    if 'knowledge_snapshot' in ident or 'knowledge_snapshot' in pre:
        assert ident['knowledge_snapshot'] == pre['knowledge_snapshot'] == MANIFEST['knowledge']
        assert pre['base_build'] == ident['engine']['base_build']
    term=result['termination']
    assert term['reason']=='natural' or (term['reason']=='time_limit' and term['game_time']>=job['limit'] and result['result']=='Tie')
    assert result['valid_end'] and result['result'] in ('Victory','Defeat','Tie')
    with (d/'game.SC2Replay').open('rb') as f:
        assert f.read(3)==b'MPQ'
    raw=mpyq.MPQArchive(str(d/'game.SC2Replay'))
    try:
        meta=json.loads(raw.read_file('replay.gamemetadata.json'))
        assert raw.read_file('replay.game.events')
    finally:
        raw.file.close()
    assert meta['GameVersion']=='4.10.0.75689' and Path(meta['MapName']).stem==job['map']
    assert [player['AssignedRace'].lower() for player in meta['Players']]==[race[:4],enemy[:4]]
    game_outcome=meta['Players'][0]['Result']
    if term['reason']=='time_limit':
        assert game_outcome=='Undecided'
    else:
        assert game_outcome==dict(Victory='Win', Defeat='Loss', Tie='Tie')[result['result']]
    replay,=[p for p in d.glob('Replay_*.json') if '.llm_calls.' not in p.name]
    rec=read(replay)
    md=rec['metadata']
    assert (md['result'],md['my_race'].lower(),md['enemy_race'].lower())==(result['result'],race,enemy)
    summary=read(d/'engine-summary.json')
    err=Counter()
    wire=batches=0
    with gzip.open(d/'engine-receipts.jsonl.gz','rt') as stream:
        for s in stream:
            loop, cmds,miss=json.loads(s)
            assert miss is None and 0<=loop<=term['game_loop']
            batches+=1
            for ability,tags,target,queued,status in cmds:
                wire+=1
                code=ActionResult(status)
                if code!=ActionResult.Success:
                    try:
                        name=AbilityId(ability).name
                    except ValueError:
                        name=str(ability)
                    err[code.name,name]+=1
    assert batches==summary['stats']['batches']>0
    assert wire==summary['stats']['wire_commands']==summary['stats']['response_codes']>0
    assert Counter(summary['rejections'])==Counter({k:sum(n for (reason,_),n in err.items() if reason==k)
                                                   for k,_ in err})
    all_req=lines(d/'requests.jsonl')
    api=[x for x in all_req if x['ok']]
    calls=read(max(d.glob('*.llm_calls.json'),key=lambda p:p.stat().st_size))['calls']
    assert len(calls)==len(api)==result['calls']>0
    for i,(q,c) in enumerate(zip(api,calls),1):
        assert q['call']==c['seq']==i and q['model']==c['model']==served
        assert c['model_key']==job['model']
        assert c['phase'] in PHASES and c['phase']==q['phase']
        assert c['usage']==q['usage'] and q['finish']==c['finish_reason']
        assert not (q['usage'].get('completion_tokens_details') or {}).get('reasoning_tokens')
        assert c['dataagent_variant']==variant and not c['native_tools_used'] and not c['provider_reasoning']
        body=payload_bytes(served, c['prompt'], c['max_tokens'], response_schema(c['phase'], []))
        assert hashlib.sha256(body).hexdigest()==q['payload_sha256']
    cycles=lines(d/'cycles.jsonl')
    assert len(cycles)==result['cycles']==len(rec['interactions'])>0
    queues={}
    degraded=0
    for i,(c,ev) in enumerate(zip(cycles,rec['interactions']),1):
        assert i==c['cycle']==ev['cycle'] and ev['dataagent_variant']==variant
        assert ev['decision_protocol']=='passive_json_v1'
        assert ev['game_time']<term['game_time'] and ev['game_time']==c['time']
        group=[a for a in calls if a['decision_cycle']==i]
        assert [a['phase'] for a in group if a['json_valid']]==c['phases']
        if not c['orders']:
            assert c['error'] in ('integrated_decision_failed_keep_old_queue','integrated_final_order_not_canonical_keep_old_queue','integrated_final_order_unmapped_keep_old_queue')
            continue
        assert c['orders']==ev['decision']['accepted_ordered_names']
        assert c['status'] in ('ok','recovered') and not c['error']
        assert c['preparations']==len(ev['knowledge_preparations'])==3
        assert all(prep['source']==SOURCES[variant] for prep in ev['knowledge_preparations'])
        if variant in GRAPH_VARIANTS:
            assert set(ev['retrieval_queries'])=={'development','enemy','ordering'}
        assert list(dict.fromkeys(a['phase'] for a in group))==list(PHASES)
        assert 'final_order' in c['phases']
        if set(c['phases'])!=set(PHASES):
            assert ev['final_validation']['degraded_branches']
            degraded+=1
        for pos,name in enumerate(c['orders'],1):
            key=ev['queue_id'],pos
            assert key not in queues and action_candidates_for_entity(race,name)
            queues[key]=name
    actions=lines(d/'execution.jsonl')
    keyed={(x['queue_id'],x['queue_position']):x['canonical_name'] for x in actions}
    assert keyed==queues and len(queues)==result['submitted']
    for field,check in [('issued',lambda a:a['issued']),('done',lambda a:a['state']=='DONE')]:
        assert len({(a['queue_id'],a['queue_position']) for a in actions if check(a)})==result[field]>0
    assert len({k[0] for k in queues})==result['accepted']
    if race=='zerg':
        tac=lines(d/'executor.jsonl')
        assert tac and any(a['kind']=='gate' for a in tac)
    if pre.get('native_path'):
        n=read(d/'native-path.json')
        assert n['passed'] and n['compared']>0 and read(d/'prereq-cache.json')['passed']
    return dict(match=race+'-'+enemy, seed=job['seed'],difficulty=job['difficulty'],map=job['map'],executor=v,
                mpq_result=game_outcome,game_seconds=term['game_time'],limit=job['limit'],end=term['reason'],result=result['result'],
                cycles=len(cycles),accepted=result['accepted'],degraded=degraded,
                calls=len(calls),http_retries=len(all_req)-len(api),invalid_call_attempts=result['invalid_calls'],
                recovered=sum(r['status']=='recovered' for r in cycles),
                usage_complete=all({'prompt_tokens','completion_tokens'} <= q['usage'].keys() for q in api),
                input_tokens=sum(a['usage'].get('prompt_tokens', 0) for a in api),
                output_tokens=sum(a['usage'].get('completion_tokens', 0) for a in api),
                orders=len(queues),issued=result['issued'],done=result['done'],wire=wire,
                engine_rejections={'/'.join(key):value for key,value in err.items()},
                display_name=md['bot_name'],executor_events=result['tactics'],
                receipt=digest(d/'FINISHED.json'),folder=str(d.relative_to(ROOT)) if d.is_relative_to(ROOT) else d.name)


def main():
    if not __debug__:
        raise RuntimeError('Assertions must be enabled')
    p=argparse.ArgumentParser()
    p.add_argument('paths',nargs='+',type=Path)
    p.add_argument('--matrix',action='store_true')
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    results=[]
    for path in a.paths:
        row=audit(path.resolve())
        results.append(row)
        print(row['match'],row['executor'],row['result'],row['calls'],row['orders'],row['issued'],row['done'],row['engine_rejections'])
    if a.matrix:
        assert len(results)==9 and {r['match'] for r in results}=={a+'-'+b for a in RACES for b in RACES}
        assert all(r['difficulty']=='Medium' and r['limit']==DEFAULT_GAME_TIME_LIMIT for r in results)
        assert len({r['seed'] for r in results})==9 and {r['map'] for r in results}=={'AutomatonLE','KairosJunctionLE'}
    nums=('cycles','accepted','calls','invalid_call_attempts','degraded','recovered','http_retries','orders','issued','done','wire','input_tokens','output_tokens')
    total={k:sum(x[k] for x in results) for k in nums}
    print(total)
    if a.out:
        atomic(a.out,dict(verified=True,matrix=a.matrix,totals=total,results=results))


if __name__=='__main__':
    main()
