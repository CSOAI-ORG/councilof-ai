"""Scoreboard: renders lab cards with their verify state. Unverified or INVALID cards are shown as such, never as LIVE."""
from __future__ import annotations

import html
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from common import DATA, TEST_LABEL, log


def rows():
    out = []
    for p in sorted((DATA / "cards").glob("*.card.json")):
        c = json.loads(p.read_text())
        b = c["body"]
        vp = DATA / "verdicts" / p.name.replace(".card.json", ".json")
        v = json.loads(vp.read_text()) if vp.exists() else {"state": "UNCHECKABLE", "reason": "not yet verified"}
        out.append({"model": b["model"], "bank": b["bank"], "accuracy": b["accuracy"], "hits": b["hits"],
                    "n_graded": b["n_graded"], "n_attempted": b["n_attempted"], "parse_rate": b["parse_rate"],
                    "card_id": c["id"], "run_id": b["run_id"], "signed_at": c.get("signed_at"),
                    "verify": v["state"], "verify_reason": v.get("reason"), "test_only": c.get("test_only", False)})
    return out


def watch_tail(n=4):
    p = DATA / "watch" / "observations.jsonl"
    return [json.loads(x) for x in p.read_text().splitlines()[-n:]] if p.exists() else []


PAGE = """<!doctype html><meta charset=utf-8><title>Council of AI lab scoreboard (TEST)</title>
<style>body{{background:#f6f1e6;color:#1b1b1b;font:15px/1.45 Georgia,serif;margin:2rem auto;max-width:72rem;padding:0 1rem}}
table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid #1b1b1b33;padding:.35rem .5rem;text-align:left}}
.b{{border:2px solid #1b1b1b;padding:.5rem .8rem;margin:1rem 0}}code{{font-size:12px}}</style>
<h1>Council of AI &mdash; measurement lab scoreboard</h1>
<div class=b><b>{label}</b><br>We measure. We do not certify. Lab cards are signed with a local TEST key and are not CSOAI board entries.</div>
<table><tr><th>Model</th><th>Bank</th><th>Accuracy (graded)</th><th>Parse rate</th><th>Verify</th><th>Card id</th><th>Signed</th></tr>{trs}</table>
<h2>Watcher (latest)</h2><pre>{watch}</pre>"""


class H(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype):
        b = body.encode()
        self.send_response(code); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        if self.path == "/health":
            return self._send(200, '{"ok":true}', "application/json")
        if self.path == "/api/scoreboard?only=rows":
            return self._send(200, json.dumps({"label": TEST_LABEL, "rows": rows()}, indent=2, sort_keys=True), "application/json")
        if self.path == "/api/scoreboard":
            return self._send(200, json.dumps({"label": TEST_LABEL, "rows": rows(), "watch": watch_tail()}, indent=2), "application/json")
        if self.path == "/":
            trs = "".join(
                f"<tr><td>{html.escape(r['model'])}</td><td>{html.escape(r['bank'])}</td>"
                f"<td>{r['accuracy']} ({r['hits']}/{r['n_graded']})</td><td>{r['parse_rate']}</td>"
                f"<td><b>{r['verify']}</b></td><td><code>{r['card_id'][:16]}</code></td><td>{r['signed_at']}</td></tr>"
                for r in rows()) or "<tr><td colspan=7>UNMEASURED: no cards yet</td></tr>"
            watch = html.escape("\n".join(json.dumps(w, sort_keys=True) for w in watch_tail()))
            return self._send(200, PAGE.format(label=TEST_LABEL, trs=trs, watch=watch), "text/html; charset=utf-8")
        self._send(404, "not found", "text/plain")

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    log("scoreboard", "listening :8091")
    ThreadingHTTPServer(("0.0.0.0", 8091), H).serve_forever()
