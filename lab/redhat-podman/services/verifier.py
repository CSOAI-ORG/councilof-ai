"""Verify + receiver. Uses harness/gspc-top100/verify_card.py unchanged (three states: VALID/INVALID/UNCHECKABLE).

- Background: verifies every card in /data/cards and writes /data/verdicts/<run>.json.
- POST /receive: accepts a card from anyone, verifies it, stores it under /data/received with its verdict.
"""
from __future__ import annotations

import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, "/opt/lab/verify")
from verify_card import verify_signed_card_with_did_doc  # noqa: E402

from common import DATA, log, now, sha256_bytes, sha256_file, write_json  # noqa: E402

VERIFIER = Path("/opt/lab/verify/verify_card.py")
VERIFIER_SHA = sha256_file(VERIFIER)


def did_doc():
    p = DATA / "keys" / "did-TEST.json"
    return json.loads(p.read_text()) if p.exists() else {}


def check(blob: bytes) -> dict:
    state, reason = verify_signed_card_with_did_doc(blob, did_doc())
    return {"state": state, "reason": reason, "checked_at": now(),
            "verifier": "harness/gspc-top100/verify_card.py", "verifier_sha256": VERIFIER_SHA,
            "trust_root": "lab TEST DID doc (did:web:lab.invalid); not the production did:web:csoai.org"}


def loop():
    while True:
        for p in sorted((DATA / "cards").glob("*.card.json")):
            out = DATA / "verdicts" / p.name.replace(".card.json", ".json")
            if out.exists() and out.stat().st_mtime >= p.stat().st_mtime:
                continue
            blob = p.read_bytes()
            v = {"card_id": json.loads(blob).get("id"), **check(blob)}
            write_json(out, v)
            log("verifier", f"card {str(v['card_id'])[:16]} -> {v['state']} ({v['reason']})")
        time.sleep(3)


class H(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        self._send(200 if self.path == "/health" else 404, {"ok": self.path == "/health"})

    def do_POST(self):
        if self.path != "/receive":
            return self._send(404, {"error": "not found"})
        blob = self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0)
        v = check(blob)
        digest = sha256_bytes(blob)
        write_json(DATA / "received" / f"{digest}.json", {"received_at": now(), "blob_sha256": digest, "verdict": v,
                                                         "blob": blob.decode("utf-8", "replace")})
        log("receiver", f"received blob {digest[:16]} -> {v['state']} ({v['reason']})")
        self._send(200, {"blob_sha256": digest, **v})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    threading.Thread(target=loop, daemon=True).start()
    log("verifier", f"listening :8092 verifier_sha256={VERIFIER_SHA[:16]}")
    ThreadingHTTPServer(("0.0.0.0", 8092), H).serve_forever()
