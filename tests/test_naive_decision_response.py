from __future__ import annotations

from SC2_Agent.naive.decision_agent import (
    MIN_ORDERED_NAMES,
    parse_decision_response,
)


def test_decision_parser_keeps_normal_json_unchanged():
    decision = parse_decision_response(
        '{"reason":"ready","ordered_names":['
        + ",".join(['"Marine"'] * MIN_ORDERED_NAMES)
        + "]}"
    )
    assert decision is not None
    assert decision.ordered_names == ["Marine"] * MIN_ORDERED_NAMES
    assert decision.response_repaired is False
    assert decision.names_truncated is False


def test_decision_parser_repairs_token_cutoff_without_quantity_rejection():
    response = (
        '{"reason":"spend bank","ordered_names":['
        + ",".join(['"Marine"'] * 200)
        + ','
    )
    decision = parse_decision_response(response)
    assert decision is not None
    assert decision.ordered_names == ["Marine"] * 200
    assert decision.response_repaired is True
    assert decision.names_truncated is False


def test_decision_parser_repairs_missing_outer_closer():
    decision = parse_decision_response(
        '{"reason":"ready","ordered_names":['
        + ",".join(['"Marine"'] * MIN_ORDERED_NAMES)
        + "]"
    )
    assert decision is not None
    assert decision.ordered_names == ["Marine"] * MIN_ORDERED_NAMES
    assert decision.response_repaired is True


def test_decision_parser_drops_only_eof_repaired_empty_tail_item():
    decision = parse_decision_response(
        '{"reason":"ready","ordered_names":['
        + ",".join(['"SupplyDepot"'] * MIN_ORDERED_NAMES)
        + ',"'
    )
    assert decision is not None
    assert decision.ordered_names == ["SupplyDepot"] * MIN_ORDERED_NAMES
    assert decision.response_repaired is True


def test_decision_parser_rejects_empty_item_in_complete_json():
    decision = parse_decision_response(
        '{"reason":"ready","ordered_names":["SupplyDepot",""]}'
    )
    assert decision is None


def test_decision_parser_does_not_invent_missing_queue_after_reason_cutoff():
    decision = parse_decision_response(
        '{"reason":"The service stopped before returning the required queue'
    )
    assert decision is None


def test_decision_parser_accepts_executable_order_below_twenty():
    decision = parse_decision_response(
        '{"reason":"too short","ordered_names":'
        + str(["Marine"] * (MIN_ORDERED_NAMES - 1)).replace("'", '"')
        + "}"
    )
    assert decision is not None
    assert decision.ordered_names == ["Marine"] * (MIN_ORDERED_NAMES - 1)
