"""Reciprocal-rank fusion over the existing BM25 and dense indexes."""

from __future__ import annotations

import hashlib
import time
from pathlib import Path
from typing import Any, Dict, List

from SC2_Agent.passive.retrieval.base import apply_char_budget
from SC2_Agent.passive.retrieval.corpus import file_sha256
from SC2_Agent.passive.retrieval.logging_utils import append_query_log

from .bm25_backend import BM25KnowledgeProvider
from .common import env_int, rag_root
from .dense_backend import DenseKnowledgeProvider


class HybridKnowledgeProvider:
    source_name = "raw_markdown_bm25_dense_rrf"

    def __init__(
        self,
        bm25: BM25KnowledgeProvider | None = None,
        dense: DenseKnowledgeProvider | None = None,
        *,
        root: str | Path | None = None,
        bm25_candidate_k: int | None = None,
        dense_candidate_k: int | None = None,
        rrf_k: int | None = None,
        log_queries: bool = True,
    ) -> None:
        store = rag_root(root)
        self.bm25 = bm25 or BM25KnowledgeProvider(root=store, log_queries=False)
        self.dense = dense or DenseKnowledgeProvider(root=store, log_queries=False)
        bm25_corpus = getattr(self.bm25, "corpus_path", None)
        dense_corpus = getattr(self.dense, "corpus_path", None)
        if bm25_corpus is not None and dense_corpus is not None:
            bm25_path, dense_path = Path(bm25_corpus), Path(dense_corpus)
            if (
                bm25_path.is_file()
                and dense_path.is_file()
                and file_sha256(bm25_path) != file_sha256(dense_path)
            ):
                raise ValueError(
                    "hybrid retrieval requires identical BM25 and dense corpora"
                )
        self.bm25_candidate_k = bm25_candidate_k or env_int("SC2_BM25_CANDIDATE_K", 20)
        self.dense_candidate_k = dense_candidate_k or env_int("SC2_DENSE_CANDIDATE_K", 20)
        self.rrf_k = rrf_k or env_int("SC2_HYBRID_RRF_K", 60)
        self.log_queries = log_queries
        self.log_root = store / "hybrid" / "query_logs"
        self.context: Dict[str, Any] = {}

    def bind(self, context: dict) -> None:
        self.context = dict(context)
        self.bm25.bind(context)
        self.dense.bind(context)

    def retrieve(self, query: str, *, top_k: int, max_chars: int) -> dict:
        started = time.perf_counter()
        bm25_rows = self.bm25.rank(query, self.bm25_candidate_k)
        dense_rows, embedding_latency, search_latency = self.dense.rank(
            query, self.dense_candidate_k
        )
        fused: Dict[str, Dict[str, Any]] = {}
        for rank, row in enumerate(bm25_rows, 1):
            entry = fused.setdefault(
                str(row["chunk_id"]),
                {**row, "rrf_score": 0.0, "bm25_rank": None, "dense_rank": None},
            )
            entry["rrf_score"] += 1.0 / (self.rrf_k + rank)
            entry["bm25_rank"] = rank
            entry["bm25_score"] = row["score"]
        for rank, row in enumerate(dense_rows, 1):
            entry = fused.setdefault(
                str(row["chunk_id"]),
                {**row, "rrf_score": 0.0, "bm25_rank": None, "dense_rank": None},
            )
            entry["rrf_score"] += 1.0 / (self.rrf_k + rank)
            entry["dense_rank"] = rank
            entry["dense_score"] = row["score"]
        candidates: List[Dict[str, Any]] = sorted(
            fused.values(),
            key=lambda item: (-float(item["rrf_score"]), str(item["chunk_id"])),
        )[: max(0, int(top_k))]
        for item in candidates:
            item["score"] = item["rrf_score"]
        documents, chars = apply_char_budget(candidates, max_chars)
        total_latency = (time.perf_counter() - started) * 1000.0
        packet = {
            "source": self.source_name,
            "query": query,
            "top_k": int(top_k),
            "documents": documents,
            "retrieved_chars": chars,
            "latency_ms": round(total_latency, 3),
            "embedding_latency_ms": round(embedding_latency, 3),
            "dense_search_latency_ms": round(search_latency, 3),
            "candidate_count": len(fused),
            "selected_count": len(documents),
            "selected_chars": chars,
            "rrf_k": self.rrf_k,
        }
        if self.log_queries:
            append_query_log(
                self.log_root,
                {
                    "query_sha256": hashlib.sha256(query.encode("utf-8")).hexdigest(),
                    "query": query,
                    "top_k": int(top_k),
                    "rrf_k": self.rrf_k,
                    "latency_ms": round(total_latency, 3),
                    "embedding_latency_ms": round(embedding_latency, 3),
                    "candidate_count": len(fused),
                    "selected_count": len(documents),
                    "selected_chars": chars,
                    "results": [
                        {
                            "chunk_id": item["chunk_id"],
                            "rrf_score": item["rrf_score"],
                            "bm25_rank": item.get("bm25_rank"),
                            "dense_rank": item.get("dense_rank"),
                            "rank": rank,
                        }
                        for rank, item in enumerate(documents, 1)
                    ],
                },
            )
        return packet

