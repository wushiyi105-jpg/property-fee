# 物业测算 · property-fee

业主侧的物业费复核工具：**程序算钱，模型解释，门禁把关**。

本仓不做通用聊天壳，只解决一件事——拿到物业费账单，先按合同口径把应缴金额算清楚，
再逐条说明每一笔多收是怎么来的、该怎么核对。正式产物是《物业费构成与疑点说明》。

## 这一版做了什么

阶段 B 已完成：运行时模型真实参与核心任务，程序掌握全部面积、单价、月数、金额与等级。

1. **程序测算**：`应缴 = 建筑面积 × 合同单价 × min(计费月数, 预收上限)`；
   再把账单申报口径（计费面积、计费单价、预收月数、各收费行）与合同逐项对齐。
2. **五类疑点**（金额由程序算，模型不得改写）：
   - 面积口径不符：计费面积大于建筑面积（公摊重复计入）
   - 单价超合同：计费单价高于合同单价（并标注是否超服务等级指导价上限）
   - 预收超期：预收月数超过合同预收上限
   - 重复收费：包干项被再次单列
   - 无依据收费：合同未列明、也未经业主书面同意的项目
3. **五个构成分项**：按合同应缴部分 + 单价面积差额 + 预收超期部分 + 包干重复 + 无依据收费，
   分项合计严格等于申报总额，可直接对账。
4. **模型只做三件事**：逐条写收费口径说明（必带锚点数字）、写业主可执行的核对动作、
   为每个构成分项写解释。
5. **20 项门禁**：结构、条目集合严格相等、金额与编码照抄、总额与超付、合同原文回溯、
   禁用承诺话术、动作含动作词与数字、数字白名单（防编造）。

## 样例结果（合成数据）

样例账单 `WYF-202611`：建筑面积 89.60 平方米、服务等级 B、合同单价 2.10 元，
账单按 107.80 平方米、2.45 元、18 个月申报 5269.98 元。

- 应缴 2257.92 元，超付 **3012.06 元（57.2%）**
- 6 条疑点：面积 802.62、单价 564.48、预收 1128.96、重复 240.00 + 180.00、无依据 96.00
- 阻断 5 条、提醒 1 条，复核等级 **C：要求重新出账**
- 条目金额合计与超付金额一致（3012.06 元），不存在口径重叠

## 快速开始

```bash
python -m venv .venv
. .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

# 1. 只做输入校验，写 model_pending 草稿
python -m property_fee intake --input examples/property-fee-case.json --out draft.json

# 2. 需要模型环境变量（指向任意 OpenAI 兼容端点）
export PROPERTY_FEE_MODEL_BASE_URL=http://127.0.0.1:8000/v1
export PROPERTY_FEE_MODEL_API_KEY=synthetic
export PROPERTY_FEE_MODEL_NAME=synthetic-model

python -m property_fee run --input examples/property-fee-case.json
python -m property_fee history
python -m property_fee show --report-id PF-XXXXXXXXXXXX
python -m property_fee export --report-id PF-XXXXXXXXXXXX --out sheet.md
python -m property_fee revise --report-id PF-XXXXXXXXXXXX --patch '{"summary":"..."}'
python -m property_fee confirm --report-id PF-XXXXXXXXXXXX
python -m property_fee doctor
```

退出码：`2` 输入无效、`3` 模型未配置、`4` 门禁未通过 / 摘要被篡改、`5` 模型调用失败。

Web（`uvicorn property_fee.iface.web:app --reload`）：

| 方法 | 路径 | 作用 |
| --- | --- | --- |
| GET | `/` | 首页：KPI、最近核对单、处理流程 |
| POST | `/intake` | 输入校验，返回 model_pending 草稿 |
| POST | `/reports` | 完整跑测算 → 模型 → 门禁 → 成稿 |
| GET | `/reports` | 清单与汇总 |
| GET | `/reports/{id}` | 报告 JSON（含 payload、marks、facts 摘要） |
| GET | `/reports/{id}/page` | 核对单页面 |
| GET | `/reports/{id}/sheet` | Markdown 成稿 |
| POST | `/reports/{id}/edits` | 改稿（只允许五个输出键，自动升版并重跑门禁） |
| POST | `/reports/{id}/confirm` | 摘要复核后确认 |
| GET | `/sample` | 合成样例 |
| GET | `/healthz` | 健康检查 |

## 环境变量

`.env.example` 只列变量名，不提交真实值：

- `PROPERTY_FEE_MODEL_BASE_URL` / `PROPERTY_FEE_MODEL_API_KEY` / `PROPERTY_FEE_MODEL_NAME`
- `PROPERTY_FEE_MODEL_TIMEOUT`（默认 60 秒）
- `PROPERTY_FEE_DB`（默认 `build/property-fee.sqlite3`）
- `PROPERTY_FEE_SYNTHETIC_EVIDENCE`（合成证据落盘路径，仅 CI 与自检使用）

## 目录

```text
property_fee/
  domain/
    spec.py      五类疑点、五个构成分项、等级、20 项门禁 id、限额与禁用话术
    facts.py     面积/单价/预收复算、五类疑点裁量、构成拆分、数字白名单
    model.py     OpenAI 兼容单次 HTTP，四类显式异常
    gate.py      七族 20 项门禁
    render.py    8 节 Markdown 成稿
    store.py     SQLite 多版本（payload/facts/marks/proof/edits）
    engine.py    编排、report_id、proof、改稿与确认
  iface/         Typer CLI（8 命令）/ FastAPI（11 端点）
  templates/     首页与核对单页
examples/        合成账单与合同
scripts/         合成 HTTP 证据脚本
tests/           契约、事实、模型、门禁、流程
```

## 边界

- 面积、单价、月数、金额、等级全部由程序计算，模型只写说明与动作，不得改写。
- 产物用于业主核对收费口径，**不是拒付、退款或诉讼依据**，也不评价物业服务质量。
- 样例为虚构合成数据；正式使用须替换为真实授权数据，并标注地区、生效日期与来源版本。
- 服务等级指导价区间与预收上限按样例合同口径设定，只作核对参照。

## 作者

小米 · GitHub @wushiyi105-jpg · 17612850106
