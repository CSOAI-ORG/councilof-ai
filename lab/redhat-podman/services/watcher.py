"""Watcher: captures what the lab observes on a timer, compares each capture with the previous one,
and writes a change record whenever a target's bytes change.

Targets:
1. The local model server identity (/props) so a silent model swap shows up.
2. The public Council of AI board, GET https://councilof.ai/api/gspc (read-only).
3. Any WATCH_EXTRA_URLS (comma separated), for example the lab's own scoreboard rows.

Files under /data/watch/:
  observations.jsonl   every capture (target, ok, sha256, bytes, observed_at)
  changes.jsonl        one record per change: target, old_sha256, new_sha256, old/new observed_at, summary
  last/<key>.json|.body the previous capture per target
Touch /data/watch/OBSERVE_NOW to force an immediate capture.
"""
from __future__ import annotations

import difflib
import hashlib
import json
import os
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import provider_watch_feed
from common import DATA, http_json, log, now, sha256_bytes, write_json

LLAMA = os.environ.get("LLAMA_URL", "http://model:8080")
PUBLIC = os.environ.get("WATCH_PUBLIC_URL", "https://councilof.ai/api/gspc")
EXTRA = [u.strip() for u in os.environ.get("WATCH_EXTRA_URLS", "").split(",") if u.strip()]
INTERVAL = int(os.environ.get("WATCH_INTERVAL", "300"))
WATCH = DATA / "watch"
FLAG = WATCH / "OBSERVE_NOW"


def key_for(target: str) -> str:
    return hashlib.sha256(target.encode()).hexdigest()[:16]


def _shape(v):
    if isinstance(v, list):
        return f"list[{len(v)}]"
    if isinstance(v, dict):
        return f"object[{len(v)}]"
    return json.dumps(v)[:40]


def summarize(old: bytes, new: bytes, limit: int = 6) -> str:
    """Short, human-readable description of what changed between two captures."""
    parts = [f"bytes {len(old)}->{len(new)}"]
    try:
        a, b = json.loads(old), json.loads(new)
    except Exception:
        a = b = None
    if isinstance(a, dict) and isinstance(b, dict):
        added = sorted(set(b) - set(a))
        removed = sorted(set(a) - set(b))
        changed = sorted(k for k in set(a) & set(b) if a[k] != b[k])
        if added:
            parts.append("added: " + ", ".join(added[:limit]))
        if removed:
            parts.append("removed: " + ", ".join(removed[:limit]))
        if changed:
            parts.append("changed: " + ", ".join(f"{k} ({_shape(a[k])}->{_shape(b[k])})" for k in changed[:limit]))
        if len(changed) > limit:
            parts.append(f"+{len(changed) - limit} more changed keys")
    elif isinstance(a, list) and isinstance(b, list):
        parts.append(f"list {len(a)}->{len(b)} items")
    else:
        ol = old.decode("utf-8", "replace").splitlines()
        nl = new.decode("utf-8", "replace").splitlines()
        diff = [d for d in difflib.unified_diff(ol, nl, lineterm="", n=0) if d[:1] in "+-" and d[:3] not in ("+++", "---")]
        parts.append(f"lines +{sum(d.startswith('+') for d in diff)} -{sum(d.startswith('-') for d in diff)}")
    return "; ".join(parts)


def compare_and_record(target: str, body: bytes, observed_at: str, watch_dir=None):
    """Compare with the previous capture of target. Returns the change record, or None if unchanged/first."""
    wd = watch_dir or WATCH
    k = key_for(target)
    meta_p, body_p = wd / "last" / f"{k}.json", wd / "last" / f"{k}.body"
    new_sha = sha256_bytes(body)
    rec = None
    if meta_p.exists():
        prev = json.loads(meta_p.read_text())
        if prev["sha256"] != new_sha:
            old = body_p.read_bytes() if body_p.exists() else b""
            rec = {"target": target, "old_sha256": prev["sha256"], "new_sha256": new_sha,
                   "old_observed_at": prev["observed_at"], "new_observed_at": observed_at,
                   "detected_at": now(), "summary": summarize(old, body)}
            with open(wd / "changes.jsonl", "a") as f:
                f.write(json.dumps(rec, sort_keys=True) + "\n")
            if watch_dir is None:  # live watcher: feed the provider-watch format and raise a local alert
                try:
                    provider_watch_feed.write_alert(rec, provider_watch_feed.export_change(rec))
                except Exception as e:
                    log("watcher", f"feed/alert failed: {type(e).__name__}: {e}")
    body_p.parent.mkdir(parents=True, exist_ok=True)
    body_p.write_bytes(body)
    write_json(meta_p, {"target": target, "sha256": new_sha, "observed_at": observed_at})
    return rec


def fetch(target: str) -> bytes:
    if target == "local-model":
        p = http_json(LLAMA + "/props", timeout=10)
        # llama.cpp picks a random media_marker per server process; it changes on every restart without the
        # model changing, so it is left out of the identity capture.
        p.pop("media_marker", None)
        return json.dumps(p, sort_keys=True).encode()
    req = urllib.request.Request(target, headers={"User-Agent": "csoai-lab-watcher/0.2 (+measurement lab)"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()


def observe_all():
    for target in ["local-model", PUBLIC, *EXTRA]:
        t = now()
        try:
            body = fetch(target)
            o = {"target": target, "ok": True, "bytes": len(body), "sha256": sha256_bytes(body), "observed_at": t}
            rec = compare_and_record(target, body, t)
        except Exception as e:
            o = {"target": target, "ok": False, "error": f"{type(e).__name__}: {getattr(e, 'code', '')}", "observed_at": t}
            rec = None
        with open(WATCH / "observations.jsonl", "a") as f:
            f.write(json.dumps(o, sort_keys=True) + "\n")
        log("watcher", json.dumps(o, sort_keys=True)[:200])
        if rec:
            log("watcher", "CHANGE " + json.dumps(rec, sort_keys=True)[:300])


def tail_jsonl(p, n=50):
    return [json.loads(x) for x in p.read_text().splitlines()[-n:]] if p.exists() else []


class Alerts(BaseHTTPRequestHandler):
    """Local alert endpoint (ClusterIP / localhost only). Read-only."""

    def do_GET(self):
        if self.path in ("/alerts", "/changes"):
            rows = tail_jsonl(WATCH / ("alerts.jsonl" if self.path == "/alerts" else "changes.jsonl"))
            b = json.dumps({"count_shown": len(rows), "items": rows}, indent=2, sort_keys=True).encode()
            code = 200
        elif self.path == "/health":
            b, code = b'{"ok":true}', 200
        else:
            b, code = b'{"error":"not found"}', 404
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def log_message(self, *a):
        pass


def main():
    threading.Thread(target=ThreadingHTTPServer(("0.0.0.0", 8093), Alerts).serve_forever, daemon=True).start()
    log("watcher", "alert endpoint on :8093 (/alerts, /changes)")
    WATCH.mkdir(parents=True, exist_ok=True)
    for _ in range(60):  # give the model server time to load before the first observation
        try:
            http_json(LLAMA + "/health", timeout=5)
            break
        except Exception:
            time.sleep(5)
    last = 0.0
    while True:
        forced = FLAG.exists()
        if forced or time.time() - last >= INTERVAL:
            if forced:
                FLAG.unlink(missing_ok=True)
                log("watcher", "forced capture (OBSERVE_NOW)")
            observe_all()
            last = time.time()
        time.sleep(1)


if __name__ == "__main__":
    main()
