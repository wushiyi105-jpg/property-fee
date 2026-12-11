"""Facts tests: every hard number is computed by the program."""
from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

import pytest

from property_fee.domain import spec
from property_fee.domain.facts import FactsError, build_facts


def test_counts(sample_facts: dict[str, Any]) -> None:
    assert sample_facts["counts"] == {
        "lines": 4,
        "items": 6,
        "blocking": 5,
        "reminders": 1,
        "area": 1,
        "price": 1,
        "term": 1,
        "dup": 2,
        "miss": 1,
        "rules": 5,
        "parts": 5,
    }


def test_totals(sample_facts: dict[str, Any]) -> None:
    totals = sample_facts["totals"]
    assert totals["declared_total"] == 5269.98
    assert totals["expected_total"] == 2257.92
    assert totals["overpay"] == 3012.06
    assert totals["overpay_ratio"] == 57.2
    assert totals["expected_text"] == "2257.92 元"
    assert totals["ratio_text"] == "57.2%"


def test_level_and_verdict(sample_facts: dict[str, Any]) -> None:
    assert sample_facts["level"] == "C"
    assert sample_facts["verdict"] == spec.LEVELS["C"]


def test_item_ids_follow_kind_order(sample_facts: dict[str, Any]) -> None:
    assert sample_facts["item_ids"] == ["AR-01", "PR-01", "TM-01", "DP-01", "DP-02", "MS-01"]


def test_area_item(sample_facts: dict[str, Any]) -> None:
    item = sample_facts["items"][0]
    assert item["kind"] == "AREA"
    assert item["amount"] == 802.62
    assert item["evidence"] == "计费面积 107.80 平方米"
    assert item["anchors"] == ["107.80", "89.60"]
    assert item["blocking"] is True


def test_price_item(sample_facts: dict[str, Any]) -> None:
    item = sample_facts["items"][1]
    assert item["kind"] == "PRICE"
    assert item["amount"] == 564.48
    assert item["numbers"]["band_high"] == 2.2
    assert item["anchors"] == ["2.45", "2.10"]


def test_term_item(sample_facts: dict[str, Any]) -> None:
    item = sample_facts["items"][2]
    assert item["kind"] == "TERM"
    assert item["amount"] == 1128.96
    assert item["anchors"] == ["18", "12"]


def test_duplicate_items(sample_facts: dict[str, Any]) -> None:
    dups = [item for item in sample_facts["items"] if item["kind"] == "DUP"]
    assert [item["amount"] for item in dups] == [240.0, 180.0]
    assert all(item["reason_code"] == "DUPLICATE_WITHIN_PACKAGE" for item in dups)


def test_undisclosed_item_is_a_reminder(sample_facts: dict[str, Any]) -> None:
    item = sample_facts["items"][-1]
    assert item["kind"] == "MISS"
    assert item["amount"] == 96.0
    assert item["blocking"] is False


def test_item_amounts_reconcile_with_overpay(sample_facts: dict[str, Any]) -> None:
    total = round(sum(item["amount"] for item in sample_facts["items"]), 2)
    assert total == sample_facts["totals"]["overpay"]


def test_composition_sums_to_declared(sample_facts: dict[str, Any]) -> None:
    parts = sample_facts["composition"]
    assert [part["part_key"] for part in parts] == list(spec.PART_ORDER)
    total = round(sum(part["amount"] for part in parts), 2)
    assert total == sample_facts["totals"]["declared_total"]
    assert parts[0]["amount"] == 2257.92
    assert "89.60 平方米" in parts[0]["formula"]


def test_trace_text_carries_clauses_and_lines(sample_facts: dict[str, Any]) -> None:
    trace = sample_facts["trace_text"]
    for clause in sample_facts["contract"]["clauses"]:
        assert clause["clause_id"] in trace
    for line in sample_facts["lines"]:
        assert line["label"] in trace


def test_allowed_numbers_cover_headline_values(sample_facts: dict[str, Any]) -> None:
    allowed = sample_facts["allowed_numbers"]
    for value in (5269.98, 2257.92, 3012.06, 57.2, 89.6, 107.8, 2.45, 2.1):
        assert any(abs(value - candidate) <= 0.005 for candidate in allowed)


def test_grade_band_text(sample_facts: dict[str, Any]) -> None:
    assert sample_facts["contract"]["grade_band_text"] == "1.50-2.20"
    assert sample_facts["anchors"]["grade"] == "B"
    assert sample_facts["anchors"]["gross_area_text"] == "89.60 平方米"


def _mutate(**path: Any) -> Callable[[dict[str, Any]], None]:
    def apply(case: dict[str, Any]) -> None:
        for key, value in path.items():
            _set(case, key, value)

    return apply


def _set(case: dict[str, Any], dotted: str, value: Any) -> None:
    node: Any = case
    parts = dotted.split(".")
    for part in parts[:-1]:
        node = node[part]
    if value is _DELETE:
        del node[parts[-1]]
    else:
        node[parts[-1]] = value


_DELETE = object()


INVALID_CASES: list[tuple[Callable[[dict[str, Any]], None], str]] = [
    (_mutate(**{"facts.property.gross_area_sqm": _DELETE}), "gross_area_sqm"),
    (_mutate(**{"facts.property.gross_area_sqm": 0}), "must be positive"),
    (_mutate(**{"facts.property.shared_area_sqm": 200}), "must not exceed"),
    (_mutate(**{"facts.property.service_grade": "D"}), "service_grade"),
    (_mutate(**{"facts.bill.lines": []}), "bill.lines"),
    (_mutate(**{"facts.bill.period_months": 18.0}), "period_months must be an integer"),
    (_mutate(**{"facts.contract.package_items": []}), "package_items"),
    (_mutate(**{"facts.bill.base_line_id": "B99"}), "base_line_id not found"),
]


@pytest.mark.parametrize("apply, message", INVALID_CASES)
def test_invalid_inputs_are_rejected(
    sample_case: dict[str, Any], apply: Callable[[dict[str, Any]], None], message: str
) -> None:
    case = copy.deepcopy(sample_case)
    apply(case)
    with pytest.raises(FactsError, match=message):
        build_facts(case)


def test_base_line_amount_must_match_parameters(sample_case: dict[str, Any]) -> None:
    case = copy.deepcopy(sample_case)
    case["facts"]["bill"]["lines"][0]["amount"] = 1.0
    with pytest.raises(FactsError, match="does not match"):
        build_facts(case)


def test_duplicate_line_id_is_rejected(sample_case: dict[str, Any]) -> None:
    case = copy.deepcopy(sample_case)
    case["facts"]["bill"]["lines"][1]["line_id"] = "B01"
    with pytest.raises(FactsError, match="duplicate line_id"):
        build_facts(case)
