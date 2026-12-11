# AGENTS.md

本仓属于 `next40-20261210`，任务 ID `next40-27-property-fee-20261210`。

## 必读

1. `docs/PRODUCT_STANDARD.md`：立项与商用交付标准。
2. `docs/AI_CAPABILITIES.md`：本仓模型任务、规则边界与当前阶段。
3. `docs/BUILD_STATUS.md`：当前构建事实，不得把阶段 B 写成阶段 C 已完成。

## 工程入口

- CLI：`python -m property_fee run --input examples/property-fee-case.json`
- 改稿：`python -m property_fee revise --report-id PF-xxxx --patch '{"summary":"..."}'`
- 确认：`python -m property_fee confirm --report-id PF-xxxx`
- Web：`uvicorn property_fee.iface.web:app`
- 测试：`pytest -q`　静态检查：`ruff check .`
- 合成证据：`PROPERTY_FEE_SYNTHETIC_EVIDENCE=evidence/synthetic-http-evidence.json python scripts/synthetic_evidence.py`

## 硬约束

- 模型必须参与正式核心结果；规则只完成可复算硬事实，不能假装模型成功。
- 面积、单价、月数、金额、构成、等级不能被模型改写。
- 无 Key、超时、非法输出、门禁失败时保留失败状态和输入，不伪造成功。
- 不使用真实 Key 提交或截图；合成端点与真实模型效果分开记录。
- 不 fork、不导入第三方仓库历史、不复制成品改标。
