"""Import supplied graph facts and exact source spans; never call an extractor."""

import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from .context import compact_entity_description


def normalized(value):
    return re.sub(r"[^a-z0-9]", "", value.lower())


def mention_pattern(name):
    words = re.findall(r"[A-Z]+(?=[A-Z][a-z]|$)|[A-Z]?[a-z]+|[0-9]+", name) or [name]
    return re.compile(
        r"(?<![A-Za-z0-9])" + r"[\s_-]*".join(re.escape(w) for w in words) + r"(?:s)?(?![A-Za-z0-9])", re.I
    )


def make_corpus(graph):
    titles = {e["title"]: e for e in graph["entities"]}
    aliases = {normalized(n): n for n in titles}
    mentions = {n: mention_pattern(n) for n in titles}
    relations = {r["id"]: r for r in graph["relationships"]}
    by_unit = defaultdict(list)
    for r in relations.values():
        for unit_id in r["text_unit_ids"]:
            by_unit[unit_id].append(r)
    rows = []
    for u in graph["text_units"]:
        owner = aliases.get(normalized(Path(u.get("source_path", "")).stem))
        # Membership inherited from an entire original page is not evidence that
        # every short span mentions every entity. Use its explicit title/mentions
        # and endpoints of the actual cited relation instead.
        names = [n for n in titles if mentions[n].search(u["text"])]
        linked = by_unit[u["id"]]
        for r in linked:
            names.extend([r["source"], r["target"]])
        if owner:
            names.insert(0, owner)
        names = list(dict.fromkeys(names))
        triples = list(dict.fromkeys((r["source"], r["relation_type"], r["target"]) for r in linked))
        header = f"Source: {u.get('source_path') or u['id']}"
        if owner:
            header += f"; Entity: {owner}"
        rows.append(
            {
                "id": u["id"],
                "text": header + "\n" + u["text"],
                "raw_text": u["text"],
                "entities": names,
                "triples": [list(t) for t in triples],
                "relationship_ids": [r["id"] for r in linked],
                "provenance": u["provenance"],
                "source_path": u.get("source_path"),
                "parent_id": u.get("parent_id"),
                "start_char": u.get("start_char"),
                "end_char": u.get("end_char"),
            }
        )
    for name, entity in sorted(titles.items()):
        card = graph["static_cards"].get(name)
        description = compact_entity_description(entity, card)
        rows.append(
            {
                "id": "entity-card:" + name,
                "text": f"Entity: {name}\n{description}",
                "raw_text": description,
                "entities": [name],
                "triples": [],
                "relationship_ids": [],
                "provenance": "shared_static_card" if card else "shared_entity_description",
                "source_path": card.get("ref", "entity:" + name) if card else "entity:" + name,
            }
        )
    # Identical passages have one official content hash; merge source provenance
    # and all supplied triples rather than silently overwriting a duplicate.
    grouped = {}
    for r in rows:
        if r["text"] not in grouped:
            grouped[r["text"]] = {**r, "source_ids": [r["id"]]}
        else:
            old = grouped[r["text"]]
            old["source_ids"].append(r["id"])
            old["entities"] = list(dict.fromkeys(old["entities"] + r["entities"]))
            old["triples"] = [list(t) for t in dict.fromkeys(tuple(t) for t in old["triples"] + r["triples"])]
            old["relationship_ids"] = list(dict.fromkeys(old["relationship_ids"] + r["relationship_ids"]))
    return list(grouped.values())


ENTITY_LOCAL_BUDGET_SHARE = 0.30
CONTEXT_FILL_TARGET = 0.95


def pack(ranked, graph, tokenizer, budget):
    if budget < 128:
        raise ValueError("Context budget is too small for source evidence")
    entities = {e["title"]: e for e in graph["entities"]}
    cards = graph["static_cards"]
    sources = []
    entity_rows = []
    entity_lines = []
    source_lines = []
    selected = set()

    @lru_cache(maxsize=4096)
    def count(s):
        return len(tokenizer.encode(s, add_special_tokens=False).ids)

    def render(es, ss):
        return ("Entities:\n" + "\n".join(es) + "\n\n" if es else "") + "Sources:\n" + "\n\n".join(ss)

    # Allocate entity properties only to entities in the included ranked source;
    # there is no query-seed override, role-based relation filter, or reranking.
    for r in ranked:
        source = f"[{r['id']}] {r['text']}"
        proposed = []
        for name in r["entities"]:
            if name in selected or name not in cards:
                continue
            line = name + ": " + compact_entity_description(entities[name], cards[name])
            if (
                count("Entities:\n" + "\n".join(entity_lines + [v[1] for v in proposed] + [line]))
                <= budget * ENTITY_LOCAL_BUDGET_SHARE
            ):
                proposed.append((name, line))
        es = entity_lines + [v[1] for v in proposed]
        if count(render(es, source_lines + [source])) > budget:
            # Try the source without extra properties; never add properties from
            # a source that was rejected by the actual token budget.
            proposed = []
            es = entity_lines
            if count(render(es, source_lines + [source])) > budget:
                continue
        source_lines.append(source)
        sources.append({k: r[k] for k in ["id", "provenance", "entities", "relationship_ids", "score"]})
        for name, line in proposed:
            selected.add(name)
            entity_lines.append(line)
            entity_rows.append({"entity": name, "description": line, "in_context": True})
        if count(render(entity_lines, source_lines)) >= budget * CONTEXT_FILL_TARGET:
            break
    context = render(entity_lines, source_lines)
    if not sources:
        raise ValueError("No whole source fits context budget")
    assert count(context) <= budget
    return {
        "context": context,
        "tokens": count(context),
        "records": {
            "entities": entity_rows,
            "sources": sources,
            "relationships": [
                {"id": rid} for rid in dict.fromkeys(x for r in sources for x in r["relationship_ids"])
            ],
        },
    }
