"""Select and verify the per-game executor before importing SC2 or Sharpy."""
from __future__ import annotations

import hashlib
import importlib
import importlib.util
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
RACES = ('protoss', 'terran', 'zerg')
DEFAULT_GAME_TIME_LIMIT = 1200
MANIFEST = json.loads((ROOT / 'provenance/manifest.json').read_text())
PHASES = ('plan_development','plan_enemy','final_order')


def atomic(path, value):
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=str) + '\n')
    tmp.replace(path)


def mode(race, enemy):
    if race not in RACES or enemy not in RACES:
        raise ValueError('Explicit race and enemy are required')
    if race != 'zerg':
        return 'default'
    return 'zerg_terran' if enemy == 'terran' else 'zerg'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_knowledge(store):
    """Check the bytes on disk and the indexes actually loaded by the planner."""
    frozen = MANIFEST['knowledge']
    database = ROOT / frozen['path']
    if store.database_path.resolve() != database or digest(database) != frozen['sha256']:
        raise RuntimeError('Knowledge database does not match the release snapshot')
    for name in ('entities', 'relations', 'sub_members'):
        if len(getattr(store, name)) != frozen[name]:
            raise RuntimeError('Loaded knowledge count differs for ' + name)
    return dict(frozen)


class ExecutorFiles:
    """Load only the exact release modules. No process-wide path to another project."""
    def __init__(self, version):
        self.version = version
        base = ROOT if version == 'default' else ROOT / 'executors' / version
        self.modules = {}
        for rel, expected in MANIFEST['files'][version].items():
            file = base / rel
            if digest(file) != expected:
                raise RuntimeError('Executor mismatch: ' + rel)
            self.modules[rel[:-3].replace('/', '.')] = file

    def find_spec(self, fullname, path=None, target=None):
        if fullname in self.modules:
            return importlib.util.spec_from_file_location(fullname, self.modules[fullname])
        return None

    def verify(self):
        loaded = {}
        for name, path in self.modules.items():
            module = importlib.import_module(name)
            if Path(module.__file__).resolve() != path or digest(path) != MANIFEST['files'][self.version][name.replace('.', '/')+'.py']:
                raise RuntimeError('Unverified executor module: ' + name)
            loaded[name] = str(path.relative_to(ROOT))
        from sharpy.plans.tactics import zone_attack
        from SC2_Agent.naive.execution import scheduler
        if self.version != 'default':
            import executor_policy
            if not (executor_policy.VERSION == self.version and zone_attack.xp is scheduler.xp is executor_policy):
                raise RuntimeError('Executor policy mismatch')
        elif hasattr(zone_attack, 'xp') or hasattr(scheduler, 'xp'):
            raise RuntimeError('Unexpected Zerg executor')
        return dict(version=self.version, loaded=loaded)


def bootstrap(race, enemy):
    version = mode(race, enemy)
    if any(k in sys.modules for k in ('SC2_Agent', 'sc2', 'sharpy', 'executor_policy')):
        raise RuntimeError('Launch each matchup in a fresh process before importing SC2 modules')
    os.chdir(ROOT)
    if version == 'default':
        os.environ.pop('SC2_EXECUTOR', None)
    else:
        os.environ['SC2_EXECUTOR'] = version
    for rel, expected in MANIFEST['shared'].items():
        if digest(ROOT / rel) != expected:
            raise RuntimeError('Shared engine file mismatch: ' + rel)
    for rel, expected in MANIFEST['planner_catalogs'].items():
        if digest(ROOT / rel) != expected:
            raise RuntimeError('Planner catalog mismatch: ' + rel)
    files = ExecutorFiles(version)
    sys.meta_path.insert(0, files)
    from sc2_runtime import ensure_bundled_python_sc2
    ensure_bundled_python_sc2()
    from k2d_agent import ArenaKnowledgeBot
    import k2d_mechanics
    k2d_mechanics.install_sharpy()
    return ArenaKnowledgeBot, files.verify()
