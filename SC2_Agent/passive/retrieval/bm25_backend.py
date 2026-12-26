"""BM25 retrieval over the shared raw-Markdown corpus."""

from __future__ import annotations

import hashlib
import pickle
import re
import time
from pathlib import Path
from typing import Any, Dict, List

from SC2_Agent.passive.retrieval.base import apply_char_budget
from SC2_Agent.passive.retrieval.corpus import load_corpus
from SC2_Agent.passive.retrieval.logging_utils import append_query_log

from .common import rag_root

TOKEN_RE = re.compile(r"[A-Za-z0-9_+.'-]+")
BM25_K1 = 1.5
BM25_B = 0.75


def bm25_tokenize(text: str) -> List[str]:
    return TOKEN_RE.findall(str(text).lower())


class BM25KnowledgeProvider:
    source_name = "raw_markdown_bm25"

    def __init__(
        self,
        index_path: str | Path | None = None,
        corpus_path: str | Path | None = None,
        *,
        root: str | Path | None = None,
        log_queries: bool = True,
    ) -> None:
        store = rag_root(root)
        self.index_path = Path(index_path or store / "bm25" / "bm25.pkl")
        self.corpus_path = Path(corpus_path or store / "bm25" / "corpus.jsonl")
        self.log_root = store / "bm25" / "query_logs"
        self.log_queries = log_queries
        self.context: Dict[str, Any] = {}
        self.corpus: List[Dict[str, Any]] = []
        self.index = None
        self.k1 = BM25_K1
        self.b = BM25_B

    def bind(self, context: dict) -> None:
        self.context = dict(context)

    def _load(self) -> None:
        if self.index is not None:
            return
        with self.index_path.open("rb") as handle:
            payload = pickle.load(handle)
        if isinstance(payload, dict):
            tokenized = payload.get("tokenized_corpus")
            self.k1 = float(payload.get("k1", BM25_K1))
            self.b = float(payload.get("b", BM25_B))
        else:
            tokenized = None
            self.index = payload
        self.corpus = load_corpus(self.corpus_path)
        if self.index is None:
            from rank_bm25 import BM25Okapi

            if tokenized is None:
                tokenized = [bm25_tokenize(str(item["text"])) for item in self.corpus]
            self.index = BM25Okapi(tokenized, k1=self.k1, b=self.b)

    def rank(self, query: str, candidate_k: int) -> List[Dict[str, Any]]:
        self._load()
        scores = self.index.get_scores(bm25_tokenize(query))
        order = sorted(range(len(scores)), key=lambda index: (-float(scores[index]), index))
        result = []
        for index in order[: max(0, candidate_k)]:
            chunk = self.corpus[index]
            result.append(
                {
                    "chunk_id": chunk["chunk_id"],
                    "source_path": chunk["source_path"],
                    "heading_path": chunk.get("heading_path", []),
                    "score": float(scores[index]),
                    "text": chunk["text"],
                }
            )
        return result

    def retrieve(self, query: str, *, top_k: int, max_chars: int) -> dict:
        started = time.perf_counter()
        candidates = self.rank(query, max(0, int(top_k)))
        documents, chars = apply_char_budget(candidates, max_chars)
        latency = (time.perf_counter() - started) * 1000.0
        packet = {
            "source": self.source_name,
            "query": query,
            "top_k": int(top_k),
            "documents": documents,
            "retrieved_chars": chars,
            "latency_ms": round(latency, 3),
            "candidate_count": len(candidates),
            "selected_count": len(documents),
            "selected_chars": chars,
        }
        if self.log_queries:
            append_query_log(
                self.log_root,
                {
                    "query_sha256": hashlib.sha256(query.encode("utf-8")).hexdigest(),
                    "query": query,
                    "top_k": int(top_k),
                    "latency_ms": round(latency, 3),
                    "candidate_count": len(candidates),
                    "selected_count": len(documents),
                    "selected_chars": chars,
                    "results": [
                        {
                            "chunk_id": item["chunk_id"],
                            "score": item["score"],
                            "rank": rank,
                        }
                        for rank, item in enumerate(documents, 1)
                    ],
                },
            )
        return packet

