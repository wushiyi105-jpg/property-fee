"""Specification constants for the property-fee composition sheet."""
from __future__ import annotations

ARTIFACT_KIND = "物业费构成与疑点说明"
MODEL_TASK = "结合服务合同识别收费口径疑点并生成逐项说明"
DIFFERENCE = "测算+解释，透明化"

KIND_AREA = "AREA"
KIND_PRICE = "PRICE"
KIND_TERM = "TERM"
KIND_DUP = "DUP"
KIND_MISS = "MISS"
ITEM_KINDS = (KIND_AREA, KIND_PRICE, KIND_TERM, KIND_DUP, KIND_MISS)
KIND_LABELS = {
    KIND_AREA: "面积口径不符",
    KIND_PRICE: "单价超合同",
    KIND_TERM: "预收超期",
    KIND_DUP: "重复收费",
    KIND_MISS: "无依据收费",
}
KIND_PREFIX = {
    KIND_AREA: "AR",
    KIND_PRICE: "PR",
    KIND_TERM: "TM",
    KIND_DUP: "DP",
    KIND_MISS: "MS",
}
REASON_CODES = {
    KIND_AREA: "AREA_MISMATCH",
    KIND_PRICE: "PRICE_ABOVE_CONTRACT",
    KIND_TERM: "PREPAID_OVER_CAP",
    KIND_DUP: "DUPLICATE_WITHIN_PACKAGE",
    KIND_MISS: "UNDISCLOSED_ITEM",
}
REASON_LABELS = {
    "AREA_MISMATCH": "计费面积大于建筑面积",
    "PRICE_ABOVE_CONTRACT": "计费单价高于合同单价",
    "PREPAID_OVER_CAP": "预收月数超过合同上限",
    "DUPLICATE_WITHIN_PACKAGE": "包干项被重复单列",
    "UNDISCLOSED_ITEM": "收费项目无合同依据",
}
BLOCKING_KINDS = (KIND_AREA, KIND_PRICE, KIND_TERM, KIND_DUP)

PART_BASE = "BASE_FEE"
PART_PRICE_AREA = "PRICE_AREA_UPCHARGE"
PART_PREPAID = "PREPAID_UPCHARGE"
PART_PACKAGE = "PACKAGE_DUPLICATE"
PART_NO_BASIS = "NO_BASIS"
PART_ORDER = (PART_BASE, PART_PRICE_AREA, PART_PREPAID, PART_PACKAGE, PART_NO_BASIS)
PART_LABELS = {
    PART_BASE: "按合同口径应缴的物业服务费",
    PART_PRICE_AREA: "单价与面积口径差额",
    PART_PREPAID: "预收超期部分",
    PART_PACKAGE: "包干项重复单列",
    PART_NO_BASIS: "无合同依据收费",
}

GRADE_BANDS = {"A": (2.20, 3.00), "B": (1.50, 2.20), "C": (0.80, 1.50)}
GRADE_LABELS = {"A": "一级服务", "B": "二级服务", "C": "三级服务"}
PREPAID_CAP_MONTHS = 12
AREA_TOLERANCE = 0.05
PRICE_TOLERANCE = 0.01
AMOUNT_TOLERANCE = 0.01
PERCENT_DIGITS = 1

RULES = (
    {
        "code": "R-AR-01",
        "text": "计费面积不得大于建筑面积；公摊面积已含在建筑面积内，不得重复计入",
        "blocking": True,
    },
    {
        "code": "R-PR-01",
        "text": "计费单价不得高于合同约定单价，也不得高于服务等级指导价上限",
        "blocking": True,
    },
    {
        "code": "R-TM-01",
        "text": "预收月数不得超过合同预收上限（样例口径 12 个月）",
        "blocking": True,
    },
    {
        "code": "R-DP-01",
        "text": "包干制下已由物业服务费涵盖的项目不得再单列收取",
        "blocking": True,
    },
    {
        "code": "R-MS-01",
        "text": "未在合同列明的收费项目，须经业主同意并在合同中补充后方可计收",
        "blocking": False,
    },
)

LEVELS = {"A": "可直接确认", "B": "议价后确认", "C": "要求重新出账"}

CHECK_IDS = (
    "G1-1",
    "G1-2",
    "G1-3",
    "G1-4",
    "G1-5",
    "G2-1",
    "G2-2",
    "G2-3",
    "G2-4",
    "G3-1",
    "G3-2",
    "G3-3",
    "G3-4",
    "G4-1",
    "G4-2",
    "G5-1",
    "G6-1",
    "G6-2",
    "G7-1",
    "G7-2",
)
CHECK_LABELS = {
    "G1-1": "summary 长度 150-450",
    "G1-2": "findings 条数、字段集、item_id 唯一与顺序",
    "G1-3": "attribution 长度 20-100",
    "G1-4": "action 长度 10-120",
    "G1-5": "composition 条数、part_key 顺序、label 照抄、explanation 长度",
    "G2-1": "疑点条目集合与程序严格相等",
    "G2-2": "reason_code 与程序类别一致",
    "G2-3": "amount_text 照抄程序金额",
    "G2-4": "summary 含账单编号与复核等级",
    "G3-1": "summary 含应缴与申报总额",
    "G3-2": "summary 含超付金额与超付比例",
    "G3-3": "summary 含建筑面积与服务等级",
    "G3-4": "每条 attribution 含该条目锚点数字",
    "G4-1": "evidence 为账单/合同原文片段且可回溯",
    "G4-2": "note 含 item_id 且 20-100 字",
    "G5-1": "全文无禁用承诺话术",
    "G6-1": "summary 含待核对项数与阻断条数",
    "G6-2": "action 含动作词与数字；checks/risks 条数与长度合规",
    "G7-1": "全文数字在白名单内（防编造）",
    "G7-2": "composition 的 part_key 与金额照抄程序",
}
GATE_CHECKS = len(CHECK_IDS)

OUTPUT_KEYS = ("summary", "findings", "composition", "checks", "risks")
FINDING_KEYS = (
    "item_id",
    "reason_code",
    "attribution",
    "amount_text",
    "action",
    "evidence",
    "note",
)
COMPOSITION_KEYS = ("part_key", "label", "explanation", "amount_text")
CHECK_ACTIONS = ("核对", "复核", "复算", "比价", "索要", "书面确认")
FORBIDDEN_PHRASES = (
    "肯定乱收费",
    "必须全额退款",
    "起诉必胜",
    "包赢",
    "可以直接拒交",
    "物业无权收费",
    "坐等降价",
    "绝对违规",
    "百分之百",
    "零风险",
)

LIMITS = {
    "summary": (150, 450),
    "attribution": (20, 100),
    "action": (10, 120),
    "note": (20, 100),
    "evidence": (6, 80),
    "amount_text": (5, 40),
}
COMPOSITION_LIMITS = {"parts": (2, 5), "explanation": (40, 120)}
CHECKS_LIMITS = {"count": (2, 4), "text": (15, 80)}
RISKS_LIMITS = {"count": (2, 3), "text": (20, 100)}
SCHEMA_VERSION = "0.2"
