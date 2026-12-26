"""GraphRAG 2.7 supplied graph, Leiden reports, and budgeted local search."""

import json
import os
from copy import deepcopy
from dataclasses import fields

import networkx as nx
import numpy as np
from graphrag.data_model.community_report import CommunityReport
from graphrag.data_model.entity import Entity
from graphrag.data_model.relationship import Relationship
from graphrag.data_model.text_unit import TextUnit
from graphrag.query.context_builder.local_context import (
    build_entity_context,
    build_relationship_context,
)
from graphrag.query.structured_search.local_search.mixed_context import (
    LocalSearchMixedContext,
)
from graphrag.vector_stores.base import VectorStoreDocument, VectorStoreSearchResult

from .common import api, embed, save
from .context import compact_entity_description

ENTITY_LOCAL_BUDGET_SHARE = 0.55
CONTEXT_PARAMETERS = {
    "text_unit_prop": 0.25,
    "community_prop": 0.1,
    "top_k_mapped_entities": 3,
    "top_k_relationships": 3,
    "use_community_summary": True,
    "return_candidate_context": False,
}


def build(folder, data, tok):
    from graphrag.index.operations.cluster_graph import cluster_graph
    from graphrag.prompts.index.community_report import COMMUNITY_REPORT_PROMPT

    model = os.environ.get("K2D_REPORT_MODEL", "Qwen3-14B")
    graph = nx.Graph()
    graph.add_nodes_from(e["title"] for e in data["entities"])
    for r in data["relationships"]:
        u, v = r["source"], r["target"]
        if u != v:
            graph.add_edge(u, v, weight=graph.get_edge_data(u, v, {}).get("weight", 0) + 1)
    communities = cluster_graph(graph, max_cluster_size=20, use_lcc=False, seed=20261121)
    # Use one fixed leaf-level report per entity, preserving small disconnected components.
    latest = {}
    for level, cid, _parent, names in communities:
        for name in names:
            if name not in latest or level > latest[name][0]:
                latest[name] = (level, cid)
    groups = {}
    for name, (_, cid) in latest.items():
        groups.setdefault(str(cid), []).append(name)
    for e in data["entities"]:
        e["rank"] = graph.degree(e["title"])
        e["community_ids"] = [str(latest[e["title"]][1])] if e["title"] in latest else []
    for r in data["relationships"]:
        r["rank"] = graph.degree(r["source"]) + graph.degree(r["target"])
    byname = {e["title"]: e for e in data["entities"]}
    reports = []
    for cid, names in sorted(groups.items()):
        name_set = set(names)
        edges = [r for r in data["relationships"] if r["source"] in name_set and r["target"] in name_set]
        rows = ["Entities\nid|entity|description"]
        for n in sorted(names):
            e = byname[n]
            rows.append(f"{e['short_id']}|{n}|{e['description']}")
        rows.append("Relationships\nid|source|target|description")
        for r in sorted(edges, key=lambda r: (-r["rank"], r["id"])):
            text = f"{r['short_id']}|{r['source']}|{r['target']}|{r['description']}"
            if len(tok.encode("\n".join(rows + [text]), add_special_tokens=False).ids) > 11000:
                continue
            rows.append(text)
        context = "\n".join(rows)
        prompt = COMMUNITY_REPORT_PROMPT.replace("{input_text}", context).replace(
            "{max_report_length}", "600"
        )
        prompt += "\nUse only the supplied SC2 facts; preserve directional relations and conditions. Return a JSON object. Keep summary below 100 words."
        payload = {
            "model": model,
            "temperature": 0,
            "max_tokens": 2300,
            "chat_template_kwargs": {"enable_thinking": False},
            "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": prompt}],
        }
        response = api("REPORT", payload)
        raw = response["choices"][0]["message"]["content"]
        report = json.loads(raw)
        if not all(k in report for k in ("title", "summary", "findings", "rating")):
            raise ValueError(f"Incomplete official community report: {cid}")
        full = (
            report["title"]
            + "\n"
            + report["summary"]
            + "\n"
            + "\n".join(
                str(f.get("summary", "")) + "\n" + str(f.get("explanation", "")) for f in report["findings"]
            )
        )
        row = {
            "id": "report:" + cid,
            "short_id": cid,
            "community_id": cid,
            "title": report["title"],
            "summary": report["summary"],
            "full_content": full,
            "rank": float(report["rating"]),
            "size": len(names),
        }
        reports.append(row)
    data["community_reports"] = reports
    texts = [e["title"] + ": " + e["description"] for e in data["entities"]]
    matrix = np.concatenate([embed(texts[i : i + 8]) for i in range(0, len(texts), 8)])
    matrix /= np.linalg.norm(matrix, axis=1, keepdims=True)
    np.save(folder / "entity_embeddings.npy", matrix)
    save(folder / "graph.json", data)


QUERY_PREFIX = (
    "Instruct: Given a StarCraft II game state and macro-planning query, "
    "retrieve relevant passages about units, buildings, upgrades, counters, "
    "prerequisites, production, costs, and strategic responses.\nQuery:"
)


class ModelTokenizer:
    def __init__(self, tokenizer):
        self.t = tokenizer

    def encode(self, text):
        return self.t.encode(text, add_special_tokens=False).ids

    def decode(self, tokens):
        return self.t.decode(tokens)

    def num_tokens(self, text):
        return len(self.encode(text))


class Embedder:
    def embed(self, text, **kwargs):
        return embed([QUERY_PREFIX + text])[0].tolist()


class ExactCosineStore:
    """Exact normalized cosine adapter; selection and graph expansion remain GraphRAG's."""

    def __init__(self, entities, matrix):
        self.entities = entities
        self.matrix = matrix
        self.last = []

    def similarity_search_by_text(self, text, text_embedder, k=10, **kwargs):
        v = np.asarray(text_embedder(text), dtype=np.float32)
        if v.shape != (4096,) or not np.isfinite(v).all():
            raise ValueError("Invalid query embedding")
        v /= max(float(np.linalg.norm(v)), 1e-12)
        scores = self.matrix @ v
        order = np.argsort(-scores, kind="stable")[:k]
        self.last = [{"entity": self.entities[int(i)].title, "score": float(scores[i])} for i in order]
        return [
            VectorStoreSearchResult(
                document=VectorStoreDocument(
                    id=self.entities[int(i)].id, text=self.entities[int(i)].description, vector=None
                ),
                score=float(scores[i]),
            )
            for i in order
        ]


def construct(cls, rows):
    allowed = {f.name for f in fields(cls)}
    return [cls(**{k: deepcopy(v) for k, v in r.items() if k in allowed}) for r in rows]


class BudgetedLocalContext(LocalSearchMixedContext):
    """Reserve local space for edges before invoking GraphRAG's own packing/ranking."""

    def _build_local_context(self, selected_entities, max_context_tokens=8000, **kwargs):
        unique = list({e.id: e for e in selected_entities}.values())
        entity_text, frame = build_entity_context(
            selected_entities=unique,
            tokenizer=self.tokenizer,
            max_context_tokens=int(max_context_tokens * ENTITY_LOCAL_BUDGET_SHARE),
            include_entity_rank=kwargs.get("include_entity_rank", False),
            rank_description=kwargs.get("rank_description", "relationship count"),
            column_delimiter=kwargs.get("column_delimiter", "|"),
        )
        names = set(frame["entity"]) if "entity" in frame else set()
        bounded = [e for e in unique if e.title in names]
        # The upstream routine initially lets the relationship table consume the
        # entire local budget, then rolls it back if entities + edges overflow.
        # Give its unchanged edge selector the actual remaining budget instead.
        remaining = max(0, max_context_tokens - self.tokenizer.num_tokens(entity_text) - 8)
        edge_text, edge_frame = build_relationship_context(
            selected_entities=bounded,
            relationships=list(self.relationships.values()),
            tokenizer=self.tokenizer,
            max_context_tokens=remaining,
            top_k_relationships=kwargs.get("top_k_relationships", 3),
            include_relationship_weight=kwargs.get("include_relationship_weight", False),
            relationship_ranking_attribute=kwargs.get("relationship_ranking_attribute", "rank"),
            column_delimiter=kwargs.get("column_delimiter", "|"),
            context_name="Relationships",
        )
        assert not self.covariates, "This adapter is defined for the current SC2 graph without covariates"
        for data in (frame, edge_frame):
            if not data.empty:
                data["in_context"] = True
        return entity_text + "\n\n" + edge_text, {"entities": frame, "relationships": edge_frame}


class Search:
    def __init__(self, folder, tokenizer):
        from .common import load

        self.graph = load(folder / "graph.json")
        self.matrix = np.load(folder / "entity_embeddings.npy", allow_pickle=False)
        if self.matrix.shape != (len(self.graph["entities"]), 4096):
            raise ValueError("Index dimension mismatch")
        self.matrix.setflags(write=False)
        self.tokenizer = ModelTokenizer(tokenizer)

    def retrieve(self, query, seeds, budget):
        # The upstream builder annotates relationships. Never reuse mutated objects.
        graph = self.graph
        tokenizer = self.tokenizer
        matrix = self.matrix
        embedder = Embedder()
        context_entities = [
            {**e, "description": compact_entity_description(e, graph["static_cards"].get(e["title"]))}
            for e in graph["entities"]
        ]
        entities = construct(Entity, context_entities)
        store = ExactCosineStore(entities, matrix)
        builder = BudgetedLocalContext(
            entities=entities,
            entity_text_embeddings=store,
            text_embedder=embedder,
            relationships=construct(Relationship, graph["relationships"]),
            text_units=construct(TextUnit, graph["text_units"]),
            community_reports=construct(CommunityReport, graph["community_reports"]),
            tokenizer=tokenizer,
        )
        aliases = {e["title"].lower(): e["title"] for e in graph["entities"]}
        seeds = list(
            dict.fromkeys(aliases[s.lower()] for s in seeds if isinstance(s, str) and s.lower() in aliases)
        )[:6]
        result = builder.build_context(
            query=query,
            max_context_tokens=budget,
            include_entity_names=seeds,
            exclude_entity_names=seeds,
            **CONTEXT_PARAMETERS,
        )
        text = result.context_chunks
        records = {k: json.loads(v.to_json(orient="records")) for k, v in result.context_records.items()}
        return {"context": text, "records": records}
