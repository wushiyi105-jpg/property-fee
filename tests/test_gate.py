"""Gate tests: every one of the 20 checks can actually fail."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from property_fee.domain import spec
from property_fee.domain.gate import check_output
from tests.fixture_model import valid_output


def _base(facts: dict[str, Any]) -> dict[str, Any]:
    return valid_output(facts)


def _drop_finding(output: dict[str, Any], facts: dict[str, Any]) -> None:
    output["findings"].pop()


def _short_attribution(output: dict[str, Any], facts: dict[str, Any]) -> None:
    output["findings"][0]["attribution"] = "太短了"


def _short_action(output: dict[str, Any], facts: dict[str, Any]) -> None:
    output["findings"][0]["action"] = "核对"


def _short_explanation(output: dict[str, Any], facts: dict[str, Any]) -> None:
    output["composition"][0]["explanation"] = "太短"


def _extra_finding(output: dict[str, Any], facts: dict[str, Any]) -> None:
    extra = dict(output["findings"][0])
    extra["item_id"] = "AR-09"
    output["findings"].append(extra)


def _bad_reason(output: dict[str, Any], facts: dict[str, Any]) -> None:
    output["findings"][0]["reason_code"] = "SOMETHING_ELSE"


def _bad_amount(output: dict[str, Any], facts: dict[str, Any]) -> None:
    output["findings"][0]["amount_text"] = "1.00 元"


def _bad_level(output: dict[str, Any], facts: dict[str, Any]) -> None:
    output["summary"] = output["summary"].replace(
        f"复核等级 {facts['level']}", "复核等级 D"
    )


def _drop_expected(output: dict[str, Any], facts: dict[str, Any]) -> None:
    output["summary"] = output["summary"].replace(
        f"应缴 {facts['totals']['expected_text']}", "应缴"
    )


def _drop_ratio(output: dict[str, Any], facts: dict[str, Any]) -> None:
    output["summary"] = output["summary"].replace(
        f"超付比例 {facts['totals']['ratio_text']}", "超付比例"
    )


def _drop_area(output: dict[str, Any], facts: dict[str, Any]) -> None:
    output["summary"] = output["summary"].replace(
        f"建筑面积 {facts['anchors']['gross_area_text']}", "建筑面积"
    )


def _no_anchor(output: dict[str, Any], facts: dict[str, Any]) -> None:
    output["findings"][0]["attribution"] = "计费口径与合同不一致，需要按合同重新核算后再确认。"


def _bad_evidence(output: dict[str, Any], facts: dict[str, Any]) -> None:
    output["findings"][0]["evidence"] = "合同约定"


def _bad_note(output: dict[str, Any], facts: dict[str, Any]) -> None:
    output["findings"][0]["note"] = "边界说明"


def _forbidden(output: dict[str, Any], facts: dict[str, Any]) -> None:
    output["checks"][0] = output["checks"][0] + "，零风险。"


def _drop_blocking(output: dict[str, Any], facts: dict[str, Any]) -> None:
    output["summary"] = output["summary"].replace(
        f"阻断 {facts['anchors']['blocking_text']}", "阻断"
    )


def _no_digit_action(output: dict[str, Any], facts: dict[str, Any]) -> None:
    output["findings"][0]["action"] = "核对面积与单价口径后再确认"


def _unknown_number(output: dict[str, Any], facts: dict[str, Any]) -> None:
    output["checks"][0] = output["checks"][0] + "，预计 13 个工作日回复。"


def _bad_part_amount(output: dict[str, Any], facts: dict[str, Any]) -> None:
    output["composition"][0]["amount_text"] = output["composition"][0]["amount_text"] + "整"


MUTATIONS: dict[str, Callable[[dict[str, Any], dict[str, Any]], None]] = {
    "G1-1": lambda output, facts: output.update(summary=output["summary"] + "核对说明" * 90),
    "G1-2": _drop_finding,
    "G1-3": _short_attribution,
    "G1-4": _short_action,
    "G1-5": _short_explanation,
    "G2-1": _extra_finding,
    "G2-2": _bad_reason,
    "G2-3": _bad_amount,
    "G2-4": _bad_level,
    "G3-1": _drop_expected,
    "G3-2": _drop_ratio,
    "G3-3": _drop_area,
    "G3-4": _no_anchor,
    "G4-1": _bad_evidence,
    "G4-2": _bad_note,
    "G5-1": _forbidden,
    "G6-1": _drop_blocking,
    "G6-2": _no_digit_action,
    "G7-1": _unknown_number,
    "G7-2": _bad_part_amount,
}


def test_baseline_passes_every_gate(sample_facts: dict[str, Any]) -> None:
    gate = check_output(_base(sample_facts), sample_facts)
    assert gate["passed"], gate["messages"]
    assert gate["checks_count"] == 20
    assert gate["failed"] == []


def test_mutation_table_covers_all_ids() -> None:
    assert sorted(MUTATIONS) == sorted(spec.CHECK_IDS)
    assert len(spec.CHECK_IDS) == spec.GATE_CHECKS == 20


@pytest.mark.parametrize("check_id", sorted(MUTATIONS))
def test_each_mutation_hits_its_gate(check_id: str, sample_facts: dict[str, Any]) -> None:
    output = _base(sample_facts)
    MUTATIONS[check_id](output, sample_facts)
    gate = check_output(output, sample_facts)
    assert check_id in gate["failed"], gate["messages"]


def test_empty_payload_fails_loudly(sample_facts: dict[str, Any]) -> None:
    gate = check_output({}, sample_facts)
    assert gate["passed"] is False
    assert "G1-1" in gate["failed"]
    assert gate["checks_count"] == 20


def test_partial_damage_stays_isolated(sample_facts: dict[str, Any]) -> None:
    output = _base(sample_facts)
    output["findings"][1]["note"] = "太短"
    gate = check_output(output, sample_facts)
    assert gate["failed"] == ["G4-2"]
