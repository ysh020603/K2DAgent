"""Exact-input memoization of pure scheduler queries over the frozen database.

Live entity collection still runs on every call. No observation, game-frame
state, availability boolean, or reward score is cached independently of its
complete original input. Returned reports are deep copies.
"""
import hashlib,json
from copy import deepcopy
from functools import lru_cache

def memoize(original,maximum=4096):
    @lru_cache(maxsize=maximum)
    def cached(entities,actions):
        return deepcopy(original(list(entities),list(actions)))
    def query(entities,actions,*,data_path=None):
        if data_path is not None:return original(entities,actions,data_path=data_path)
        return deepcopy(cached(tuple(entities),tuple(actions)))
    query.cache_info=cached.cache_info
    return query

def database_digest(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def install():
    from SC2_Agent.naive.data_tools import prereq_runtime
    from SC2_Agent.naive.data_tools.sc2_data_common import load_database
    assert not hasattr(prereq_runtime.check_action_prerequisites,'cache_info'),'Cache already installed'
    data=load_database();digest=database_digest(data)
    query=memoize(prereq_runtime.check_action_prerequisites)
    prereq_runtime.check_action_prerequisites=query
    def audit():
        assert database_digest(data)==digest,'Execution database mutated during the episode'
        return dict(passed=True,database_sha256=digest,cache=query.cache_info()._asdict(),
            version='exact-entities-actions-v1',deepcopy_returned=True)
    return audit
