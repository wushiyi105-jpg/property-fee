"""Deterministic model output for the synthetic HTTP stub."""
from __future__ import annotations

import json
from typing import Any

PART_EXPLANATIONS = {
    "BASE_FEE": (
        "按合同约定的建筑面积与单价计算出的包干物业费，是本期账单中唯一应按合同全额承担的部分。"
    ),
    "PRICE_AREA_UPCHARGE": (
        "单价与计费面积同时高于合同口径后产生的差额，属于计费参数与合同不一致导致的加价部分。"
    ),
    "PREPAID_UPCHARGE": (
        "超出合同预收上限的月份所对应的费用，属于提前收取的部分，应单独核对退款或抵扣口径。"
    ),
    "PACKAGE_DUPLICATE": (
        "已经包含在包干物业费里的服务项目被再次单列收费，属于同一项服务被重复计价的部分。"
    ),
    "NO_BASIS": (
        "合同条款中没有列明、也未见业主书面同意的收费项目，属于收费依据不足、需要补充说明的部分。"
    ),
}


def _fmt(value: float) -> str:
    return f"{value:.2f}"


def _attribution(item: dict[str, Any], facts: dict[str, Any]) -> str:
    numbers = item["numbers"]
    kind = item["kind"]
    if kind == "AREA":
        return (
            f"计费面积 {_fmt(numbers['billed_area'])} 平方米高于合同建筑面积 "
            f"{_fmt(numbers['gross_area'])} 平方米，多出的 {_fmt(numbers['area_diff'])} 平方米"
            "属于把公摊面积又计入一次。"
        )
    if kind == "PRICE":
        return (
            f"账单计费单价 {_fmt(numbers['billed_unit'])} 元高于合同单价 "
            f"{_fmt(numbers['contract_unit'])} 元，也超过该服务等级上限 "
            f"{_fmt(numbers['band_high'])} 元，属于按高标准重新计价。"
        )
    if kind == "TERM":
        return (
            f"账单一次预收 {numbers['billed_months']} 个月，超过合同约定的 "
            f"{numbers['cap_months']} 个月上限 {numbers['term_diff']} 个月，属于提前收取。"
        )
    if kind == "DUP":
        return (
            f"这一行 {_fmt(numbers['line_amount'])} 元对应的服务已列入包干范围，"
            "物业费里已经收过一次，再单列就是重复收费。"
        )
    return (
        f"这一行 {_fmt(numbers['line_amount'])} 元在合同条款里找不到对应依据，"
        "也没有看到业主书面同意的记录，属于先收后补依据。"
    )


def _action(item: dict[str, Any], facts: dict[str, Any]) -> str:
    numbers = item["numbers"]
    kind = item["kind"]
    gross = _fmt(facts["property"]["gross_area_sqm"])
    contract = _fmt(facts["contract"]["unit_price"])
    period = facts["bill"]["period_months"]
    if kind == "AREA":
        return f"核对产权证登记的建筑面积 {gross} 平方米，按该面积复算 {period} 个月物业费。"
    if kind == "PRICE":
        return f"索要合同原件核对单价 {contract} 元，按合同单价复算后与账单比价。"
    if kind == "TERM":
        return (
            f"复核已缴月份，按 {numbers['cap_months']} 个月上限"
            f"索要多收 {numbers['term_diff']} 个月的账单明细。"
        )
    if kind == "DUP":
        return (
            f"核对合同包干条款，书面确认后要求把 {_fmt(numbers['line_amount'])} 元"
            "从本期账单扣除。"
        )
    return (
        f"索要该项 {_fmt(numbers['line_amount'])} 元的收费依据，"
        "未获书面同意前核对账单先不支付。"
    )


def _note(item: dict[str, Any]) -> str:
    return f"{item['item_id']} 以合同条款与账单原文为准；如物业不认可，需其书面出具计费口径说明。"


def _summary(facts: dict[str, Any]) -> str:
    totals = facts["totals"]
    anchors = facts["anchors"]
    return (
        f"账单编号 {facts['bill']['bill_id']}：本套建筑面积 {anchors['gross_area_text']}、"
        f"服务等级 {anchors['grade']} 级，本账期申报 {totals['declared_text']}，"
        f"按合同单价与预收上限计算应缴 {totals['expected_text']}，"
        f"超付 {totals['overpay_text']}，超付比例 {totals['ratio_text']}。"
        f"程序共裁出待核对 {anchors['items_text']}疑点，其中阻断 {anchors['blocking_text']}，"
        f"复核等级 {facts['level']}，建议先书面核对计费面积与单价口径，再按合同重算后确认付款。"
    )


def valid_output(facts: dict[str, Any]) -> dict[str, Any]:
    """Build a gate-clean answer derived only from the program facts."""
    findings = [
        {
            "item_id": item["item_id"],
            "reason_code": item["reason_code"],
            "attribution": _attribution(item, facts),
            "amount_text": item["amount_text"],
            "action": _action(item, facts),
            "evidence": item["evidence"],
            "note": _note(item),
        }
        for item in facts["items"]
    ]
    composition = [
        {
            "part_key": part["part_key"],
            "label": part["label"],
            "explanation": PART_EXPLANATIONS[part["part_key"]],
            "amount_text": part["amount_text"],
        }
        for part in facts["composition"]
    ]
    return {
        "summary": _summary(facts),
        "findings": findings,
        "composition": composition,
        "checks": [
            "核对产权证建筑面积与合同单价，确认计费口径后再确认本期账单。",
            "索要包干服务项清单与公共能耗分摊明细，并留存书面回复。",
        ],
        "risks": [
            "本说明只做收费口径核对，不作为拒付或诉讼依据，实际缴费以协商结果为准。",
            "若物业拒绝提供计费依据，可向街道或住建部门咨询，注意保留账单原件。",
        ],
    }


def envelope(output: dict[str, Any]) -> str:
    """Wrap an output object in an OpenAI-compatible chat completion body."""
    content = json.dumps(output, ensure_ascii=False)
    return json.dumps(
        {"choices": [{"message": {"role": "assistant", "content": content}}]},
        ensure_ascii=False,
    )
