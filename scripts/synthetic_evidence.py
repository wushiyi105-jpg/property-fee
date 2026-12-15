"""Synthetic HTTP evidence for the property-fee composition sheet.

Spins a local OpenAI-compatible stub, runs the full pipeline against the sample
case and prints the report id, gate result and evidence size.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from property_fee.domain.engine import load_case, run_report  # noqa: E402
from property_fee.domain.facts import build_facts  # noqa: E402
from property_fee.domain.model import ModelConfig  # noqa: E402
from property_fee.domain.store import SheetStore  # noqa: E402
from tests.fixture_model import valid_output  # noqa: E402


def _envelope(facts: dict) -> bytes:
    content = json.dumps(valid_output(facts), ensure_ascii=False)
    payload = {"choices": [{"message": {"role": "assistant", "content": content}}]}
    return json.dumps(payload, ensure_ascii=False).encode("utf-8")


def _handler(body: bytes) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            self.rfile.read(length)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args: object) -> None:
            return None

    return Handler


def main() -> int:
    case = load_case(ROOT / "examples" / "property-fee-case.json")
    facts = build_facts(case)
    server = ThreadingHTTPServer(("127.0.0.1", 0), _handler(_envelope(facts)))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_port}/v1"
    config = ModelConfig(base_url=base_url, api_key="synthetic", model="synthetic-model")
    try:
        with tempfile.TemporaryDirectory() as tmp:
            store = SheetStore(Path(tmp) / "evidence.sqlite3")
            try:
                record, gate = run_report(case, config=config, store=store)
            finally:
                store.close()
    finally:
        server.shutdown()
        server.server_close()

    target = os.environ.get("PROPERTY_FEE_SYNTHETIC_EVIDENCE", "").strip()
    size = Path(target).stat().st_size if target and Path(target).exists() else 0
    print(f"report_id={record['report_id']}")
    print(f"gate={gate['passed']} checks={gate['checks_count']} failed={gate['failed']}")
    print(f"item_ids={','.join(record['facts']['item_ids'])}")
    print(f"level={record['facts']['level']} overpay={record['facts']['totals']['overpay']}")
    print(f"sheet_bytes={len(record['markdown'].encode('utf-8'))}")
    print(f"evidence_bytes={size}")
    return 0 if gate["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
