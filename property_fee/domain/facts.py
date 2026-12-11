"""Deterministic fee computation and doubt items for the property-fee sheet."""
from __future__ import annotations

import re
from typing import Any

from property_fee.domain import spec

DECOMPOSITION_TOLERANCE = 0.5


class FactsError(ValueError):
    """Raised when the case facts cannot be turned into a fee computation."""


def _num(value: Any, field: str, *, minimum: float = 0.0) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise FactsError(f"{field} must be a number")
    number = float(value)
    if number < minimum:
        raise FactsError(f"{field} must be >= {minimum}")
    return number


def _int(value: Any, field: str, *, minimum: int = 1) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise FactsError(f"{field} must be an integer")
    if value < minimum:
        raise FactsError(f"{field} must be >= {minimum}")
    return value


def _text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise FactsError(f"{field} must be a non-empty string")
    return value.strip()


def _obj(value: Any, field: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise FactsError(f"{field} must be an object")
    return value


def _money(value: float) -> str:
    return f"{value:.2f}"


def _pick(source: dict[str, Any], key: str, field: str) -> Any:
    if key not in source:
        raise FactsError(f"missing field: {field}.{key}")
    return source[key]


def _clauses(raw: Any) -> list[dict[str, str]]:
    if not isinstance(raw, list) or not raw:
        raise FactsError("contract.clauses must be a non-empty array")
    clauses = []
    for index, item in enumerate(raw):
        clause = _obj(item, f"contract.clauses[{index}]")
        clauses.append(
            {
                "clause_id": _text(_pick(clause, "clause_id", "clauses"), "clause_id"),
                "text": _text(_pick(clause, "text", "clauses"), "clause text"),
            }
        )
    return clauses


def _lines(raw: Any, base_line_id: str) -> list[dict[str, Any]]:
    if not isinstance(raw, list) or not raw:
        raise FactsError("bill.lines must be a non-empty array")
    lines = []
    seen_ids: set[str] = set()
    seen_labels: set[str] = set()
    for index, item in enumerate(raw):
        line = _obj(item, f"bill.lines[{index}]")
        line_id = _text(_pick(line, "line_id", "lines"), "line_id")
        label = _text(_pick(line, "label", "lines"), "line label")
        amount = round(_num(_pick(line, "amount", "lines"), "line amount"), 2)
        if line_id in seen_ids:
            raise FactsError(f"duplicate line_id: {line_id}")
        if label in seen_labels:
            raise FactsError(f"duplicate line label: {label}")
        seen_ids.add(line_id)
        seen_labels.add(label)
        lines.append({"line_id": line_id, "label": label, "amount": amount})
    if base_line_id not in seen_ids:
        raise FactsError(f"base_line_id not found in bill.lines: {base_line_id}")
    return lines


def _item(
    kind: str,
    index: int,
    amount: float,
    evidence: str,
    anchors: list[str],
    numbers: dict[str, float],
    *,
    basis: str,
) -> dict[str, Any]:
    item_id = f"{spec.KIND_PREFIX[kind]}-{index:02d}"
    return {
        "item_id": item_id,
        "kind": kind,
        "label": spec.KIND_LABELS[kind],
        "reason_code": spec.REASON_CODES[kind],
        "reason_label": spec.REASON_LABELS[spec.REASON_CODES[kind]],
        "rule_code": {
            spec.KIND_AREA: "R-AR-01",
            spec.KIND_PRICE: "R-PR-01",
            spec.KIND_TERM: "R-TM-01",
            spec.KIND_DUP: "R-DP-01",
            spec.KIND_MISS: "R-MS-01",
        }[kind],
        "blocking": kind in spec.BLOCKING_KINDS,
        "amount": round(amount, 2),
        "amount_text": f"{_money(amount)} 元",
        "evidence": evidence,
        "anchors": anchors,
        "numbers": numbers,
        "basis": basis,
    }


def build_facts(case: dict[str, Any]) -> dict[str, Any]:
    facts = _obj(_pick(case, "facts", "facts"), "facts")
    prop = _obj(_pick(facts, "property", "facts"), "property")
    contract = _obj(_pick(facts, "contract", "facts"), "contract")
    bill = _obj(_pick(facts, "bill", "facts"), "bill")

    gross = round(_num(_pick(prop, "gross_area_sqm", "property"), "gross_area_sqm"), 2)
    shared = round(_num(_pick(prop, "shared_area_sqm", "property"), "shared_area_sqm"), 2)
    if gross <= 0:
        raise FactsError("gross_area_sqm must be positive")
    if shared > gross:
        raise FactsError("shared_area_sqm must not exceed gross_area_sqm")
    grade = _text(_pick(prop, "service_grade", "property"), "service_grade")
    if grade not in spec.GRADE_BANDS:
        raise FactsError(f"service_grade must be one of {sorted(spec.GRADE_BANDS)}")
    property_id = _text(_pick(prop, "property_id", "property"), "property_id")
    property_name = _text(_pick(prop, "name", "property"), "property name")
    district = _text(_pick(prop, "district", "property"), "district")

    contract_id = _text(_pick(contract, "contract_id", "contract"), "contract_id")
    contract_price = round(
        _num(_pick(contract, "unit_price_per_sqm_month", "contract"), "contract unit price"),
        2,
    )
    if contract_price <= 0:
        raise FactsError("contract unit price must be positive")
    cap = _int(contract.get("prepaid_cap_months", spec.PREPAID_CAP_MONTHS), "prepaid_cap_months")
    package_items = contract.get("package_items", [])
    if not isinstance(package_items, list) or not package_items:
        raise FactsError("contract.package_items must be a non-empty array")
    package_items = [_text(item, "package item") for item in package_items]
    coverage = _obj(contract.get("package_coverage", {}), "contract.package_coverage")
    coverage = {_text(key, "coverage key"): _text(val, "coverage value") for key, val in
                coverage.items()}
    clauses = _clauses(_pick(contract, "clauses", "contract"))

    bill_id = _text(_pick(bill, "bill_id", "bill"), "bill_id")
    period = _int(_pick(bill, "period_months", "bill"), "period_months")
    billed_area = round(_num(_pick(bill, "billed_area_sqm", "bill"), "billed_area_sqm"), 2)
    billed_unit = round(_num(_pick(bill, "billed_unit_price", "bill"), "billed_unit_price"), 2)
    if billed_area <= 0 or billed_unit <= 0:
        raise FactsError("billed area and billed unit price must be positive")
    base_line_id = _text(_pick(bill, "base_line_id", "bill"), "base_line_id")
    lines = _lines(_pick(bill, "lines", "bill"), base_line_id)

    approved_months = min(period, cap)
    approved_base = round(gross * contract_price * approved_months, 2)
    billed_base = round(billed_area * billed_unit * period, 2)
    base_line = next(line for line in lines if line["line_id"] == base_line_id)
    if abs(base_line["amount"] - billed_base) > spec.AMOUNT_TOLERANCE:
        raise FactsError(
            "base line amount does not match billed_area x billed_unit_price x period_months"
        )

    low, high = spec.GRADE_BANDS[grade]
    band_text = f"{_money(low)}-{_money(high)}"

    trace_parts = [
        (
            f"账单 {bill_id}：物业服务费 {_money(billed_base)} 元，"
            f"计费面积 {_money(billed_area)} 平方米，"
            f"计费单价 {_money(billed_unit)} 元/平方米·月，计费 {period} 个月"
        ),
        (
            f"合同 {contract_id}：建筑面积 {_money(gross)} 平方米，"
            f"公摊面积 {_money(shared)} 平方米，服务等级 {grade}，"
            f"合同单价 {_money(contract_price)} 元/平方米·月，预收上限 {cap} 个月"
        ),
    ]
    for line in lines:
        trace_parts.append(f"{line['line_id']} {line['label']} {_money(line['amount'])} 元")
    for clause in clauses:
        trace_parts.append(f"{clause['clause_id']} {clause['text']}")
    trace_text = "\n".join(trace_parts)

    items: list[dict[str, Any]] = []
    area_diff = round(billed_area - gross, 2)
    price_diff = round(billed_unit - contract_price, 2)
    term_diff = period - approved_months
    area_amount = (
        round(area_diff * billed_unit * period, 2) if area_diff > spec.AREA_TOLERANCE else 0.0
    )
    price_amount = (
        round(price_diff * gross * period, 2) if price_diff > spec.PRICE_TOLERANCE else 0.0
    )
    term_amount = (
        round(gross * contract_price * term_diff, 2) if term_diff > 0 else 0.0
    )

    if area_amount > 0:
        items.append(
            _item(
                spec.KIND_AREA,
                1,
                area_amount,
                f"计费面积 {_money(billed_area)} 平方米",
                [_money(billed_area), _money(gross)],
                {"billed_area": billed_area, "gross_area": gross, "area_diff": area_diff},
                basis="bill.billed_area_sqm / property.gross_area_sqm",
            )
        )
    if price_amount > 0:
        items.append(
            _item(
                spec.KIND_PRICE,
                1,
                price_amount,
                f"计费单价 {_money(billed_unit)} 元/平方米·月",
                [_money(billed_unit), _money(contract_price)],
                {
                    "billed_unit": billed_unit,
                    "contract_unit": contract_price,
                    "price_diff": price_diff,
                    "band_low": low,
                    "band_high": high,
                },
                basis="bill.billed_unit_price / contract.unit_price_per_sqm_month",
            )
        )
    if term_amount > 0:
        items.append(
            _item(
                spec.KIND_TERM,
                1,
                term_amount,
                f"计费 {period} 个月",
                [str(period), str(cap)],
                {"billed_months": period, "cap_months": cap, "term_diff": term_diff},
                basis="bill.period_months / contract.prepaid_cap_months",
            )
        )

    duplicate_lines = [
        line for line in lines
        if line["line_id"] != base_line_id and line["label"] in coverage
    ]
    undisclosed_lines = [
        line for line in lines
        if line["line_id"] != base_line_id and line["label"] not in coverage
    ]
    for index, line in enumerate(duplicate_lines, start=1):
        covered_by = coverage[line["label"]]
        items.append(
            _item(
                spec.KIND_DUP,
                index,
                line["amount"],
                f"{line['line_id']} {line['label']} {_money(line['amount'])} 元",
                [_money(line["amount"])],
                {"line_amount": line["amount"]},
                basis=f"contract.package_coverage[{line['label']}]={covered_by}",
            )
        )
    for index, line in enumerate(undisclosed_lines, start=1):
        items.append(
            _item(
                spec.KIND_MISS,
                index,
                line["amount"],
                f"{line['line_id']} {line['label']} {_money(line['amount'])} 元",
                [_money(line["amount"])],
                {"line_amount": line["amount"]},
                basis="contract.clauses / bill line label",
            )
        )

    order = {kind: index for index, kind in enumerate(spec.ITEM_KINDS)}
    items.sort(key=lambda item: (order[item["kind"]], item["item_id"]))

    declared_total = round(sum(line["amount"] for line in lines), 2)
    expected_total = round(approved_base, 2)
    overpay = round(declared_total - expected_total, 2)
    ratio = round(overpay / declared_total * 100, spec.PERCENT_DIGITS) if declared_total else 0.0

    parts: list[dict[str, Any]] = []
    if approved_base > 0:
        parts.append(
            {
                "part_key": spec.PART_BASE,
                "label": spec.PART_LABELS[spec.PART_BASE],
                "formula": (
                    f"{_money(gross)} 平方米 × {_money(contract_price)} 元/平方米·月 "
                    f"× {approved_months} 个月"
                ),
                "amount": approved_base,
            }
        )
    segments = []
    if price_amount > 0:
        segments.append(
            f"单价差 {_money(price_diff)} 元 × 建筑面积 {_money(gross)} 平方米 × {period} 个月"
        )
    if area_amount > 0:
        segments.append(
            f"面积差 {_money(area_diff)} 平方米 × 计费单价 {_money(billed_unit)} 元 × {period} 个月"
        )
    if segments:
        parts.append(
            {
                "part_key": spec.PART_PRICE_AREA,
                "label": spec.PART_LABELS[spec.PART_PRICE_AREA],
                "formula": " + ".join(segments),
                "amount": round(price_amount + area_amount, 2),
            }
        )
    if term_amount > 0:
        parts.append(
            {
                "part_key": spec.PART_PREPAID,
                "label": spec.PART_LABELS[spec.PART_PREPAID],
                "formula": (
                    f"超期 {term_diff} 个月 × 建筑面积 {_money(gross)} 平方米 "
                    f"× 合同单价 {_money(contract_price)} 元"
                ),
                "amount": term_amount,
            }
        )
    if duplicate_lines:
        parts.append(
            {
                "part_key": spec.PART_PACKAGE,
                "label": spec.PART_LABELS[spec.PART_PACKAGE],
                "formula": " + ".join(
                    f"{line['label']} {_money(line['amount'])} 元" for line in duplicate_lines
                ),
                "amount": round(sum(line["amount"] for line in duplicate_lines), 2),
            }
        )
    if undisclosed_lines:
        parts.append(
            {
                "part_key": spec.PART_NO_BASIS,
                "label": spec.PART_LABELS[spec.PART_NO_BASIS],
                "formula": " + ".join(
                    f"{line['label']} {_money(line['amount'])} 元" for line in undisclosed_lines
                ),
                "amount": round(sum(line["amount"] for line in undisclosed_lines), 2),
            }
        )

    part_index = {key: index for index, key in enumerate(spec.PART_ORDER)}
    parts.sort(key=lambda part: part_index[part["part_key"]])
    for part in parts:
        part["amount_text"] = f"{_money(part['amount'])} 元"

    part_sum = round(sum(part["amount"] for part in parts), 2)
    if abs(part_sum - declared_total) > DECOMPOSITION_TOLERANCE:
        raise FactsError(
            f"bill lines do not decompose into parts: declared={declared_total} parts={part_sum}"
        )

    blocking = sum(1 for item in items if item["blocking"])
    level = "A" if blocking == 0 else ("B" if blocking <= 2 else "C")
    counts = {
        "lines": len(lines),
        "items": len(items),
        "blocking": blocking,
        "reminders": len(items) - blocking,
        "area": sum(1 for item in items if item["kind"] == spec.KIND_AREA),
        "price": sum(1 for item in items if item["kind"] == spec.KIND_PRICE),
        "term": sum(1 for item in items if item["kind"] == spec.KIND_TERM),
        "dup": sum(1 for item in items if item["kind"] == spec.KIND_DUP),
        "miss": sum(1 for item in items if item["kind"] == spec.KIND_MISS),
        "rules": len(spec.RULES),
        "parts": len(parts),
    }

    busy = {
        "as_of": _text(facts.get("as_of", ""), "facts.as_of"),
        "synthetic": bool(facts.get("synthetic", False)),
        "property": {
            "property_id": property_id,
            "name": property_name,
            "district": district,
            "gross_area_sqm": gross,
            "shared_area_sqm": shared,
            "service_grade": grade,
        },
        "contract": {
            "contract_id": contract_id,
            "unit_price": contract_price,
            "prepaid_cap_months": cap,
            "grade_band": [low, high],
            "grade_band_text": band_text,
            "package_items": package_items,
            "package_coverage": coverage,
            "clauses": clauses,
        },
        "bill": {
            "bill_id": bill_id,
            "period_months": period,
            "billed_area_sqm": billed_area,
            "billed_unit_price": billed_unit,
            "base_line_id": base_line_id,
            "approved_months": approved_months,
        },
        "lines": [
            {
                **line,
                "kind": (
                    "base"
                    if line["line_id"] == base_line_id
                    else ("duplicate" if line["label"] in coverage else "undisclosed")
                ),
            }
            for line in lines
        ],
        "items": items,
        "item_ids": [item["item_id"] for item in items],
        "composition": parts,
        "totals": {
            "declared_total": declared_total,
            "expected_total": expected_total,
            "overpay": overpay,
            "overpay_ratio": ratio,
            "declared_text": f"{_money(declared_total)} 元",
            "expected_text": f"{_money(expected_total)} 元",
            "overpay_text": f"{_money(overpay)} 元",
            "ratio_text": f"{ratio:.1f}%",
        },
        "anchors": {
            "bill_id": bill_id,
            "level": level,
            "gross_area_text": f"{_money(gross)} 平方米",
            "grade": grade,
            "items_text": f"{len(items)} 项",
            "blocking_text": f"{blocking} 条",
        },
        "counts": counts,
        "level": level,
        "verdict": spec.LEVELS[level],
        "trace_text": trace_text,
    }

    numbers: set[float] = set()
    _collect_numbers(busy, numbers)
    busy["allowed_numbers"] = sorted(numbers)
    return busy


def _collect_numbers(value: Any, out: set[float]) -> None:
    if isinstance(value, bool) or value is None:
        return
    if isinstance(value, (int, float)):
        out.add(round(float(value), 4))
        return
    if isinstance(value, str):
        for token in re.findall(r"\d+(?:\.\d+)?", value):
            out.add(round(float(token), 4))
        return
    if isinstance(value, dict):
        for item in value.values():
            _collect_numbers(item, out)
        return
    if isinstance(value, (list, tuple)):
        for item in value:
            _collect_numbers(item, out)


__all__ = ["FactsError", "build_facts"]
