"""Model client tests against a synthetic HTTP endpoint."""
from __future__ import annotations

import json
from typing import Any

import pytest

from property_fee.domain import spec
from property_fee.domain.model import (
    ModelConfig,
    ModelConfigError,
    ModelHTTPError,
    ModelOutputError,
    ModelTimeout,
    generate,
    parse_output,
)
from tests.fixture_model import envelope, valid_output


def _body(content: str) -> str:
    return json.dumps({"choices": [{"message": {"content": content}}]}, ensure_ascii=False)


def test_config_requires_all_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in (
        "PROPERTY_FEE_MODEL_BASE_URL",
        "PROPERTY_FEE_MODEL_API_KEY",
        "PROPERTY_FEE_MODEL_NAME",
    ):
        monkeypatch.delenv(key, raising=False)
    with pytest.raises(ModelConfigError):
        ModelConfig.from_env()


def test_config_from_env(model_env: Any) -> None:
    config = ModelConfig.from_env()
    assert config.model == "synthetic-model"
    assert config.timeout == 2.0
    assert config.base_url.endswith("/v1")


def test_generate_roundtrip(model_env: Any, sample_facts: dict[str, Any]) -> None:
    model_env.body = envelope(valid_output(sample_facts))
    output, requests = generate(ModelConfig.from_env(), sample_facts)
    assert requests == 1
    assert set(output) == set(spec.OUTPUT_KEYS)
    sent = model_env.requests[0]
    assert sent["model"] == "synthetic-model"
    assert sent["temperature"] == 0.2
    user_message = sent["messages"][1]["content"]
    assert "output_schema" in user_message
    assert "item_ids" in user_message


def test_http_error(model_env: Any, sample_facts: dict[str, Any]) -> None:
    model_env.status = 500
    with pytest.raises(ModelHTTPError):
        generate(ModelConfig.from_env(), sample_facts)


def test_timeout(model_env: Any, sample_facts: dict[str, Any]) -> None:
    model_env.delay = 3.0
    with pytest.raises(ModelTimeout):
        generate(ModelConfig.from_env(), sample_facts)


def test_unreachable_endpoint(sample_facts: dict[str, Any], monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("PROPERTY_FEE_MODEL_BASE_URL", "http://127.0.0.1:1/v1")
    monkeypatch.setenv("PROPERTY_FEE_MODEL_API_KEY", "synthetic-key")
    monkeypatch.setenv("PROPERTY_FEE_MODEL_NAME", "synthetic-model")
    monkeypatch.setenv("PROPERTY_FEE_MODEL_TIMEOUT", "1")
    with pytest.raises(ModelHTTPError):
        generate(ModelConfig.from_env(), sample_facts)


def test_body_is_not_json(model_env: Any, sample_facts: dict[str, Any]) -> None:
    model_env.body = "not json at all"
    with pytest.raises(ModelOutputError):
        generate(ModelConfig.from_env(), sample_facts)


def test_envelope_missing_choices(model_env: Any, sample_facts: dict[str, Any]) -> None:
    model_env.body = json.dumps({"id": "x"})
    with pytest.raises(ModelOutputError):
        generate(ModelConfig.from_env(), sample_facts)


def test_empty_content(model_env: Any, sample_facts: dict[str, Any]) -> None:
    model_env.body = _body("   ")
    with pytest.raises(ModelOutputError):
        generate(ModelConfig.from_env(), sample_facts)


def test_fenced_json_is_accepted(sample_facts: dict[str, Any]) -> None:
    payload = json.dumps(valid_output(sample_facts), ensure_ascii=False)
    parsed = parse_output("```json\n" + payload + "\n```")
    assert parsed["summary"] == valid_output(sample_facts)["summary"]


def test_missing_keys_rejected() -> None:
    with pytest.raises(ModelOutputError):
        parse_output(json.dumps({"summary": "只有摘要"}))


def test_findings_must_be_list(sample_facts: dict[str, Any]) -> None:
    output = valid_output(sample_facts)
    output["findings"] = {}
    with pytest.raises(ModelOutputError):
        parse_output(json.dumps(output, ensure_ascii=False))


def test_summary_must_be_string(sample_facts: dict[str, Any]) -> None:
    output = valid_output(sample_facts)
    output["summary"] = ["不是字符串"]
    with pytest.raises(ModelOutputError):
        parse_output(json.dumps(output, ensure_ascii=False))
