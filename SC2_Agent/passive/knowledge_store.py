"""Read-only indexes over the SC2 4.10 knowledge snapshot."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from SC2_Agent.naive.knowledge_tools import (
    action_candidates_for_entity,
    check_action_prerequisites,
    cost_for_action,
)


def normalize_name(value: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value or "").lower())


class KnowledgeStore:
    def __init__(self, database_path: Optional[str] = None) -> None:
        project_root = Path(__file__).resolve().parents[2]
        self.database_path = Path(database_path) if database_path else (
            project_root / "data_sc2_260901" / "data_base_sc2_260901.json"
        )
        with self.database_path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
        self.entities: Dict[str, Dict[str, Any]] = {}
        self.entity_types: Dict[str, str] = {}
        self.normalized: Dict[str, str] = {}
        self.sub_members: Dict[str, set[str]] = {}
        self.relations: List[Dict[str, Any]] = []
        for entity_type in ("Building", "Unit", "Upgrade"):
            for raw in payload.get(entity_type, []):
                entity = dict(raw)
                name = str(entity.get("name") or "")
                if not name:
                    continue
                self.entities[name] = entity
                self.entity_types[name] = entity_type
                self.normalized.setdefault(normalize_name(name), name)
                for relation in entity.get("relations") or []:
                    if isinstance(relation, dict):
                        self.relations.append(relation)
        for raw in payload.get("SubOntology", []):
            name = str(raw.get("name") or "")
            if not name:
                continue
            self.sub_members[name] = {
                str(item) for item in (raw.get("members") or []) if str(item)
            }
            self.normalized.setdefault(normalize_name(name), name)
            for relation in raw.get("relations") or []:
                if isinstance(relation, dict):
                    self.relations.append(relation)

    def resolve(self, value: Any) -> Optional[str]:
        text = str(value or "").strip()
        if text in self.entities or text in self.sub_members:
            return text
        return self.normalized.get(normalize_name(text))

    def resolve_counts(self, counts: Dict[str, Any]) -> Dict[str, int]:
        result: Dict[str, int] = {}
        for raw_name, raw_count in (counts or {}).items():
            name = self.resolve(raw_name)
            if not name:
                continue
            try:
                count = int(raw_count)
            except (TypeError, ValueError):
                continue
            if count > 0:
                result[name] = result.get(name, 0) + count
        return result

    def entity(self, value: Any) -> Optional[Dict[str, Any]]:
        name = self.resolve(value)
        return self.entities.get(name or "")

    def race(self, value: Any) -> str:
        entity = self.entity(value) or {}
        return str(entity.get("race") or "").lower()

    def build_time_seconds(self, value: Any) -> float:
        entity = self.entity(value) or {}
        raw = entity.get("time")
        if raw is None and isinstance(entity.get("cost"), dict):
            raw = entity["cost"].get("time")
        try:
            seconds = float(raw or 0.0)
        except (TypeError, ValueError):
            return 0.0
        # The current snapshot normally stores seconds. Retain compatibility
        # with older loop-based exports if an implausibly large value appears.
        return seconds / 22.4 if seconds > 600 else seconds

    def entity_cost(self, value: Any) -> Dict[str, int]:
        """Raw result-entity cost from the KB (may be cumulative for morphs)."""
        entity = self.entity(value) or {}
        source = entity.get("cost") if isinstance(entity.get("cost"), dict) else entity
        result: Dict[str, int] = {}
        for key in ("minerals", "gas", "supply"):
            try:
                result[key] = int(float(source.get(key, entity.get(key, 0)) or 0))
            except (TypeError, ValueError):
                result[key] = 0
        return result

    def cost(self, value: Any) -> Dict[str, Any]:
        """Direct command cost used by the scheduler and macro planner."""
        name = self.resolve(value)
        race = self.race(name or "")
        candidates = action_candidates_for_entity(race, name or "") if race else []
        costs: List[Dict[str, Any]] = []
        for candidate in candidates:
            cost = cost_for_action(candidate.ability_name).get("cost") or {}
            if cost:
                costs.append(cost)
        if not costs:
            return self.entity_cost(name or value)
        # Mode-only alternatives such as LAND_ORBITALCOMMAND can cost zero.
        # For planning a missing canonical entity, retain the creation command.
        selected = max(
            costs,
            key=lambda item: (
                float(item.get("minerals", 0) or 0)
                + float(item.get("gas", 0) or 0),
                float(item.get("supply", 0) or 0),
            ),
        )
        result: Dict[str, Any] = {}
        for key in ("minerals", "gas", "supply"):
            number = float(selected.get(key, 0) or 0)
            result[key] = int(number) if number.is_integer() else number
        if selected.get("consumed_entity"):
            result["consumed_entity"] = str(selected["consumed_entity"])
        return result

    def action_report(self, value: Any, available: Iterable[str]) -> Dict[str, Any]:
        """Return direct prerequisites/executors for the best live action candidate."""
        name = self.resolve(value)
        race = self.race(name or "")
        candidates = action_candidates_for_entity(race, name or "") if race else []
        available_names = [self.resolve(item) or str(item) for item in available]
        reports: List[Tuple[Tuple[int, int, int, str], Dict[str, Any]]] = []
        for candidate in candidates:
            checked = check_action_prerequisites(
                available_names, [candidate.ability_name]
            )
            rows = checked.get("ordered_reports") or []
            if not rows:
                continue
            report = dict(rows[0])
            missing_requirements = [
                str(item.get("entity_name") or "")
                for item in report.get("missing_requirements") or []
                if str(item.get("entity_name") or "")
            ]
            missing_requirement_groups = [
                {
                    "entity_name": str(item.get("entity_name") or ""),
                    "accepted_alternatives": [
                        str(alternative)
                        for alternative in item.get("accepted_alternatives") or []
                        if str(alternative)
                    ],
                }
                for item in report.get("missing_requirements") or []
                if str(item.get("entity_name") or "")
            ]
            missing_executor_groups = [
                [
                    str(executor)
                    for executor in item.get("accepted_executors") or []
                    if str(executor)
                ]
                for item in report.get("missing_executors") or []
                if item.get("accepted_executors")
            ]
            missing_executors = [
                executor
                for group in missing_executor_groups
                for executor in group
            ]
            report.update(
                {
                    "entity_name": name,
                    "ability_name": candidate.ability_name,
                    "execution_mode": candidate.execution_mode,
                    "direct_missing_requirements": list(dict.fromkeys(missing_requirements)),
                    "direct_missing_executors": list(dict.fromkeys(missing_executors)),
                    "direct_missing_requirement_groups": missing_requirement_groups,
                    "direct_missing_executor_groups": missing_executor_groups,
                    "candidate_executors": list(candidate.executors),
                }
            )
            score = (
                len(missing_requirements) + len(missing_executor_groups),
                0 if report.get("available") else 1,
                0 if candidate.execution_mode not in {"morph", "paired_morph"} else 1,
                candidate.ability_name,
            )
            reports.append((score, report))
        if not reports:
            return {
                "entity_name": name or str(value),
                "known": False,
                "available": False,
                "direct_missing_requirements": [],
                "direct_missing_executors": [],
                "direct_missing_requirement_groups": [],
                "direct_missing_executor_groups": [],
                "candidate_executors": [],
            }
        return min(reports, key=lambda row: row[0])[1]

    def tech_paths(self, value: Any) -> List[List[str]]:
        entity = self.entity(value) or {}
        target = self.resolve(value)
        paths: List[List[str]] = []
        for chain in entity.get("tech_chain") or []:
            text = str(chain)
            # A chain may contain several prerequisite branches joined by '+'.
            # Treat them as one BO requirement. The old implementation kept
            # only the first bracket, which made Ravager appear available from
            # Hatchery and Hydralisk from Burrow.
            groups = re.findall(r"\[([^\]]+)\]", text)
            bodies = groups or [text]
            raw_tokens = [
                token
                for body in bodies
                for token in re.findall(r"[A-Za-z][A-Za-z0-9]*", body)
            ]
            # Reject morph/borrow/unborrow cycles that already require the
            # target itself as an input. They are not production tech paths.
            if any(self.resolve(token) == target for token in raw_tokens):
                continue
            resolved: List[str] = []
            for token in raw_tokens:
                name = self.resolve(token)
                if name == "TechLab" and resolved:
                    producer = resolved[-1]
                    name = {
                        "Barracks": self.resolve("BarracksTechLab"),
                        "Factory": self.resolve("FactoryTechLab"),
                        "Starport": self.resolve("StarportTechLab"),
                    }.get(producer, name)
                if name and name != target and name not in resolved:
                    resolved.append(name)
            if resolved and resolved not in paths:
                paths.append(resolved)
        return paths

    def weapon_layers(self, value: Any) -> List[str]:
        entity = self.entity(value) or {}
        layers = []
        for weapon in entity.get("weapons") or []:
            layer = str((weapon or {}).get("target_type") or "").lower()
            if layer and layer not in layers:
                layers.append(layer)
        return layers

    def attributes(self, value: Any) -> List[str]:
        return [str(item) for item in (self.entity(value) or {}).get("attributes", [])]

    def is_flying(self, value: Any) -> bool:
        return bool((self.entity(value) or {}).get("is_flying"))

    def combat_units(self, race: str, allowed: Iterable[str]) -> List[str]:
        result = []
        for raw in allowed:
            name = self.resolve(raw)
            entity = self.entities.get(name or "")
            if not entity or self.entity_types.get(name or "") != "Unit":
                continue
            if str(entity.get("race") or "").lower() != race:
                continue
            if entity.get("is_worker") or entity.get("is_structure"):
                continue
            if not entity.get("weapons"):
                continue
            result.append(name)
        return sorted(set(result))

    def relation_score(self, subject: str, target: str) -> Tuple[float, List[str]]:
        """Return cautious counter evidence score; expanded classes are weaker."""
        subject_name = self.resolve(subject)
        target_name = self.resolve(target)
        if not subject_name or not target_name:
            return 0.0, []
        score = 0.0
        refs: List[str] = []
        for relation in self.relations:
            relation_name = str(relation.get("relation") or "").lower()
            if "counter" not in relation_name:
                continue
            raw_subject = self.resolve(relation.get("subject_name"))
            raw_object = self.resolve(relation.get("object_name"))
            subject_match = raw_subject == subject_name
            object_match = raw_object == target_name
            expanded = False
            if raw_subject in self.sub_members and subject_name in self.sub_members[raw_subject]:
                subject_match = True
                expanded = True
            if raw_object in self.sub_members and target_name in self.sub_members[raw_object]:
                object_match = True
                expanded = True
            if subject_match and object_match:
                score += 0.45 if expanded else 1.0
                relation_id = str(relation.get("relation_id") or "")[:12]
                if relation_id:
                    refs.append("rel:" + relation_id)
        return min(score, 3.0), refs[:4]

    def compact_entity(self, value: Any) -> Dict[str, Any]:
        name = self.resolve(value)
        entity = self.entities.get(name or "")
        if not entity:
            return {"name": str(value), "found": False}
        return {
            "name": name,
            "type": self.entity_types.get(name),
            "race": entity.get("race"),
            "cost": self.cost(name),
            "raw_result_entity_cost": self.entity_cost(name),
            "time_seconds": round(self.build_time_seconds(name), 1),
            "attributes": self.attributes(name),
            "attack_layers": self.weapon_layers(name),
            "is_flying": self.is_flying(name),
            "tech_paths": self.tech_paths(name)[:2],
            "evidence_ref": f"entity:{self.entity_types.get(name)}:{name}",
        }
