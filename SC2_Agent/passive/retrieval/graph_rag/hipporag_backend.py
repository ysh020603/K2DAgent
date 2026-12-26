"""HippoRAG 2 with supplied triples, passage links and upstream ranking."""

import copy
import os

import numpy as np
from hipporag import Chunk, HippoRAG
from hipporag.embedding_model.base import BaseEmbeddingModel
from hipporag.rerank import DSPyFilter
from hipporag.utils.config_utils import BaseConfig
from hipporag.utils.misc_utils import (
    NerRawOutput,
    TripleRawOutput,
    compute_mdhash_id,
    text_processing,
)

from .common import EMBED_MODEL, api, digest, embed, load, save
from .passages import make_corpus, pack

CONTEXT_PARAMETERS = {
    "linking_top_k": 5,
    "retrieval_top_k": 200,
    "damping": 0.5,
    "passage_node_weight": 0.05,
    "synonymy_edge_sim_threshold": 0.8,
    "is_directed_graph": False,
}


class RestEmbedding(BaseEmbeddingModel):
    query_instruction_mode = "distinct"

    def __init__(self, config):
        super().__init__(config)
        self.embedding_dim = 4096

    def batch_encode(self, texts, **kwargs):
        if isinstance(texts, str):
            texts = [texts]
        instruction = kwargs.get("instruction", "")
        values = [f"Instruct: {instruction}\nQuery: {s}" if instruction else s for s in texts]
        if not values:
            return np.empty((0, 4096), dtype=np.float32)
        arr = np.concatenate([embed(values[i : i + 16]) for i in range(0, len(values), 16)])
        return self._normalize_embeddings(arr, kwargs.get("norm", True))


class FilterLLM:
    def __init__(self, config, model=None):
        self.global_config = config
        self.llm_name = model or config.llm_name
        self.model = model
        self.failed = False

    def infer(self, messages, **kwargs):
        if not self.model:
            raise RuntimeError("Indexing must not call an extractor")
        # The official reranker can swallow a transport error. Surface it to the caller.
        self.failed = True
        res = api(
            "FILTER",
            {
                "model": self.model,
                "messages": messages,
                "temperature": 0,
                "max_tokens": kwargs.get("max_new_tokens", 512),
                "chat_template_kwargs": {"enable_thinking": False},
            },
        )
        choice = res["choices"][0]
        msg = choice["message"]
        if msg.get("reasoning_content") or msg.get("reasoning"):
            raise ValueError("Unexpected reasoning in no-thinking filter")
        self.failed = False
        return (
            msg.get("content") or "",
            {"usage": res.get("usage", {}), "finish_reason": choice.get("finish_reason")},
            False,
        )


class SuppliedOpenIE:
    def __init__(self, corpus):
        self.by_text = {r["text"]: r for r in corpus}
        self.calls = 0

    def batch_openie(self, chunks):
        ner = {}
        triples = {}
        for key, r in chunks.items():
            doc = self.by_text[r["content"]]
            ner[key] = NerRawOutput(
                key, "", list(doc["entities"]), {"source": "supplied_graph", "llm_calls": 0}
            )
            triples[key] = TripleRawOutput(
                key, "", copy.deepcopy(doc["triples"]), {"source": "supplied_graph", "llm_calls": 0}
            )
        return ner, triples


class SuppliedGraphHippoRAG(HippoRAG):
    """Retain supplied mention-only / isolated entities when connecting passages."""

    def add_passage_edges(self, chunk_ids, chunk_triple_entities):
        extra_by_text = getattr(self, "supplied_entities_by_text", {})
        all_entities = []
        updated = []
        for cid, existing in zip(chunk_ids, chunk_triple_entities, strict=True):
            raw = self.chunk_embedding_store.get_row(cid)["content"]
            names = list(
                dict.fromkeys(list(existing) + [text_processing(s) for s in extra_by_text.get(raw, [])])
            )
            updated.append(names)
            all_entities.extend(names)
            for name in names:
                eid = compute_mdhash_id(name, prefix="entity-")
                self.ent_node_to_chunk_ids.setdefault(eid, set()).add(cid)
        self.entity_embedding_store.insert_strings(sorted(set(all_entities)))
        return super().add_passage_edges(chunk_ids, updated)

    def prepare_retrieval_objects(self):
        super().prepare_retrieval_objects()
        for cid in self.passage_node_keys:
            raw = self.chunk_embedding_store.get_row(cid)["content"]
            for name in self.supplied_entities_by_text.get(raw, []):
                eid = compute_mdhash_id(text_processing(name), prefix="entity-")
                if eid in self.node_name_to_vertex_idx:
                    self.ent_node_to_chunk_ids.setdefault(eid, set()).add(cid)


def load_engine(folder):
    corpus = load(folder / "corpus.json")
    config = BaseConfig(
        save_dir=str(folder / "official"),
        llm_name="SC2-supplied-graph",
        embedding_model_name=EMBED_MODEL,
        embedding_provider="openai",
        embedding_base_url=os.environ["K2D_EMBED_BASE_URL"],
        embedding_batch_size=16,
        embedding_max_seq_len=4096,
        embedding_model_dtype="bfloat16",
        **CONTEXT_PARAMETERS,
    )
    engine = SuppliedGraphHippoRAG(
        global_config=config,
        extraction_llm=FilterLLM(config),
        embedding_model=RestEmbedding(config),
        index_identity="sc2-supplied-v1:" + digest(folder / "corpus.json"),
    )
    engine.openie = SuppliedOpenIE(corpus)
    engine.supplied_entities_by_text = {r["text"]: r["entities"] for r in corpus}
    return engine, corpus


def build(folder, data, tok):
    np.random.seed(20261121)
    rows = make_corpus(data)
    if {rid for r in rows for rid in r["relationship_ids"]} != {r["id"] for r in data["relationships"]}:
        raise ValueError("A supplied relation lost its source")
    save(folder / "corpus.json", rows)
    save(folder / "graph.json", {k: data[k] for k in ("entities", "static_cards")})
    engine, corpus = load_engine(folder)
    docs = [
        Chunk(
            content=r["text"],
            source_id=r["id"],
            metadata={
                k: r[k]
                for k in ["id", "source_ids", "entities", "relationship_ids", "provenance", "source_path"]
            },
        )
        for r in corpus
    ]
    engine.index(docs)
    engine.prepare_retrieval_objects()


class Search:
    def __init__(self, folder, tokenizer):
        self.model = os.environ["K2D_FILTER_MODEL"]
        self.base, corpus = load_engine(folder)
        self.base.prepare_retrieval_objects()
        for name in ["entity_embeddings", "fact_embeddings", "passage_embeddings"]:
            getattr(self.base, name).setflags(write=False)
        self.by_text = {r["text"]: r for r in corpus}
        self.graph = load(folder / "graph.json")
        self.tokenizer = tokenizer

    def retrieve(self, query, seeds, budget):
        # Use upstream fact selection and PPR. Unlike GraphRAG, no explicit seeds.
        engine = copy.copy(self.base)
        engine.graph = self.base.graph.copy()
        engine.global_config = copy.deepcopy(self.base.global_config)
        engine.query_to_embedding = {"triple": {}, "passage": {}}
        engine.embedding_model = RestEmbedding(engine.global_config)
        engine.extraction_llm = FilterLLM(engine.global_config, self.model)
        engine.rerank_filter = DSPyFilter(engine)
        engine.ppr_time = engine.rerank_time = engine.all_retrieval_time = 0
        result = engine.retrieve([query], num_to_retrieve=CONTEXT_PARAMETERS["retrieval_top_k"])[0]
        if engine.extraction_llm.failed:
            raise RuntimeError("HippoRAG filter request failed")
        ranked = [
            {**self.by_text[t], "score": float(score)}
            for t, score in zip(result.docs, result.doc_scores, strict=True)
        ]
        return pack(ranked, self.graph, self.tokenizer, budget)
