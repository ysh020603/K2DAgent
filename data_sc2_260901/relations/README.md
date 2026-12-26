# Entity-Expanded Semantic Relations — 2026-09-01

`entity_expanded_relations.json` is the canonical concrete semantic relation
set synchronized with `data_base_sc2_260901.json`.

## Counts

- Concrete semantic relations: **4463**
- SubOntology endpoints: **0**

| Relation | Count | Endpoint types |
|---|---|---|
| counters | 2221 | Building -> Building<br>Building -> Unit<br>SubOntology -> Building<br>SubOntology -> Unit<br>Unit -> Building<br>Unit -> Unit |
| enables_morph | 20 | Building -> Building<br>Building -> Unit<br>Upgrade -> Building<br>Upgrade -> Unit |
| garrisons_in | 344 | Building -> Building<br>SubOntology -> Building<br>Unit -> Building<br>Unit -> Unit |
| grants_stat_bonus | 1353 | Upgrade -> Building<br>Upgrade -> Unit |
| synergizes_with | 531 | Building -> Building<br>Building -> Unit<br>Unit -> Building<br>Unit -> Unit |

## Record Structure

Each record contains typed Building, Unit, or Upgrade endpoints, list-valued
descriptions, derivation sources, and exact Markdown facts. Relations whose
legacy endpoint was typed as Unit but is now a Building receive a new stable
260901 `relation_id`; their old ID is retained as `legacy_relation_id`.

## Evidence Preservation

`fact_id`, Markdown document paths, heading paths, source line ranges, block
IDs, and evidence text are unchanged. The 116 Markdown files are byte-identical
to the parent 2026-07-01 release.

## Excluded Ability Semantics

This file never contained Ability endpoints. The main database additionally
removes `has_ability`, `action_result`, `ability_requires_unit`,
`ability_requires_upgrade`, and `unlocks_unit_ability`.
