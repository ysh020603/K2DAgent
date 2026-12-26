"""Split evidence without breaking its links to the supplied graph."""

import copy
import re

from .common import CHUNK_TOKENS, ROOT, load
from .context import split_exact_text


def normalized_with_offsets(text):
    chars = []
    positions = []
    for m in re.finditer(r"\s+|\S", text):
        chars.append(" " if m.group().isspace() else m.group())
        positions.append((m.start(), m.end()))
    return "".join(chars), positions


def split_sources(data, tokenizers):
    children = {}
    new_units = []
    database = load(ROOT / "data_sc2_260901/data_base_sc2_260901.json")
    quotes = {
        r["relation_id"]: [f["evidence_text"] for f in r.get("fact", [])]
        for rows in database.values()
        for e in rows
        for r in e.get("relations", [])
    }
    for parent in data["text_units"]:
        parts = split_exact_text(parent["text"], tokenizers, CHUNK_TOKENS)
        assert "".join(text for _, _, text in parts) == parent["text"]
        normalized, offsets = normalized_with_offsets(parent["text"])
        spans = {}
        for rid in parent["relationship_ids"]:
            matches = []
            for quote in quotes.get(rid, []):
                needle = " ".join(quote.split())
                pos = normalized.find(needle)
                if needle and pos >= 0:
                    matches.append((offsets[pos][0], offsets[pos + len(needle) - 1][1]))
            spans[rid] = matches
        children[parent["id"]] = []
        for index, (start, end, text) in enumerate(parts):
            row = copy.deepcopy(parent)
            row.update(
                id=parent["id"] + ":part:" + str(index),
                short_id=str(len(new_units)),
                text=text,
                parent_id=parent["id"],
                start_char=start,
                end_char=end,
                n_tokens=max(len(t.encode(text, add_special_tokens=False).ids) for t in tokenizers),
            )
            row["relationship_ids"] = [
                rid
                for rid in parent["relationship_ids"]
                if not spans[rid] or any(a < end and b > start for a, b in spans[rid])
            ]
            row["inherited_relation_ids"] = [rid for rid in row["relationship_ids"] if not spans[rid]]
            assert row["n_tokens"] <= CHUNK_TOKENS
            new_units.append(row)
            children[parent["id"]].append(row["id"])
    by_id = {row["id"]: row for row in new_units}
    for collection in ["entities", "relationships"]:
        for row in data[collection]:
            row["text_unit_ids"] = list(
                dict.fromkeys(
                    child
                    for parent in row["text_unit_ids"]
                    for child in children[parent]
                    if collection == "entities" or row["id"] in by_id[child]["relationship_ids"]
                )
            )
    data["text_units"] = new_units
