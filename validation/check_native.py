"""Compare paths and their exact costs for ordinary and exceptional inputs."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import argparse
import json,random
from k2d_support import bootstrap
bootstrap("zerg","terran")
from sc2pathlib.sc2pathlib import PathFind
import numpy as np
import native_path
from prereq_cache import install
from SC2_Agent.naive.data_tools import prereq_runtime

if not __debug__:
    raise RuntimeError('Run validation with assertions enabled')
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--candidate', type=Path, help='Validate a newly compiled library and manifest')
args = parser.parse_args()
if not native_path.supported() or (args.candidate is None and not native_path.enabled()):
    print(json.dumps(dict(skipped=True, reason='Python pathfinder selected', exact_path_pairs=0)))
    sys.exit(0)

random.seed(261223)
gen=np.random.default_rng(261223)
orig=PathFind.find_path
fast,info=native_path.implementation(orig, args.candidate)
for i in range(512):
    maze=PathFind(gen.choice([0,1],size=(36,32),p=[0.17,0.83]))
    maze._influence=gen.random((36,32))*2.
    a=tuple(gen.integers(0,25,2).tolist())
    b=tuple(gen.integers(0,31,2).tolist())
    kw=dict(large=bool(i%2), influence=bool(i&2), window=((0,0),(30,31)) if i&4 else None,
            distance_from_target=1.5 if i&8 else None,heuristic_accuracy=1.0 if i&16 else 1.2)
    original=orig(maze,a,b,**kw)
    replacement=fast(maze,a,b,**kw)
    if original!=replacement:
        raise RuntimeError('Mismatch in path or cost at '+str(i))
orig=prereq_runtime.check_action_prerequisites
record=install()
for unit,worker,ability in [('Hatchery','Larva','LARVATRAIN_DRONE'),('Barracks','SCV','BARRACKSTRAIN_MARINE'),('Gateway','Probe','GATEWAYTRAIN_ZEALOT')]:
    for inventory in [[],[unit],[worker,unit]]:
        e=orig(inventory,[ability])
        f=prereq_runtime.check_action_prerequisites
        r=f(inventory,[ability])
        assert r==e
        r.clear()
        assert f(inventory,[ability])==e and e
print(json.dumps(dict(binary=info,exact_path_pairs=512,cache=record(),passed=True)))
