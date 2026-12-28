"""Compatibility CLI for the three-stage agent and optional graph providers."""
from pathlib import Path
import argparse
import os
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from k2d_support import DEFAULT_GAME_TIME_LIMIT, RACES
from k2d_transport import MODEL
from run_vs_ai import VARIANTS, play, parse_difficulty


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--my-bot-name', choices=['universal_llm_batched_kb'], default='universal_llm_batched_kb')
    p.add_argument('--batch-name', default='kb')
    p.add_argument('--run-index', type=int)
    p.add_argument('--match-prefix', default='k2d')
    p.add_argument('--real-time', action=argparse.BooleanOptionalAction, default=False)
    p.add_argument('--skip-version-update', action=argparse.BooleanOptionalAction, default=True)
    p.add_argument('--enemy-build', choices=['random','RandomBuild'], default='random')
    p.add_argument('--map-name',default='KairosJunctionLE')
    p.add_argument('--bot-race',choices=RACES,default='terran')
    p.add_argument('--enemy-race',choices=RACES,default='terran')
    p.add_argument('--variant',choices=VARIANTS,default='kb')
    p.add_argument('--decision-model',default=MODEL)
    p.add_argument('--decision-agent-mode',choices=['naive'],default='naive',
                   help='Legacy runtime flag. Use --variant to select retrieval.')
    p.add_argument('--decision-interval',type=float,default=60.)
    p.add_argument('--game-time-limit', type=int, default=DEFAULT_GAME_TIME_LIMIT,
                   help='Declare a draw after this many game seconds (default: %(default)s)')
    p.add_argument('--enemy-difficulty',type=parse_difficulty,default='Medium')
    p.add_argument('--base-url')
    p.add_argument('--seed',type=int,default=261223)
    p.add_argument('--check-only',action='store_true')
    a=p.parse_args(argv)
    if a.real_time or not a.skip_version_update:
        p.error('This entry only supports non-realtime play with frozen code.')
    for value in (a.match_prefix, a.batch_name):
        if value in ('.','..') or Path(value).name != value:
            p.error('Expected a single safe path component')
    out=ROOT/'game_records'/a.batch_name/f'{a.match_prefix}-{a.run_index or 0}-{time.time_ns()}'
    return play(race=a.bot_race,enemy=a.enemy_race,out=out,map_name=a.map_name,
                difficulty=a.enemy_difficulty,seed=a.seed,interval=a.decision_interval,
                limit=a.game_time_limit,model=a.decision_model,base_url=a.base_url,check_only=a.check_only,variant=a.variant)


if __name__=='__main__':
    main()
