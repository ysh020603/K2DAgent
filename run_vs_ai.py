"""K2DAgent three-stage policy."""
import argparse
import os
from pathlib import Path
import random
import time
import traceback
import math
import json
from k2d_support import DEFAULT_GAME_TIME_LIMIT, ROOT, RACES, bootstrap, atomic, digest
from k2d_transport import MODEL

# Importing SC2_Agent before bootstrap would bypass executor selection.
VARIANTS = ('kb', 'graphrag', 'hipporag2')


def resolve_base_url(base_url=None, *, allow_placeholder=False):
    if os.environ.get('SC2_AGENT_POOL_CONFIG'):
        if base_url:
            raise ValueError('Choose --base-url or SC2_AGENT_POOL_CONFIG, only one at a time')
        return None
    url = base_url or os.environ.get('K2D_BASE_URL')
    if url:
        return url
    if allow_placeholder:
        return 'http://127.0.0.1:8000/v1'
    raise ValueError('Set K2D_BASE_URL or pass --base-url')


def check_engine(root, binary, build):
    """Check the same binary that python-sc2 selects for a requested version."""
    versions = Path(root) / 'Versions'
    folder = versions / f'Base{build}'
    executable = folder / binary
    if not executable.is_file() or not os.access(executable, os.X_OK) or not executable.stat().st_size:
        raise RuntimeError(f'SC2 4.10.0 (Base{build}) required. Missing or unusable executable: {executable}')
    return executable


def check_installation():
    from sc2 import paths
    from SC2_Agent.naive.data_tools.engine_compat import BASE_BUILD
    base = os.environ.get('SC2PATH') or paths.get_user_sc2_install() or paths.BASEDIR[paths.PF]
    root = Path(base).expanduser()
    executable = check_engine(root, paths.BINPATH[paths.PF], BASE_BUILD)
    # The bundled client falls back to the newest build when lookup fails.
    selected = paths.latest_executeble(root / 'Versions', f'Base{BASE_BUILD}')
    if selected != executable:
        raise RuntimeError('Ambiguous SC2 build directory. Check SC2PATH/Versions.')
    return BASE_BUILD


def create_agent(job, out, base_url=None):
    """Create the routed K2D bot, before importing python-sc2 elsewhere."""
    out = Path(out).resolve()
    random.seed(job['seed'])
    cls, identity = bootstrap(job['race'], job['enemy_race'])
    return cls(job, out, resolve_base_url(base_url), identity)


def play(*, race, enemy, out, map_name='AutomatonLE', difficulty='Medium', seed=261223,
         interval=60., limit=DEFAULT_GAME_TIME_LIMIT, model=MODEL, base_url=None,
         check_only=False, variant='kb'):
    if not math.isfinite(interval) or interval < 1 or limit <= 0:
        raise ValueError('Positive game durations required')
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    init = time.time()
    try:
        job = dict(race=race,enemy_race=enemy,map=map_name,difficulty=difficulty,build='RandomBuild',
                   seed=seed,interval=interval,limit=limit,model=model,fog=True)
        if variant != "kb":
            job["variant"] = variant
        bot = create_agent(job, out, resolve_base_url(base_url, allow_placeholder=check_only))
        import native_path, prereq_cache
        native = None
        build_id = check_installation()
        if native_path.enabled():
            native = native_path.install()
        memo = prereq_cache.install()
        from sc2 import maps
        from sc2.main import run_game
        from sc2.data import Race, Difficulty, AIBuild, Result
        from sc2.player import Bot, Computer
        game_map = maps.get(map_name)
        if not game_map.path.stat().st_size:
            raise RuntimeError('Empty map file')
        if not check_only:
            bot.prepare_retrieval()
        manifest = dict(**bot.binding(), native_path=bool(native), base_build=build_id,
                        map_sha256=digest(Path(game_map.path)), started=init)
        atomic(out/'preflight.json',manifest)
        if check_only:
            print(json.dumps(manifest))
            return
        player = Bot(Race[race.title()],bot)
        opponent = Computer(Race[enemy.title()], Difficulty[difficulty], AIBuild.RandomBuild)
        replay = out/'game.SC2Replay'
        result = run_game(game_map, [player,opponent], realtime=False, disable_fog=False, random_seed=seed,
                          sc2_version='4.10',
                          game_time_limit=limit, save_replay_as=str(replay))
        if native:
            atomic(out/'native-path.json',native())
        atomic(out/'prereq-cache.json',memo())
        term = getattr(bot,'_episode_termination',{})
        status = bot.summary()
        natural = term.get('reason')=='natural' and result in (Result.Victory, Result.Defeat, Result.Tie)
        timeout = term.get('reason')=='time_limit' and result==Result.Tie and term.get('game_time',0)>=limit
        record = dict(job=job,executor=bot.identity['version'],result=result.name,termination=term,
                      valid_end=natural or timeout,wall_seconds=round(time.time()-init,2),**status)
        atomic(out/'result.json',record)
        if not record['valid_end'] or not replay.exists() or not replay.stat().st_size:
            raise RuntimeError('Unverified ending or replay')
        if not status['complete_phases'] or not status['accepted'] or not status['issued'] or not status['done']:
            raise RuntimeError('No confirmed macro execution')
        if bot.transport.errors or bot.transport.success != status['calls']:
            raise RuntimeError('Transport receipt mismatch')
        if not (out/'identity.json').is_file() or not (out/'engine-summary.json').is_file():
            raise RuntimeError('Missing engine receipts')
        atomic(out/'FINISHED.json',dict(verified=True,files={p.name:digest(p) for p in out.iterdir()
                       if p.is_file() and p.suffix in ('.json','.gz','.jsonl','.SC2Replay')}))
        print(json.dumps(record))
        return record
    except Exception:
        (out/'error.txt').write_text(traceback.format_exc())
        raise


def parse_difficulty(value):
    choices = ('VeryEasy','Easy','Medium','MediumHard','Hard','Harder','VeryHard')
    for name in choices:
        if name.lower() == value.lower():
            return name
    raise argparse.ArgumentTypeError("Unknown difficulty. Choose from " + ', '.join(choices))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--bot-race','--race',dest='race',choices=RACES,default='zerg')
    p.add_argument('--enemy-race','--enemy',dest='enemy',choices=RACES,default='terran')
    p.add_argument('--map-name',default='AutomatonLE')
    p.add_argument('--enemy-difficulty','--difficulty',dest='difficulty',default='Medium',
                   type=parse_difficulty)
    p.add_argument('--seed',type=int,default=261223)
    p.add_argument('--limit', type=int, default=DEFAULT_GAME_TIME_LIMIT,
                   help='Declare a draw after this many game seconds (default: %(default)s)')
    p.add_argument('--decision-interval',dest='interval',type=float,default=60.)
    p.add_argument('--variant',choices=VARIANTS,default='kb')
    p.add_argument('--decision-model',dest='model',default=MODEL)
    p.add_argument('--base-url')
    p.add_argument('--out',type=Path)
    p.add_argument('--check-only',action='store_true')
    a=p.parse_args()
    if a.out is None:
        a.out=ROOT/'game_records'/f'{a.race}-vs-{a.enemy}-{time.time_ns()}'
    play(**vars(a))


if __name__=='__main__':
    main()
