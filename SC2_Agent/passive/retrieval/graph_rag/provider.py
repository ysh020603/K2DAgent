"""Knowledge-only bridge to a local graph worker, with offline evidence replay."""

import hashlib
import json
import os
from urllib.request import Request

from ...knowledge import ordering_packet
from ...state import compact_observation
from . import GRAPH_VARIANTS, PORTS, SOURCES
from .cards import StaticCards
from .common import ROOT, digest, request
from .context import retrieval_input


class GraphProvider:
    def __init__(self, variant):
        if variant not in GRAPH_VARIANTS:
            raise ValueError("Unknown graph variant")
        self.variant = variant
        self.source_name = SOURCES[variant]
        self.cards = StaticCards()
        self.store = self.cards.store
        self.identity = None
        self.recorded = None
        self.failure = None
        self.queries = {}

    def bind(self, obs):
        self.queries.clear()

    def _request(self, path, body=None):
        port = int(os.environ.get("K2D_RETRIEVAL_PORT", PORTS[self.variant]))
        url = f"http://127.0.0.1:{port}/{path}"
        payload = None if body is None else json.dumps(body).encode()
        req = Request(url, data=payload, headers={"Content-Type": "application/json"})
        return request(req, timeout=720 if body else 10)

    def connect(self, model):
        if self.identity is not None:
            return self.identity
        info = self._request("health")
        if (
            info.get("source") != self.source_name
            or info.get("knowledge_sha256") != digest(self.store.database_path)
            or info.get("corpus_sha256") != digest(ROOT / "rag_store/bm25/corpus.jsonl")
            or not info.get("index_sha256")
            or not info.get("tokenizer_sha256")
            or (self.variant == "hipporag2" and info.get("filter_model") != model)
        ):
            raise ValueError("Wrong graph worker, model or knowledge snapshot")
        keys = (
            "source",
            "knowledge_sha256",
            "corpus_sha256",
            "index_sha256",
            "tokenizer_sha256",
            "budgets",
            "filter_model",
        )
        self.identity = {k: info[k] for k in keys if k in info}
        return self.identity

    def replay(self, preparations):
        # The model-dependent search is an external input. Recompute its query,
        # static cards and all downstream arithmetic without any network calls.
        self.recorded = iter(preparations)

    def _retrieve(self, phase, obs, tasks=()):
        query, seeds = retrieval_input(compact_observation(obs, []), tasks, phase)
        body = dict(source=self.source_name, phase=phase, query=query)
        if self.variant == "graphrag":
            body["entity_seeds"] = seeds
        signature = hashlib.sha256(json.dumps(body, ensure_ascii=False).encode()).hexdigest()
        self.queries[phase] = signature
        if self.recorded is not None:
            row = next(self.recorded)
            if row["phase"] != phase or row["source"] != self.source_name:
                raise ValueError("Wrong recorded graph phase")
            packet = row["knowledge"]
            return packet["documents"], [f["name"] for f in packet.get("facts", [])]
        try:
            if self.identity is None:
                raise RuntimeError("Connect to the graph worker before retrieval")
            result = self._request("retrieve", body)
            if any(result.get(k) != v for k, v in self.identity.items()):
                raise RuntimeError("Graph worker identity changed mid-match")
            text = result["context"]
            names = result["entities"]
            if (
                not isinstance(text, str)
                or not text.strip()
                or not isinstance(names, list)
                or not all(isinstance(n, str) for n in names)
            ):
                raise ValueError("Invalid graph evidence")
        except Exception as exc:
            self.failure = exc
            raise
        return [dict(ref=self.variant + ":" + phase, text=text)], names

    def _branch(self, phase, obs):
        docs, _ = self._retrieve(phase, obs)
        return dict(source=self.source_name, documents=docs)

    def query_development_frontier(self, obs, allowed):
        return self._branch("development", obs)

    def analyze_enemy_and_counters(self, obs, allowed):
        return self._branch("enemy", obs)

    def advise(self, tasks, obs):
        docs, names = self._retrieve("ordering", obs, tasks)
        # A task name alone must never unlock costs or prerequisite information.
        facts = [card for n in dict.fromkeys(names) if (card := self.cards.get(n))]
        return ordering_packet(self.source_name, tasks, facts, obs, documents=docs)
