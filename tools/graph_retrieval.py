"""Build or serve one supplied-graph backend in its own Python environment."""

import argparse
import os
import sys
from pathlib import Path

# Keep the upstream SDKs and python-sc2 in independent environments.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "SC2_Agent" / "passive" / "retrieval"))
from graph_rag import GRAPH_VARIANTS, PHASES, PORTS, SOURCES
from graph_rag.common import digest, external, load, save
from graph_rag.split import split_sources


def backend_for(variant):
    if variant == "graphrag":
        from graph_rag import graphrag_backend as backend
    else:
        os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
        from graph_rag import hipporag_backend as backend
    return backend


def make_app(search, identity, budgets):
    from fastapi import FastAPI, HTTPException

    app = FastAPI()

    @app.get("/health")
    def health():
        return identity

    @app.post("/retrieve")
    def retrieve(body: dict):
        phase = body.get("phase")
        if body.get("source") != identity["source"] or phase not in PHASES:
            raise HTTPException(status_code=400, detail="Mismatched source or phase")
        result = search.retrieve(body["query"], body.get("entity_seeds", []), budgets[phase])
        names = [r["entity"] for r in result["records"].get("entities", []) if r.get("in_context", True)]
        return {**identity, "context": result["context"], "entities": names}

    return app


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("build", "serve"))
    p.add_argument("--variant", required=True, choices=GRAPH_VARIANTS)
    p.add_argument("--index", required=True, type=external)
    p.add_argument(
        "--tokenizer",
        required=True,
        action="append",
        type=Path,
        help="tokenizer.json; repeat during build to bound chunks across models",
    )
    p.add_argument("--source", type=Path, help="Graph exported in the game environment")
    p.add_argument("--port", type=int)
    p.add_argument("--budgets", nargs=3, type=int, metavar=("DEV", "ENEMY", "ORDER"))
    args = p.parse_args()
    if args.action == "build" and (not args.source or args.index.exists()):
        p.error("build requires --source and an unused --index outside the repository")
    if args.action == "serve" and len(args.tokenizer) != 1:
        p.error("serve requires one decision tokenizer")
    from tokenizers import Tokenizer

    toks = [Tokenizer.from_file(str(t)) for t in args.tokenizer]
    source = SOURCES[args.variant]
    expected = dict(
        source=source,
        knowledge_sha256=digest(ROOT / "data_sc2_260901/data_base_sc2_260901.json"),
        corpus_sha256=digest(ROOT / "rag_store/bm25/corpus.jsonl"),
    )
    if not os.environ.get("K2D_EMBED_BASE_URL"):
        p.error("Set K2D_EMBED_BASE_URL for the Qwen3-Embedding-8B endpoint")
    if args.action == "build" and args.variant == "graphrag" and not os.environ.get("K2D_REPORT_BASE_URL"):
        p.error("Set K2D_REPORT_BASE_URL before building GraphRAG")
    backend = backend_for(args.variant)
    if args.action == "build":
        data = load(args.source)
        if any(data.get(k) != expected[k] for k in ("knowledge_sha256", "corpus_sha256")):
            p.error("Source must be exported from the current release")
        split_sources(data, toks)
        args.index.mkdir(parents=True)
        backend.build(args.index, data, toks[0])
        files = {
            str(path.relative_to(args.index)): digest(path)
            for path in sorted(args.index.rglob("*"))
            if path.is_file() and path.suffix not in {".lock", ".tmp"}
        }
        save(args.index / "index_manifest.json", {**expected, "files": files})
        return

    import uvicorn

    path = args.index / "index_manifest.json"
    manifest = load(path)
    if any(manifest.get(k) != v for k, v in expected.items()) or not manifest.get("files"):
        p.error("Wrong retrieval variant or source snapshot")
    for name, checksum in manifest["files"].items():
        if digest(args.index / name) != checksum:
            p.error(f"Index checksum mismatch for {name}")
    defaults = {"graphrag": (1144, 850, 836), "hipporag2": (1419, 429, 800)}
    budgets = dict(zip(PHASES, args.budgets or defaults[args.variant], strict=True))
    if not all(128 <= n <= 6000 for n in budgets.values()):
        p.error("Budgets must be between 128 and 6000 tokens")
    identity = {
        **expected,
        "index_sha256": digest(path),
        "budgets": budgets,
        "tokenizer_sha256": digest(args.tokenizer[0]),
    }
    if args.variant == "hipporag2":
        if not os.environ.get("K2D_FILTER_MODEL"):
            p.error("Set K2D_FILTER_MODEL to the served decision model")
        identity["filter_model"] = os.environ["K2D_FILTER_MODEL"]
        if not os.environ.get("K2D_FILTER_BASE_URL"):
            p.error("Set K2D_FILTER_BASE_URL before serving HippoRAG 2")
    app = make_app(backend.Search(args.index, toks[0]), identity, budgets)
    uvicorn.run(app, host="127.0.0.1", port=args.port or PORTS[args.variant], access_log=False)


if __name__ == "__main__":
    main()
