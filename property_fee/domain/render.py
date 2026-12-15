"""Markdown rendering for the property-fee composition sheet."""
from __future__ import annotations

from typing import Any

from property_fee.domain import spec


def _money(value: float) -> str:
    return f"{value:.2f}"


def _table(headers: list[str], rows: list[list[str]]) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(cell.replace("|", "/") for cell in row) + " |")
    return lines


def _provenance(meta: dict[str, Any]) -> list[str]:
    """Render the trust-chain section shared by base and agent sheets."""
    if not meta.get("stage") and not meta.get("final_sha256"):
        return []
    lines = ["## 0. 版本与来源", ""]
    lines.append(f"- 阶段：{meta.get('stage', 'unknown')}")
    lines.append(f"- 是否人工编辑：{'是' if meta.get('edited') else '否'}")
    for label, key in (
        ("原模型稿", "original_output_sha256"),
        ("模型稿", "model_output_sha256"),
        ("计划", "plan_sha256"),
        ("成稿", "final_sha256"),
    ):
        value = meta.get(key)
        if value:
            lines.append(f"- {label}摘要：`{value}`")
    lines.append("")
    log = meta.get("edit_log") or []
    if log:
        lines.extend(["### 人工编辑记录", ""])
        for index, item in enumerate(log, start=1):
            fields = "/".join(item.get("fields", []))
            lines.append(
                f"- 第 {index} 次（{item.get('at', '')}）：{fields}；"
                f"前稿 `{item.get('before_sha256', '')[:16]}` → "
                f"后稿 `{item.get('after_sha256', '')[:16]}`"
            )
        lines.append("")
    return lines


def render_markdown(
    facts: dict[str, Any],
    output: dict[str, Any],
    meta: dict[str, Any],
) -> str:
    prop = facts["property"]
    contract = facts["contract"]
    bill = facts["bill"]
    totals = facts["totals"]
    counts = facts["counts"]
    anchors = facts["anchors"]
    lines: list[str] = []

    lines.append(f"# 物业费构成与疑点说明 · {bill['bill_id']}")
    lines.append("")
    lines.append(
        f"报告编号 `{meta['report_id']}`　版本 v{meta['version']}　案例 `{meta['case_id']}`　"
        f"模型请求 {meta['model_requests']} 次"
    )
    lines.append("")
    lines.extend(_provenance(meta))

    lines.append("## 1. 复核结论")
    lines.append("")
    lines.append(
        f"{prop['name']}（{prop['district']}）本账期申报 **{totals['declared_text']}**，"
        f"按合同口径应缴 **{totals['expected_text']}**，"
        f"超付 **{totals['overpay_text']}**（{totals['ratio_text']}）。"
    )
    lines.append("")
    lines.append(
        f"共核对 {anchors['items_text']}疑点，其中阻断 {anchors['blocking_text']}、"
        f"提醒 {counts['reminders']} 条，复核等级 **{facts['level']}**：{facts['verdict']}。"
    )
    lines.append("")
    lines.append(
        "超付金额由下面的构成分项相加得出，各分项互不重叠；"
        "疑点条目金额与构成分项同口径，可逐条对账。"
    )
    lines.append("")

    lines.append("## 2. 计费依据与合同口径")
    lines.append("")
    lines.extend(
        _table(
            ["项目", "内容"],
            [
                ["小区/房屋", f"{prop['name']}（{prop['property_id']}）"],
                ["建筑面积", f"{_money(prop['gross_area_sqm'])} 平方米"],
                ["公摊面积", f"{_money(prop['shared_area_sqm'])} 平方米（已含在建筑面积内）"],
                ["服务等级", f"{contract['grade_band_text']} 元/平方米·月的 {anchors['grade']} 级"],
                [
                    "合同",
                    f"{contract['contract_id']}，单价 "
                    f"{_money(contract['unit_price'])} 元/平方米·月",
                ],
                ["预收上限", f"{contract['prepaid_cap_months']} 个月"],
                ["包干服务项", "、".join(contract["package_items"])],
            ],
        )
    )
    lines.append("")
    lines.append("合同条款原文：")
    lines.append("")
    for clause in contract["clauses"]:
        lines.append(f"- `{clause['clause_id']}` {clause['text']}")
    lines.append("")

    lines.append("## 3. 物业费构成（申报金额拆解）")
    lines.append("")
    explanation_by_key = {
        part.get("part_key"): part.get("explanation", "")
        for part in output.get("composition", [])
        if isinstance(part, dict)
    }
    rows = []
    for part in facts["composition"]:
        rows.append(
            [
                part["label"],
                part["formula"],
                part["amount_text"],
                str(explanation_by_key.get(part["part_key"], "")),
            ]
        )
    lines.extend(_table(["构成分项", "算式", "金额", "模型解释"], rows))
    lines.append("")
    lines.append(
        f"分项合计 {totals['declared_text']}，与账单申报总额一致；"
        f"其中应按合同口径承担 {totals['expected_text']}。"
    )
    lines.append("")

    lines.append("## 4. 逐项测算对照")
    lines.append("")
    area_diff = round(bill["billed_area_sqm"] - prop["gross_area_sqm"], 2)
    price_diff = round(bill["billed_unit_price"] - contract["unit_price"], 2)
    month_diff = bill["period_months"] - bill["approved_months"]
    base_declared = next(
        line["amount"] for line in facts["lines"] if line["line_id"] == bill["base_line_id"]
    )
    other_declared = round(totals["declared_total"] - base_declared, 2)
    lines.extend(
        _table(
            ["参数", "合同/核准口径", "账单申报口径", "差异"],
            [
                [
                    "计费面积（平方米）",
                    _money(prop["gross_area_sqm"]),
                    _money(bill["billed_area_sqm"]),
                    f"+{_money(area_diff)}" if area_diff > 0 else _money(area_diff),
                ],
                [
                    "计费单价（元/平方米·月）",
                    _money(contract["unit_price"]),
                    _money(bill["billed_unit_price"]),
                    f"+{_money(price_diff)}" if price_diff > 0 else _money(price_diff),
                ],
                [
                    "计费月数",
                    str(bill["approved_months"]),
                    str(bill["period_months"]),
                    f"+{month_diff}" if month_diff > 0 else str(month_diff),
                ],
                ["物业服务费（元）", _money(totals["expected_total"]), _money(base_declared),
                 f"+{_money(round(base_declared - totals['expected_total'], 2))}"],
                ["其他收费行（元）", "0.00", _money(other_declared), f"+{_money(other_declared)}"],
                ["合计（元）", totals["expected_text"], totals["declared_text"],
                 f"+{totals['overpay_text']}"],
            ],
        )
    )
    lines.append("")
    lines.append("账单明细：")
    lines.append("")
    kind_labels = {"base": "物业服务费", "duplicate": "包干项重复", "undisclosed": "无合同依据"}
    lines.extend(
        _table(
            ["行号", "收费项目", "金额", "分类"],
            [
                [line["line_id"], line["label"], _money(line["amount"]), kind_labels[line["kind"]]]
                for line in facts["lines"]
            ],
        )
    )
    lines.append("")

    lines.append("## 5. 疑点清单")
    lines.append("")
    lines.extend(
        _table(
            ["规则", "判定条件", "处理口径"],
            [
                [rule["code"], rule["text"], "阻断" if rule["blocking"] else "提醒"]
                for rule in spec.RULES
            ],
        )
    )
    lines.append("")
    lines.extend(
        _table(
            ["条目", "类型", "规则", "严重度", "金额", "依据片段"],
            [
                [
                    item["item_id"],
                    item["label"],
                    item["rule_code"],
                    "阻断" if item["blocking"] else "提醒",
                    item["amount_text"],
                    item["evidence"],
                ]
                for item in facts["items"]
            ],
        )
    )
    lines.append("")
    lines.append(
        f"阻断 {counts['blocking']} 条、提醒 {counts['reminders']} 条；"
        f"面积 {counts['area']} 条、单价 {counts['price']} 条、预收 {counts['term']} 条、"
        f"重复 {counts['dup']} 条、无依据 {counts['miss']} 条。"
    )
    lines.append("")

    lines.append("## 6. 逐项说明与核对动作")
    lines.append("")
    findings = [item for item in output.get("findings", []) if isinstance(item, dict)]
    for finding in findings:
        lines.append(f"### {finding.get('item_id')}（{finding.get('reason_code')}）")
        lines.append("")
        lines.append(f"- 口径说明：{finding.get('attribution', '')}")
        lines.append(f"- 核对动作：{finding.get('action', '')}")
        lines.append(f"- 原文依据：`{finding.get('evidence', '')}`")
        lines.append(f"- 边界说明：{finding.get('note', '')}")
        lines.append(f"- 涉及金额：{finding.get('amount_text', '')}")
        lines.append("")

    lines.append("## 7. 风险提示与门禁")
    lines.append("")
    lines.append("发布前核对动作：")
    lines.append("")
    for item in output.get("checks", []):
        lines.append(f"- {item}")
    lines.append("")
    lines.append("业主风险提示：")
    lines.append("")
    for item in output.get("risks", []):
        lines.append(f"- {item}")
    lines.append("")
    gate_checks = {check["id"]: check for check in meta.get("checks", [])}
    lines.extend(
        _table(
            ["门禁", "结果", "检查内容"],
            [
                [
                    check_id,
                    "通过" if gate_checks.get(check_id, {}).get("ok", True) else "未通过",
                    spec.CHECK_LABELS[check_id],
                ]
                for check_id in spec.CHECK_IDS
            ],
        )
    )
    lines.append("")
    lines.append(
        f"门禁 {meta['gate_checks']} 项，通过 {meta['gate_checks'] - len(meta['gate_failed'])} 项；"
        f"模型请求 {meta['model_requests']} 次。"
    )
    lines.append("")

    lines.append("## 8. 来源与摘要")
    lines.append("")
    lines.append(f"- 输入摘要：`{meta['input_sha256']}`")
    sample_kind = "合成" if facts["synthetic"] else "真实"
    lines.append(f"- 案例：`{meta['case_id']}`　批次样例：{sample_kind}")
    lines.append(f"- 计费口径日期：{facts['as_of']}")
    for source in meta["sources"]:
        lines.append(f"- 来源：{source['name']}（{source['version']}）")
    lines.append(
        f"- 程序摘要：申报 {totals['declared_text']}、应缴 {totals['expected_text']}、"
        f"超付 {totals['overpay_text']}（{totals['ratio_text']}）、"
        f"疑点 {counts['items']} 条（阻断 {counts['blocking']}）、等级 {facts['level']}。"
    )
    lines.append("")
    lines.append(
        "本说明由程序测算与运行时模型说明共同生成；面积、单价、月数、金额与等级均由程序确定，"
        "模型不得改写。产物用于业主核对收费口径，不构成拒付、退款或诉讼依据。"
    )
    lines.append("")
    return "\n".join(lines)
