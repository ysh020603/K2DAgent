from __future__ import annotations

from SC2_Agent.naive.data_tools.action_cost import cost_for_action


def _cost(action: str):
    return cost_for_action(action)["cost"]


def test_townhall_morph_cost_is_incremental():
    assert _cost("UPGRADETOORBITAL_ORBITALCOMMAND")["minerals"] == 150
    assert _cost("UPGRADETOLAIR_LAIR")["minerals"] == 150
    assert _cost("UPGRADETOLAIR_LAIR")["gas"] == 100
    assert _cost("UPGRADETOHIVE_HIVE")["minerals"] == 200
    assert _cost("UPGRADETOHIVE_HIVE")["gas"] == 150


def test_zerg_worker_build_cost_excludes_consumed_drone():
    nest = _cost("ZERGBUILD_BANELINGNEST")
    assert nest["minerals"] == 100
    assert nest["gas"] == 50
    assert nest["supply"] == -1

    den = _cost("ZERGBUILD_HYDRALISKDEN")
    assert den["minerals"] == 100
    assert den["gas"] == 100


def test_unit_morph_cost_and_supply_are_deltas():
    ravager = _cost("MORPHTORAVAGER_RAVAGER")
    assert ravager["minerals"] == 25
    assert ravager["gas"] == 75
    assert ravager["supply"] == 1

    baneling = _cost("MORPHTOBANELING_BANELING")
    assert baneling["minerals"] == 25
    assert baneling["gas"] == 25
    assert baneling["supply"] == 0

    brood_lord = _cost("MORPHTOBROODLORD_BROODLORD")
    assert brood_lord["minerals"] == 150
    assert brood_lord["gas"] == 150
    assert brood_lord["supply"] == 2


def test_paired_and_multi_output_morph_costs():
    archon = _cost("MORPH_ARCHON")
    assert archon["minerals"] == 0
    assert archon["gas"] == 0
    assert archon["supply"] == 0

    zerglings = _cost("LARVATRAIN_ZERGLING")
    assert zerglings["minerals"] == 50
    assert zerglings["gas"] == 0
    assert zerglings["supply"] == 1
