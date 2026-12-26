"""Cosine dense retrieval through the dedicated embedding API."""

from __future__ import annotations

import hashlib
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Sequence

from SC2_Agent.passive.retrieval.base import apply_char_budget
from SC2_Agent.passive.retrieval.corpus import load_corpus
from SC2_Agent.passive.retrieval.embeddings import (
    EMBEDDING_DIMENSION,
    dense_query,
    normalize_vector,
    request_embeddings,
)
from SC2_Agent.passive.retrieval.logging_utils import append_query_log

from .common import embed_base_url, embed_model, rag_root


class DenseKnowledgeProvider:
    source_name = "raw_markdown_dense"

    def __init__(
        self,
        embeddings_path: str | Path | None = None,
        corpus_path: str | Path | None = None,
        *,
        root: str | Path | None = None,
        base_url: str | None = None,
        model: str | None = None,
        embedder: Callable[[Sequence[str]], Any] | None = None,
        log_queries: bool = True,
    ) -> None:
        store = rag_root(root)
        self.embeddings_path = Path(
            embeddings_path or store / "embedding" / "embeddings.npy"
        )
        self.corpus_path = Path(corpus_path or store / "embedding" / "corpus.jsonl")
        self.base_url = embed_base_url(base_url)
        self.model = embed_model(model)
        self.embedder = embedder
        self.log_root = store / "embedding" / "query_logs"
        self.log_queries = log_queries
        self.context: Dict[str, Any] = {}
        self.corpus: List[Dict[str, Any]] = []
        self.matrix = None

    def bind(self, context: dict) -> None:
        self.context = dict(context)

    def _load(self) -> None:
        if self.matrix is not None:
            return
        import numpy as np

        self.corpus = load_corpus(self.corpus_path)
        matrix = np.load(self.embeddings_path).astype(np.float32)
        if matrix.ndim != 2 or matrix.shape[1] != EMBEDDING_DIMENSION:
            raise ValueError(
                f"dense matrix must have shape (n, {EMBEDDING_DIMENSION}), got {matrix.shape}"
            )
        if matrix.shape[0] != len(self.corpus):
            raise ValueError("dense matrix row count differs from corpus chunk count")
        ids_path = self.embeddings_path.with_name('chunk_ids.npy')
        if ids_path.exists() and np.load(ids_path).tolist() != [c['chunk_id'] for c in self.corpus]:
            raise ValueError('dense chunk IDs do not match corpus row order; rebuild index')
        if not np.isfinite(matrix).all():
            raise ValueError('dense matrix contains non-finite values; rebuild index')
        self.matrix = matrix

    def _query_vector(self, query: str):
        started = time.perf_counter()
        wrapped = dense_query(query)
        if self.embedder is None:
            vectors, api_latency = request_embeddings(
                [wrapped], base_url=self.base_url, model=self.model
            )
            vector = vectors[0]
        else:
            supplied = self.embedder([wrapped])
            if isinstance(supplied, tuple):
                supplied, api_latency = supplied
            else:
                api_latency = (time.perf_counter() - started) * 1000.0
            vector = supplied[0] if len(supplied) == 1 else supplied
        return normalize_vector(vector), float(api_latency)

    def rank(self, query: str, candidate_k: int) -> tuple[List[Dict[str, Any]], float, float]:
        import numpy as np

        self._load()
        vector, embedding_latency = self._query_vector(query)
        started = time.perf_counter()
        scores = self.matrix @ vector
        count = min(max(0, int(candidate_k)), len(scores))
        if count == len(scores):
            indices = np.arange(len(scores))
        elif count:
            indices = np.argpartition(-scores, count - 1)[:count]
        else:
            indices = np.asarray([], dtype=int)
        indices = sorted((int(index) for index in indices), key=lambda index: (-float(scores[index]), index))
        documents = [
            {
                "chunk_id": self.corpus[index]["chunk_id"],
                "source_path": self.corpus[index]["source_path"],
                "heading_path": self.corpus[index].get("heading_path", []),
                "score": float(scores[index]),
                "text": self.corpus[index]["text"],
            }
            for index in indices
        ]
        search_latency = (time.perf_counter() - started) * 1000.0
        return documents, embedding_latency, search_latency

    def retrieve(self, query: str, *, top_k: int, max_chars: int) -> dict:
        candidates, embedding_latency, search_latency = self.rank(query, int(top_k))
        documents, chars = apply_char_budget(candidates, max_chars)
        packet = {
            "source": self.source_name,
            "query": query,
            "top_k": int(top_k),
            "documents": documents,
            "retrieved_chars": chars,
            "latency_ms": round(embedding_latency + search_latency, 3),
            "embedding_latency_ms": round(embedding_latency, 3),
            "search_latency_ms": round(search_latency, 3),
            "candidate_count": len(candidates),
            "selected_count": len(documents),
            "selected_chars": chars,
        }
        if self.log_queries:
            append_query_log(
                self.log_root,
                {
                    "endpoint": self.base_url,
                    "model": self.model,
                    "query_sha256": hashlib.sha256(query.encode("utf-8")).hexdigest(),
                    "embedding_latency_ms": round(embedding_latency, 3),
                    "search_latency_ms": round(search_latency, 3),
                    "dimension": EMBEDDING_DIMENSION,
                    "top_k": int(top_k),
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

