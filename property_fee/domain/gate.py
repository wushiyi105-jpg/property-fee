"""Twenty gates over the model output for the property-fee sheet."""
from __future__ import annotations

import re
from typing import Any

from property_fee.domain import spec

ID_PATTERNS = (
    re.compile(r"[A-Z]{2,4}-[0-9][0-9A-Z-]*"),
    re.compile(r"[A-Z][0-9]{1,2}-[0-9]{1,2}"),
)
NUMBER = re.compile(r"\d+(?:\.\d+)?")
TOLERANCE = 0.005


def _scrub(text: str) -> str:
    for pattern in ID_PATTERNS:
        text = pattern.sub(" ", text)
    return text


def _within(value: str, bounds: tuple[int, int]) -> bool:
    low, high = bounds
    return low <= len(value) <= high


def _findings(output: dict[str, Any]) -> list[dict[str, Any]]:
    raw = output.get("findings")
    if not isinstance(raw, list):
        return []
    return [item for item in raw if isinstance(item, dict)]


def _parts(output: dict[str, Any]) -> list[dict[str, Any]]:
    raw = output.get("composition")
    if not isinstance(raw, list):
        return []
    return [item for item in raw if isinstance(item, dict)]


def _texts(output: dict[str, Any]) -> list[str]:
    values: list[str] = []
    summary = output.get("summary")
    if isinstance(summary, str):
        values.append(summary)
    for finding in _findings(output):
        for key in ("attribution", "action", "note"):
            value = finding.get(key)
            if isinstance(value, str):
                values.append(value)
    for part in _parts(output):
        value = part.get("explanation")
        if isinstance(value, str):
            values.append(value)
    for key in ("checks", "risks"):
        raw = output.get(key)
        if isinstance(raw, list):
            values.extend(item for item in raw if isinstance(item, str))
    return values


def _corpus(output: dict[str, Any]) -> str:
    return "\n".join(_texts(output))


def check_output(output: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    """Run all 20 gates and report every failure."""
    checks: list[dict[str, Any]] = []

    def add(check_id: str, ok: bool, message: str) -> None:
        checks.append({"id": check_id, "ok": bool(ok), "message": message})

    findings = _findings(output)
    parts = _parts(output)
    items = facts["items"]
    program_ids = list(facts["item_ids"])
    totals = facts["totals"]
    anchors = facts["anchors"]
    bill_id = facts["bill"]["bill_id"]
    summary = output.get("summary") if isinstance(output.get("summary"), str) else ""

    low, high = spec.LIMITS["summary"]
    add(
        "G1-1",
        low <= len(summary) <= high,
        f"summary length {len(summary)} not in {low}-{high}",
    )

    keys_ok = all(set(finding) == set(spec.FINDING_KEYS) for finding in findings)
    ids = [finding.get("item_id") for finding in findings]
    order_ok = ids == program_ids
    unique_ok = len(set(ids)) == len(ids)
    add(
        "G1-2",
        len(findings) == len(program_ids) and keys_ok and order_ok and unique_ok,
        f"findings={len(findings)} keys_ok={keys_ok} order_ok={order_ok} unique={unique_ok}",
    )

    attr_ok = all(isinstance(f.get("attribution"), str) and _within(f["attribution"],
                 spec.LIMITS["attribution"]) for f in findings)
    add("G1-3", attr_ok and bool(findings), "attribution length out of 20-100")

    action_ok = all(isinstance(f.get("action"), str) and _within(f["action"],
                   spec.LIMITS["action"]) for f in findings)
    add("G1-4", action_ok and bool(findings), "action length out of 10-120")

    program_parts = facts["composition"]
    part_keys = [part.get("part_key") for part in parts]
    part_order_ok = part_keys == [part["part_key"] for part in program_parts]
    part_fields_ok = all(set(part) == set(spec.COMPOSITION_KEYS) for part in parts)
    part_label_ok = len(parts) == len(program_parts) and all(
        part.get("label") == program_parts[index]["label"]
        for index, part in enumerate(parts)
        if index < len(program_parts)
    )
    part_len_ok = all(
        isinstance(part.get("explanation"), str)
        and _within(part["explanation"], spec.COMPOSITION_LIMITS["explanation"])
        for part in parts
    )
    parts_min, parts_max = spec.COMPOSITION_LIMITS["parts"]
    add(
        "G1-5",
        len(parts) == len(program_parts)
        and parts_min <= len(parts) <= parts_max
        and part_order_ok
        and part_fields_ok
        and part_label_ok
        and part_len_ok,
        f"composition count={len(parts)}/{len(program_parts)} order={part_order_ok} "
        f"fields={part_fields_ok} label={part_label_ok} length={part_len_ok}",
    )

    add(
        "G2-1",
        set(ids) == set(program_ids) and len(ids) == len(program_ids),
        f"item set mismatch: {sorted(set(ids) ^ set(program_ids))}",
    )

    program_by_id = {item["item_id"]: item for item in items}
    reason_ok = all(
        finding.get("reason_code") == program_by_id.get(finding.get("item_id"), {}).get(
            "reason_code"
        )
        for finding in findings
    )
    add("G2-2", reason_ok, "reason_code mismatch")

    amount_ok = all(
        finding.get("amount_text") == program_by_id.get(finding.get("item_id"), {}).get(
            "amount_text"
        )
        for finding in findings
    )
    add("G2-3", amount_ok, "amount_text mismatch")

    add(
        "G2-4",
        f"账单编号 {bill_id}" in summary and f"复核等级 {facts['level']}" in summary,
        "summary misses bill id or level",
    )

    add(
        "G3-1",
        f"应缴 {totals['expected_text']}" in summary
        and f"申报 {totals['declared_text']}" in summary,
        "summary misses expected or declared total",
    )

    add(
        "G3-2",
        f"超付 {totals['overpay_text']}" in summary
        and f"超付比例 {totals['ratio_text']}" in summary,
        "summary misses overpay or ratio",
    )

    add(
        "G3-3",
        f"建筑面积 {anchors['gross_area_text']}" in summary
        and f"服务等级 {anchors['grade']}" in summary,
        "summary misses gross area or service grade",
    )

    anchor_ok = True
    for finding in findings:
        item = program_by_id.get(finding.get("item_id"))
        attribution = finding.get("attribution")
        if item is None or not isinstance(attribution, str):
            anchor_ok = False
            continue
        if not all(str(anchor) in attribution for anchor in item["anchors"]):
            anchor_ok = False
    add("G3-4", anchor_ok and bool(findings), "attribution misses anchor numbers")

    evidence_ok = True
    for finding in findings:
        item = program_by_id.get(finding.get("item_id"))
        evidence = finding.get("evidence")
        if item is None or not isinstance(evidence, str):
            evidence_ok = False
            continue
        if evidence != item["evidence"] or evidence not in facts["trace_text"]:
            evidence_ok = False
        elif not _within(evidence, spec.LIMITS["evidence"]):
            evidence_ok = False
    add("G4-1", evidence_ok and bool(findings), "evidence is not a traceable excerpt")

    note_ok = True
    for finding in findings:
        note = finding.get("note")
        item_id = finding.get("item_id")
        if not isinstance(note, str) or not isinstance(item_id, str):
            note_ok = False
            continue
        if item_id not in note or not _within(note, spec.LIMITS["note"]):
            note_ok = False
    add("G4-2", note_ok and bool(findings), "note misses item id or length")

    corpus = _corpus(output)
    hits = [phrase for phrase in spec.FORBIDDEN_PHRASES if phrase in corpus]
    add("G5-1", not hits, f"forbidden phrases: {hits}")

    add(
        "G6-1",
        f"待核对 {anchors['items_text']}" in summary
        and f"阻断 {anchors['blocking_text']}" in summary,
        "summary misses item or blocking count",
    )

    action_ok = True
    for finding in findings:
        action = finding.get("action")
        if not isinstance(action, str):
            action_ok = False
            continue
        if not any(word in action for word in spec.CHECK_ACTIONS):
            action_ok = False
        if not NUMBER.search(_scrub(action)):
            action_ok = False

    checks_raw = output.get("checks")
    checks_min, checks_max = spec.CHECKS_LIMITS["count"]
    checks_ok = (
        isinstance(checks_raw, list)
        and checks_min <= len(checks_raw) <= checks_max
        and all(
            isinstance(item, str) and _within(item, spec.CHECKS_LIMITS["text"])
            for item in checks_raw
        )
    )
    risks_raw = output.get("risks")
    risks_min, risks_max = spec.RISKS_LIMITS["count"]
    risks_ok = (
        isinstance(risks_raw, list)
        and risks_min <= len(risks_raw) <= risks_max
        and all(
            isinstance(item, str) and _within(item, spec.RISKS_LIMITS["text"])
            for item in risks_raw
        )
    )
    add(
        "G6-2",
        action_ok and checks_ok and risks_ok and bool(findings),
        f"action={action_ok} checks={checks_ok} risks={risks_ok}",
    )

    allowed = list(facts["allowed_numbers"])
    bad: list[str] = []
    for token in NUMBER.findall(_scrub(corpus)):
        value = float(token)
        if not any(abs(value - candidate) <= TOLERANCE for candidate in allowed):
            bad.append(token)
    add("G7-1", not bad, f"numbers outside whitelist: {sorted(set(bad))}")

    program_keys = {part["part_key"] for part in program_parts}
    part_amount_ok = len(parts) == len(program_parts) and all(
        part.get("part_key") in program_keys
        and part.get("amount_text") == program_parts[index]["amount_text"]
        for index, part in enumerate(parts)
        if index < len(program_parts)
    )
    add("G7-2", part_amount_ok, "composition amount or key not copied")

    failed = [check["id"] for check in checks if not check["ok"]]
    messages = [f"{check['id']}: {check['message']}" for check in checks if not check["ok"]]
    return {
        "passed": not failed,
        "failed": failed,
        "messages": messages,
        "checks_count": len(checks),
        "checks": checks,
    }


def run_gate(output: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    """Alias kept for callers that name the entry point after the gate."""
    return check_output(output, facts)


__all__ = ["check_output", "run_gate"]
