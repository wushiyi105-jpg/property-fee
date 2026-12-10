# 物业测算

测算+解释，透明化. This repository is an independent task tool for the "房产/建筑" domain, not a generic chat wrapper.

## Stage

Stage A: original repository skeleton. The runtime model path is not implemented yet. The CLI and Web entry points currently validate input, summarize deterministic facts, and emit a `model_pending` draft only. Stage B will add the real model call, confirmation, persistence, and export.

## Core model task

> 结合服务合同识别收费口径疑点并生成逐项说明

Formal artifact: 物业费构成与疑点说明

The model performs semantic judgement, evidence selection, attribution, routing, or generation. Amounts, ratios, thresholds, and eligibility are computed by code first and cannot be rewritten by the model. Missing model configuration, timeouts, invalid output, and unknown references keep an explicit failure state; they never fabricate success.

## Quick start

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
python -m property_fee intake --input examples/property-fee-case.json --out draft.json
uvicorn property_fee.iface.web:app --reload
```

## Author

Xiaomi · GitHub @wushiyi105-jpg · 17612850106
