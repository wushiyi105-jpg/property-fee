# property-fee (物业测算)

Owner-side property fee review: **code computes the money, the model explains, gates guard**.

The formal artifact is a fee composition and doubt explanation sheet. The tool is not a chat
wrapper and does not bill residents on behalf of a property company.

## Stage

Stage B is complete. The runtime model really participates in the core task, while area, unit
price, months, amounts, composition and the review level are computed by code only.

1. Code computes `payable = gross area x contract unit price x min(billed months, prepaid cap)`.
2. Code compares the bill against the contract and produces five doubt kinds: area mismatch,
   unit price above contract, prepaid term over cap, duplicated package item, charge without
   basis. Blocking kinds: the first four; the last one is a reminder.
3. Code splits the declared total into five composition parts that add up exactly to the bill,
   so every yuan can be reconciled.
4. The model only writes: a per-item explanation that must quote the item anchor numbers, an
   owner-side check action with a verb and a number, and one explanation per composition part.
5. Twenty gates verify structure, exact item set, copied codes and amounts, totals, contract
   excerpt traceability, banned promises, action quality and a number whitelist.

## Sample (synthetic)

Bill `WYF-202611`: 89.60 sqm, grade B, contract price 2.10; billed at 107.80 sqm, 2.45 and
18 months for 5269.98 CNY.

- payable 2257.92, overpaid **3012.06 (57.2%)**
- six doubts: area 802.62, price 564.48, prepaid 1128.96, duplicate 240.00 + 180.00, no basis 96.00
- blocking 5, reminder 1, level **C: re-issue the bill**

## Quick start

```bash
pip install -e ".[dev]"
python -m property_fee intake --input examples/property-fee-case.json --out draft.json
export PROPERTY_FEE_MODEL_BASE_URL=http://127.0.0.1:8000/v1
export PROPERTY_FEE_MODEL_API_KEY=synthetic
export PROPERTY_FEE_MODEL_NAME=synthetic-model
python -m property_fee run --input examples/property-fee-case.json
uvicorn property_fee.iface.web:app --reload
```

Exit codes: 2 invalid input, 3 model not configured, 4 gate failure or tampered proof,
5 model call failure.

## Boundaries

Amounts, ratios and the level are never rewritten by the model. Explanations are reconciliation
material for owners, not a legal basis for refusing payment or filing a lawsuit. The sample is
synthetic; real use needs authorised data with region, effective date and source version.

## Author

Everett Lancaster · GitHub @wushiyi105-jpg · MarioBaber@outlook.com
