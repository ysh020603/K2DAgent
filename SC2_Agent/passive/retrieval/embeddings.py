"""Minimal OpenAI-compatible embedding client and vector normalization."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import List, Sequence, Tuple

EMBEDDING_DIMENSION = 4096
QUERY_INSTRUCTION = (
    "Instruct: Given a StarCraft II game state and macro-planning query, "
    "retrieve relevant passages about units, buildings, upgrades, counters, "
    "prerequisites, production, costs, and strategic responses.\n"
)


def embedding_endpoint(base_url: str) -> str:
    base = base_url.rstrip("/")
    return base if base.endswith("/embeddings") else base + "/embeddings"


def request_embeddings(
    inputs: Sequence[str],
    *,
    base_url: str,
    model: str,
    timeout: float = 120.0,
) -> Tuple[List[List[float]], float]:
    body = json.dumps({"model": model, "input": list(inputs)}).encode("utf-8")
    request = urllib.request.Request(
        embedding_endpoint(base_url),
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"embedding API HTTP {exc.code}: {detail}") from exc
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    rows = sorted(payload.get("data") or [], key=lambda item: int(item.get("index", 0)))
    vectors = [item.get("embedding") for item in rows]
    if len(vectors) != len(inputs) or any(not isinstance(vector, list) for vector in vectors):
        raise ValueError("embedding API returned an invalid number of vectors")
    return vectors, elapsed_ms


def normalize_vector(vector, *, dimension: int = EMBEDDING_DIMENSION):
    import numpy as np

    result = np.asarray(vector, dtype=np.float32)
    if result.ndim != 1 or result.shape[0] != dimension:
        raise ValueError(f"expected embedding dimension {dimension}, got {result.shape}")
    if not np.all(np.isfinite(result)):
        raise ValueError("embedding contains non-finite values")
    result /= max(float(np.linalg.norm(result)), 1e-12)
    return result


def dense_query(raw_query: str) -> str:
    return QUERY_INSTRUCTION + f"Query:{raw_query}"

