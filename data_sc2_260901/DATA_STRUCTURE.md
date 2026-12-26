# StarCraft II Structured Data Graph — 2026-09-01 Data Structure

This document describes `data_base_sc2_260901.json`, derived from the immutable
2026-07-01 release. The Ability ontology and all ability-specific references
have been removed. The former Unit collection is split using its authoritative
`is_structure` value. Structured construction, production, morph, and research
times are normalized to Faster in-game seconds, and static weapon `cooldown`
properties are removed.

## 1. Release Layout

```text
data_sc2_260901/
├── data_base_sc2_260901.json
├── DATA_STRUCTURE.md
├── SUB_ONTOLOGY.md
├── BUILD_MANIFEST.json
├── markdown/{Terran,Protoss,Zerg}/*.md
└── relations/
    ├── entity_expanded_relations.json
    └── README.md
```

The Markdown evidence corpus is byte-identical to the parent release.

## 2. Core Entity Ontologies

The release has three core entity ontologies. `SubOntology` is an auxiliary
classification layer and is not a fourth core game-entity ontology.

| Collection | Count |
|---|---|
| Building | 81 |
| Unit | 123 |
| Upgrade | 124 |

The split is exact: 81 records have `is_structure=true`, 123 records have
`is_structure=false`, and together they are the original 204 Unit records.

## 3. Collection Fields

| Collection | Count | Fields present in the collection |
|---|---|---|
| Building | 81 | `accepts_addon`, `armor`, `attack_type`, `attributes`, `cargo_capacity`, `description`, `detection_range`, `dimension_a_classes`, `entity_type`, `gas`, `is_addon`, `is_flying`, `is_structure`, `is_townhall`, `is_worker`, `max_energy`, `max_health`, `max_shield`, `minerals`, `name`, `needs_creep`, `needs_geyser`, `needs_power`, `normal_mode_name`, `power_radius`, `race`, `radius`, `relations`, `sight`, `size`, `speed`, `speed_creep_mul`, `start_energy`, `supply`, `tech_alias_names`, `tech_chain`, `time`, `unit_alias_name`, `weapons` |
| Unit | 123 | `accepts_addon`, `armor`, `attack_type`, `attributes`, `cargo_capacity`, `cargo_size`, `description`, `detection_range`, `dimension_a_classes`, `entity_type`, `gas`, `is_addon`, `is_flying`, `is_structure`, `is_townhall`, `is_worker`, `max_energy`, `max_health`, `max_shield`, `minerals`, `name`, `needs_creep`, `needs_geyser`, `needs_power`, `normal_mode_name`, `power_radius`, `race`, `radius`, `relations`, `sight`, `size`, `speed`, `speed_creep_mul`, `start_energy`, `supply`, `tech_alias_names`, `tech_chain`, `time`, `unit_alias_name`, `weapons` |
| Upgrade | 124 | `cost`, `description`, `entity_type`, `name`, `relations`, `tech_chain` |
| SubOntology | 109 | `building_members`, `description`, `entity_type`, `entity_types`, `legacy_parents`, `level`, `member_counts`, `members`, `name`, `parents`, `relations`, `unit_members` |

### 3.1 Time and Weapon Normalization

- `Building.time` and `Unit.time` are whole Faster in-game seconds, converted
  from source GameLoops with `round(time / 22.4)`.
- `Upgrade.cost.time` is a whole Faster in-game second value, converted with
  the same nearest-second rounding rule.
- These structured values are simulation time, not wall-clock/API latency.
- Every `weapons[]` object has had its static `cooldown` property removed. The
  remaining weapon fields are unchanged.
- Natural-language durations in descriptions, evidence, and Markdown are left
  verbatim. They may describe explicit seconds, historical patches, or older
  balance versions and are not normalized structured fields.

`abilities` is absent from every Building and Unit. Human-readable `tech_chain`
paths are retained, but parenthesized raw action identifiers are removed.

## 4. Unified Relation Object

Every relation remains an embedded outgoing edge under its subject node:

```json
{
  "relation_id": "stable SHA-256",
  "legacy_relation_id": "present when endpoint typing changed",
  "subject_name": "Barracks",
  "subject_type": "Building",
  "relation": "produces",
  "object_name": "Marine",
  "object_type": "Unit",
  "description": ["..."],
  "source": [{"kind": "structured_data_inference"}],
  "fact": []
}
```

Relations whose endpoint type changed from the legacy mixed `Unit` collection
receive a deterministic 260901 relation ID. The old ID is retained as
`legacy_relation_id`. Fact IDs and evidence documents are unchanged.

## 5. Relation Inventory

The release stores **4852** relation objects.

| Relation | Count | Endpoint types |
|---|---|---|
| counters | 2221 | Building -> Building<br>Building -> Unit<br>SubOntology -> Building<br>SubOntology -> Unit<br>Unit -> Building<br>Unit -> Unit |
| enables_morph | 20 | Building -> Building<br>Building -> Unit<br>Upgrade -> Building<br>Upgrade -> Unit |
| garrisons_in | 344 | Building -> Building<br>SubOntology -> Building<br>Unit -> Building<br>Unit -> Unit |
| grants_stat_bonus | 1353 | Upgrade -> Building<br>Upgrade -> Unit |
| morphs_into | 123 | Building -> Building<br>Unit -> Building<br>Unit -> Unit |
| produces | 108 | Building -> Building<br>Building -> Unit<br>Unit -> Building<br>Unit -> Unit |
| researches | 105 | Building -> Upgrade |
| spawns | 47 | Building -> Building<br>Building -> Unit<br>Unit -> Building<br>Unit -> Unit |
| synergizes_with | 531 | Building -> Building<br>Building -> Unit<br>Unit -> Building<br>Unit -> Unit |

Removed relation types are `has_ability`, `action_result`,
`ability_requires_unit`, `ability_requires_upgrade`, and
`unlocks_unit_ability`.

## 6. Semantic Relation File

`relations/entity_expanded_relations.json` contains the **4463**
concrete semantic relations for `counters`, `enables_morph`, `garrisons_in`,
`grants_stat_bonus`, and `synergizes_with`. Its endpoint types and relation IDs
are synchronized with the main database. No SubOntology is an endpoint in that
file.

## 7. SubOntology Layer

The 109 retained classes now expose `unit_members`, `building_members`,
`entity_types`, and typed `member_counts` in addition to the compatibility
`members` list. There are 57 Unit-only classes, 15 Building-only classes, and
37 mixed classes. See `SUB_ONTOLOGY.md`.

## 8. Evidence

Semantic facts retain release-relative Markdown paths, heading paths, one-based
line ranges, block IDs, and exact evidence text. The 116 source Markdown files
were not rewritten, so their checksums and evidence addressing remain stable.

## 9. Invariants

1. Ability is not a top-level collection or a relation endpoint.
2. No Building or Unit has an `abilities` field.
3. Building and Unit are disjoint and together contain all 204 legacy records.
4. Every relation endpoint resolves to Building, Unit, Upgrade, or SubOntology.
5. Relation signatures and relation IDs are unique in the main database.
6. The concrete semantic relation file exactly matches the corresponding main-database edges.
7. Every SubOntology member resolves to exactly one Building or Unit.
8. GroundUnits and AirUnits remain a disjoint, complete partition of all 204 records.
9. Markdown evidence files are byte-identical to the parent release.
