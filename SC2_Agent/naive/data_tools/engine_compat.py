"""Reviewed macro compatibility profile for the experiment's SC2 4.10 engine.

GameData contains legacy/unused entries too. These overrides were checked
against actual producer abilities, not inferred from creation/research IDs.
Keep the source graph intact; adapt its execution view in memory.
"""
from __future__ import annotations

PROFILE = "sc2-4.10.0-75689-compat-v1"
BASE_BUILD = 75689
ABILITY_OVERRIDES = {
    "MORPHTOBANELING_BANELING": 80,
    "FUSIONCORERESEARCH_RESEARCHBALLISTICRANGE": 805,
}
UNSUPPORTED_UPGRADES = frozenset({
    "TempestGroundAttackUpgrade", "VoidRaySpeedUpgrade",
    "InterferenceMatrix", "MedivacCaduceusReactor",
    "Frenzy", "LurkerRange",
})
UNSUPPORTED_ACTIONS = frozenset({
    "FLEETBEACONRESEARCH_TEMPESTRESEARCHGROUNDATTACKUPGRADE",
    "FLEETBEACONRESEARCH_RESEARCHVOIDRAYSPEEDUPGRADE",
    "STARPORTTECHLABRESEARCH_RESEARCHRAVENINTERFERENCEMATRIX",
    "FUSIONCORERESEARCH_RESEARCHMEDIVACENERGYUPGRADE",
    "HYDRALISKDENRESEARCH_RESEARCHFRENZY",
    "LURKERDENRESEARCH_RESEARCHLURKERRANGE",
})


def apply_execution_graph(data):
    """Use the real Advanced Ballistics producer, retaining Fusion Core tech.

    The action/entity's stable canonical names remain valid in saved decisions.
    Only the executor moves: 4.10 researches this at an attached Starport lab.
    """
    action = "FUSIONCORERESEARCH_RESEARCHBALLISTICRANGE"
    units = {row["name"]: row for row in data.get("Unit", [])}
    source, target = units["FusionCore"], units["StarportTechLab"]
    source["abilities"] = [r for r in source["abilities"] if r.get("ability_name") != action]
    if not any(r.get("ability_name") == action for r in target["abilities"]):
        target["abilities"].append({"ability_name": action})
    for relation in list(source.get("relations", [])):
        if ((relation.get("relation") == "has_ability" and relation.get("object_name") == action)
                or (relation.get("relation") == "researches" and relation.get("object_name") == "LiberatorAGRangeUpgrade")):
            source["relations"].remove(relation)
            moved = dict(relation, subject_name="StarportTechLab")
            moved["description"] = moved.get("description", "").replace("FusionCore", "StarportTechLab")
            if moved not in target.setdefault("relations", []):
                target["relations"].append(moved)
    return data


def validate_engine(ai):
    """Fail before decisions when a different engine needs its own audit."""
    from sc2.ids.unit_typeid import UnitTypeId
    from sc2.ids.upgrade_id import UpgradeId
    if ai.base_build != BASE_BUILD:
        raise RuntimeError(f"{PROFILE} requires SC2 base build {BASE_BUILD}; got {ai.base_build}")
    data = ai.game_data
    baneling = data.units[UnitTypeId.BANELING.value].creation_ability
    ballistics = data.upgrades[UpgradeId.LIBERATORAGRANGEUPGRADE.value].research_ability
    if baneling.exact_id.value != 80 or ballistics.exact_id.value != 805:
        raise RuntimeError("Engine ability fingerprint differs from the validated 4.10 profile")
    return dict(profile=PROFILE, base_build=ai.base_build,
                ability_overrides=ABILITY_OVERRIDES,
                unsupported_upgrades=sorted(UNSUPPORTED_UPGRADES),
                advanced_ballistics_producer="StarportTechLab",
                advanced_ballistics_required_tech="FusionCore",
                archon_command_mode="one_command_two_unit_tags",
                warp_checks="charges, footprint, engine action result")
