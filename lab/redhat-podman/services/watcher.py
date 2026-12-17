"""Watcher: records what the lab observes, on a timer, append-only.

1. The local model server's identity (/props build + model path) so a silent model swap shows up.
2. The public Council of AI board, GET https://councilof.ai/api/gspc (read-only): status, bytes, sha256.
"""
from __future__ import annotations

import json
import os
import time
import urllib.request

from common import DATA, http_json, log, now, sha256_bytes

LLAMA = os.environ.get("LLAMA_URL", "http://model:8080")
PUBLIC = os.environ.get("WATCH_PUBLIC_URL", "https://councilof.ai/api/gspc")
INTERVAL = int(os.environ.get("WATCH_INTERVAL", "300"))


def observe() -> list[dict]:
    obs = []
    try:
        p = http_json(LLAMA + "/props", timeout=10)
        obs.append({"target": "local-model", "ok": True, "build_info": p.get("build_info"),
                    "model_path": p.get("model_path"), "props_sha256": sha256_bytes(json.dumps(p, sort_keys=True).encode())})
    except Exception as e:
        obs.append({"target": "local-model", "ok": False, "error": type(e).__name__})
    try:
        req = urllib.request.Request(PUBLIC, headers={"User-Agent": "csoai-lab-watcher/0.1 (+measurement lab)"})
        with urllib.request.urlopen(req, timeout=20) as r:
            b = r.read()
            obs.append({"target": PUBLIC, "ok": True, "status": r.status, "bytes": len(b), "sha256": sha256_bytes(b),
                        "content_type": r.headers.get("Content-Type")})
    except Exception as e:
        obs.append({"target": PUBLIC, "ok": False, "error": f"{type(e).__name__}: {getattr(e, 'code', '')}"})
    return obs


def main():
    out = DATA / "watch" / "observations.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    for _ in range(60):  # give the model server time to load before the first observation
        try:
            http_json(LLAMA + "/health", timeout=5)
            break
        except Exception:
            time.sleep(5)
    while True:
        for o in observe():
            o["observed_at"] = now()
            with open(out, "a") as f:
                f.write(json.dumps(o, sort_keys=True) + "\n")
            log("watcher", json.dumps(o, sort_keys=True)[:220])
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
