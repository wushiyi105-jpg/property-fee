"""Runtime model client for the property-fee composition sheet."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from property_fee.domain import spec

SYSTEM_PROMPT = """你是业主侧的物业费复核助手：程序已算好应缴金额、账单构成与全部疑点，
你只写收费口径说明、核对动作与构成解释。

硬规则：
1. findings 的 item_id 必须与输入 item_ids 完全一致，不得增删、改名或合并，顺序也要一致。
2. reason_code 必须照抄该条目给出的 reason_code，不得自创代码。
3. amount_text 必须照抄该条目的 amount_text，不得改写金额或另算数字。
4. attribution 写 20-100 字，说明这类疑点在物业收费里通常怎么产生、合同是怎么约定的，
   必须提到该条目的全部锚点数字（计费面积与建筑面积、计费单价与合同单价、预收月数
   与上限、或该行的金额），不得引入新数字，也不得断言对方违法。
5. action 写 10-120 字，给业主可执行的核对动作，必须包含核对、复核、复算、比价、索要、
   书面确认中的至少一个动作词，并带上要核对的数字。
6. evidence 必须照抄该条目的 evidence，不得改写原文。
7. note 写 20-100 字，说明判断边界与需要向物业索要的凭证，并带上该条目 item_id。
8. composition 必须与输入 composition 一一对应：part_key、label、amount_text 全部照抄，
   explanation 写 40-120 字，说明这一构成分项在账单里代表什么。
9. summary 写 150-450 字，必须原样包含：账单编号、复核等级、待核对 N 项、阻断 B 条、
   应缴金额、申报总额、超付金额、超付比例、建筑面积、服务等级，数字全部照抄输入。
10. 你只写说明与动作，不改面积、单价、月数、金额、构成与复核等级，不替业主决定拒付、
    不承诺退款或诉讼结果，也不评价物业服务好坏。"""


class ModelConfigError(RuntimeError):
    """Raised when runtime model configuration is missing."""


class ModelTimeout(RuntimeError):
    """Raised when the model call times out."""


class ModelHTTPError(RuntimeError):
    """Raised when the model endpoint returns a non-2xx response."""


class ModelOutputError(RuntimeError):
    """Raised when the model output cannot be parsed as the expected envelope."""


@dataclass(frozen=True)
class ModelConfig:
    base_url: str
    api_key: str
    model: str
    timeout: float = 60.0

    @classmethod
    def from_env(cls) -> ModelConfig:
        """Compatibility helper for stage-A tests; business paths use resolve_config()."""
        base_url = os.environ.get("PROPERTY_FEE_MODEL_BASE_URL", "").strip()
        api_key = os.environ.get("PROPERTY_FEE_MODEL_API_KEY", "").strip()
        model = os.environ.get("PROPERTY_FEE_MODEL_NAME", "").strip()
        if not base_url or not api_key or not model:
            raise ModelConfigError(
                "PROPERTY_FEE_MODEL_BASE_URL / PROPERTY_FEE_MODEL_API_KEY / "
                "PROPERTY_FEE_MODEL_NAME must be set"
            )
        timeout = float(os.environ.get("PROPERTY_FEE_MODEL_TIMEOUT", "60") or 60)
        return cls(base_url=base_url, api_key=api_key, model=model, timeout=timeout)


def resolve_config() -> ModelConfig:
    """Resolve the effective per-field configuration on every call."""
    from property_fee.domain.ai_settings import effective_config

    return effective_config()


class HttpTransport:
    """Single-shot JSON POST to an OpenAI-compatible chat endpoint."""

    def __init__(self, config: ModelConfig) -> None:
        self.config = config
        self.requests_made = 0

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        api_key = self.config.api_key.strip()
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        return headers

    def post(self, messages: list[dict[str, str]]) -> dict[str, Any]:
        payload = json.dumps(
            {"model": self.config.model, "messages": messages, "temperature": 0.2},
            ensure_ascii=False,
        ).encode("utf-8")
        request = urllib.request.Request(
            self.config.base_url.rstrip("/") + "/chat/completions",
            data=payload,
            headers=self._headers(),
            method="POST",
        )
        self.requests_made += 1
        try:
            with urllib.request.urlopen(request, timeout=self.config.timeout) as response:
                body = response.read().decode("utf-8")
        except TimeoutError as exc:
            raise ModelTimeout("model call timed out") from exc
        except urllib.error.HTTPError as exc:
            raise ModelHTTPError(f"model endpoint returned HTTP {exc.code}") from exc
        except urllib.error.URLError as exc:
            raise ModelHTTPError(f"model endpoint unreachable: {exc.reason}") from exc
        try:
            return json.loads(body)
        except json.JSONDecodeError as exc:
            raise ModelOutputError("model response is not JSON") from exc


def build_messages(facts: dict[str, Any]) -> list[dict[str, str]]:
    prop = facts["property"]
    contract = facts["contract"]
    bill = facts["bill"]
    payload = {
        "as_of": facts["as_of"],
        "property": {
            "property_id": prop["property_id"],
            "name": prop["name"],
            "district": prop["district"],
            "gross_area_sqm": prop["gross_area_sqm"],
            "shared_area_sqm": prop["shared_area_sqm"],
            "service_grade": prop["service_grade"],
        },
        "contract": {
            "contract_id": contract["contract_id"],
            "unit_price": contract["unit_price"],
            "prepaid_cap_months": contract["prepaid_cap_months"],
            "grade_band_text": contract["grade_band_text"],
            "package_items": contract["package_items"],
            "package_coverage": contract["package_coverage"],
            "clauses": contract["clauses"],
        },
        "bill": {
            "bill_id": bill["bill_id"],
            "period_months": bill["period_months"],
            "billed_area_sqm": bill["billed_area_sqm"],
            "billed_unit_price": bill["billed_unit_price"],
            "approved_months": bill["approved_months"],
        },
        "lines": facts["lines"],
        "items": facts["items"],
        "item_ids": facts["item_ids"],
        "composition": facts["composition"],
        "totals": facts["totals"],
        "level": facts["level"],
        "verdict": facts["verdict"],
        "anchors": facts["anchors"],
        "counts": facts["counts"],
        "output_schema": {
            "summary": "string",
            "findings": [
                {
                    "item_id": "string",
                    "reason_code": "string",
                    "attribution": "string",
                    "amount_text": "string",
                    "action": "string",
                    "evidence": "string",
                    "note": "string",
                }
            ],
            "composition": [
                {
                    "part_key": "string",
                    "label": "string",
                    "explanation": "string",
                    "amount_text": "string",
                }
            ],
            "checks": ["string"],
            "risks": ["string"],
        },
    }
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                "下面是程序算出的物业费测算事实、疑点条目与账单构成，"
                "请只输出 JSON 对象，不要输出其他文字：\n"
                + json.dumps(payload, ensure_ascii=False, indent=2)
            ),
        },
    ]


def parse_envelope(payload: dict[str, Any]) -> str:
    try:
        choices = payload["choices"]
        content = choices[0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise ModelOutputError("response misses choices[0].message.content") from exc
    if not isinstance(content, str) or not content.strip():
        raise ModelOutputError("model content is empty")
    return content.strip()


def parse_output(content: str) -> dict[str, Any]:
    text = content.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 3 and lines[-1].strip().startswith("```"):
            text = "\n".join(lines[1:-1])
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ModelOutputError("model content is not a JSON object") from exc
    if not isinstance(data, dict):
        raise ModelOutputError("model output must be a JSON object")
    missing = [key for key in spec.OUTPUT_KEYS if key not in data]
    if missing:
        raise ModelOutputError(f"model output misses keys: {missing}")
    for key in ("findings", "composition", "checks", "risks"):
        if not isinstance(data[key], list):
            raise ModelOutputError(f"{key} must be an array")
    if not isinstance(data["summary"], str):
        raise ModelOutputError("summary must be a string")
    return data


def generate(config: ModelConfig, facts: dict[str, Any]) -> tuple[dict[str, Any], int]:
    transport = HttpTransport(config)
    raw = transport.post(build_messages(facts))
    output = parse_output(parse_envelope(raw))
    return output, transport.requests_made


def probe_model(config: ModelConfig | None = None) -> dict[str, Any]:
    """Send one minimal request to verify the runtime model configuration."""
    config = config or resolve_config()
    transport = HttpTransport(config)
    envelope = transport.post(
        [{"role": "user", "content": '只回复 {"status":"ok"}，不要输出其他文字。'}]
    )
    content = parse_envelope(envelope)
    return {"status": "ok", "detail": content[:80], "requests": transport.requests_made}