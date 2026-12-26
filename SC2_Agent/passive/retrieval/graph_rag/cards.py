"""Deterministic, observation-independent attributes from the release catalog."""

from copy import deepcopy

from SC2_Agent.naive.data_tools import (
    action_candidates_for_entity,
    check_action_prerequisites,
    race_upgrade_names,
)
from SC2_Agent.naive.data_tools.check_action_prereqs import _entity_closure

from ...knowledge import KBProvider


class StaticCards:
    def __init__(self):
        self.kb = KBProvider()
        self.store = self.kb.store
        self.equivalents = {}
        self.cache = {}

    def get(self, name):
        if name not in self.cache:
            race = self.store.race(name)
            races = ("terran", "protoss", "zerg")
            if race not in races and self.store.entity_types.get(name) == "Upgrade":
                race = next((r for r in races if name in race_upgrade_names(r)), None)
            self.cache[name] = self._build(name, race) if race in races else None
        return deepcopy(self.cache[name])

    def _build(self, name, race):
        self.kb.bind({"own_race": race})
        card = self.kb.card(name)
        item = {
            key: card.get(key)
            for key in (
                "name",
                "ref",
                "kind",
                "cost",
                "population",
                "requirements_known",
                "is_worker",
                "is_townhall",
            )
        }
        item.update(requirements=[], counter_relations=[])
        templates = self.kb.commands.templates(name, race)
        item["requirements_known"] = bool(templates)
        if not templates:
            return item
        # Resolve the selected command with the same engine profile as the executor.
        command = min(templates, key=lambda t: (t["creation_cost"], t["command"]))["command"]
        report = check_action_prerequisites([], [command])["ordered_reports"][0]
        for raw in report.get("requirements", []):
            choices = list(raw.get("accepted_alternatives") or [raw["entity_name"]])
            key = race, tuple(sorted(choices))
            if key not in self.equivalents:
                extra = [
                    n
                    for n in self.store.entities
                    if self.store.race(n) == race and set(choices).intersection(_entity_closure({n}))
                ]
                self.equivalents[key] = list(dict.fromkeys(choices + sorted(extra)))
            choices = self.equivalents[key]
            producible = [n for n in choices if action_candidates_for_entity(race, n)]
            preferred = raw["entity_name"] if raw["entity_name"] in producible else (producible or choices)[0]
            item["requirements"].append(dict(entity=preferred, any_of=choices, condition_kind="technology"))
        producers = report.get("accepted_executors") or []
        if producers:
            preferred = next((n for n in producers if action_candidates_for_entity(race, n)), producers[0])
            item["requirements"].append(dict(entity=preferred, any_of=producers, condition_kind="producer"))
        return item
