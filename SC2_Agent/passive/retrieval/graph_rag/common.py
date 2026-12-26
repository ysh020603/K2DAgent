"""File and OpenAI-compatible client helpers used by the optional graph workers."""

import hashlib
import json
import os
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[4]
EMBED_MODEL = "Qwen3-Embedding-8B"
CHUNK_TOKENS = 96


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save(path, value):
    with Path(path).open("x", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, separators=(",", ":"))


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def external(path):
    path = Path(path).expanduser().resolve()
    if path.is_relative_to(ROOT):
        raise ValueError("Keep generated graph files outside the repository")
    return path


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(req, timeout):
    with build_opener(ProxyHandler({}), NoRedirect()).open(req, timeout=timeout) as res:
        return json.load(res)


def api(kind, payload):
    embed = kind == "EMBED"
    base = os.environ[f"K2D_{kind}_BASE_URL"].rstrip("/")
    key = os.environ.get(f"K2D_{kind}_API_KEY", "EMPTY")
    url = base + ("/embeddings" if embed else "/chat/completions")
    req = Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key},
    )
    parsed = urlparse(base)
    if (
        parsed.scheme not in ("http", "https")
        or not parsed.hostname
        or parsed.username
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Invalid model endpoint")
    data = request(req, timeout=240 if embed else 600)
    if data.get("model") != payload["model"]:
        raise ValueError("Unexpected retrieval model")
    return data


def embed(texts):
    import numpy as np

    data = api("EMBED", dict(model=EMBED_MODEL, input=texts))
    rows = sorted(data["data"], key=lambda r: r["index"])
    if [r["index"] for r in rows] != list(range(len(texts))):
        raise ValueError("Invalid embedding order")
    arr = np.asarray([r["embedding"] for r in rows], dtype=np.float32)
    if (
        arr.shape != (len(texts), 4096)
        or not np.isfinite(arr).all()
        or (np.linalg.norm(arr, axis=1) == 0).any()
    ):
        raise ValueError("Invalid embedding values")
    return arr
