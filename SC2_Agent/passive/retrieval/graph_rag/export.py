"""Export the existing graph, without new entity/relation extraction."""

import argparse
import collections
import json
import re
from pathlib import Path

from k2d_support import verify_knowledge

from .cards import StaticCards
from .common import ROOT, digest, external, load, save


def norm(text):
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


def export():
    kb = StaticCards()
    frozen = verify_knowledge(kb.store)
    db = load(kb.store.database_path)
    corpus_path = ROOT / "rag_store/bm25/corpus.jsonl"
    corpus = [json.loads(s) for s in corpus_path.read_text().splitlines()]
    nodes = [dict(e, entity_type=k) for k, rows in db.items() for e in rows]
    relations = [r for e in nodes for r in e.get("relations", [])]
    aliases = {norm(e["name"]): e["name"] for e in nodes}
    sources = {}
    texts = {}
    links = collections.defaultdict(set)
    elinks = collections.defaultdict(set)
    for c in corpus:
        uid = c["chunk_id"]
        sources.setdefault(c["source_path"], []).append(c)
        ename = aliases.get(norm(c["entity_title"]))
        texts[uid] = {
            "id": uid,
            "text": c["text"],
            "entity_ids": [],
            "relationship_ids": [],
            "document_ids": [c["source_path"]],
            "n_tokens": c["token_count"],
            "source_path": c["source_path"],
            "provenance": "original_markdown",
        }
        if ename:
            elinks[ename].add(uid)
    names = {e["name"] for e in nodes}
    relrows = []
    for i, r in enumerate(relations):
        rid = r["relation_id"]
        u = r["subject_name"]
        v = r["object_name"]
        if u not in names or v not in names:
            raise ValueError(f"Missing endpoint for relation {rid}")
        for f in r.get("fact", []):
            path = f["document"].removeprefix("markdown/")
            evidence = " ".join(f["evidence_text"].split())
            candidates = sources.get(path, [])
            matches = [c["chunk_id"] for c in candidates if evidence in " ".join(c["text"].split())]
            if not matches:
                # Preserve the exact source block when historical chunk boundaries split it.
                uid = "evidence:" + f["fact_id"]
                texts.setdefault(
                    uid,
                    {
                        "id": uid,
                        "text": f["evidence_text"],
                        "entity_ids": [],
                        "relationship_ids": [],
                        "document_ids": [path],
                        "source_path": path,
                        "provenance": "exact_markdown_evidence",
                        "line_start": f.get("line_start"),
                        "line_end": f.get("line_end"),
                    },
                )
                matches = [uid]
            links[rid].update(matches)
        if not r.get("fact"):
            uid = "structured:" + rid
            texts[uid] = {
                "id": uid,
                "text": f"Structured SC2 fact: {u} --{r['relation']}--> {v}. " + " ".join(r["description"]),
                "entity_ids": [],
                "relationship_ids": [],
                "document_ids": ["structured_database"],
                "source_path": "data_sc2_260901/data_base_sc2_260901.json",
                "provenance": "structured_data_inference",
            }
            links[rid].add(uid)
        for uid in links[rid]:
            texts[uid]["relationship_ids"].append(rid)
            elinks[u].add(uid)
            elinks[v].add(uid)
        relrows.append(
            {
                "id": rid,
                "short_id": str(i),
                "source": u,
                "target": v,
                "description": f"{u} --{r['relation']}--> {v}. " + " ".join(r["description"]),
                "weight": 1.0,
                "text_unit_ids": sorted(links[rid]),
                "relation_type": r["relation"],
            }
        )
    entities = []
    cards = {}
    for i, e in enumerate(nodes):
        name = e["name"]
        card = kb.get(name)
        if card:
            cards[name] = card
        static = {k: e[k] for k in ("race", "minerals", "gas", "supply", "tech_chain") if k in e}
        if card:
            static = {k: card[k] for k in ("cost", "population", "requirements", "requirements_known")}
        description = f"{name} ({e['entity_type']}). " + json.dumps(static, separators=(",", ":"))
        prose = " ".join(e.get("description") or [])
        description += "\n" + prose[:700]
        if e["entity_type"] == "SubOntology":
            description += " Members: " + ", ".join(e.get("members", []))
        entities.append(
            {
                "id": name,
                "title": name,
                "short_id": str(i),
                "type": e["entity_type"],
                "description": description,
                "text_unit_ids": sorted(elinks[name]),
                "community_ids": [],
            }
        )
        for uid in elinks[name]:
            texts[uid]["entity_ids"].append(name)
    for i, t in enumerate(texts.values()):
        t["short_id"] = str(i)
    output = {
        "entities": entities,
        "relationships": relrows,
        "text_units": list(texts.values()),
        "static_cards": cards,
    }
    output["knowledge_sha256"] = frozen["sha256"]
    output["corpus_sha256"] = digest(corpus_path)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    path = external(parser.parse_args().out)
    path.parent.mkdir(parents=True, exist_ok=True)
    save(path, export())


if __name__ == "__main__":
    main()
