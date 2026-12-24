"""GSPC measurement engine for the lab.

Reuses spaces/gspc-auto-measure/measurement.py (bank integrity, window, grader, receipt) unchanged.
Only the inference backend differs: a local llama.cpp server on CPU instead of ZeroGPU Transformers.
POST /measure {"sequence": int, "limit": int}  -> summary of a full csoai.gspc-auto-measure/2 receipt
"""
from __future__ import annotations

import json
import os
import platform
import sys
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

MEASURE_DIR = Path("/opt/lab/gspc-auto-measure")
sys.path.insert(0, str(MEASURE_DIR))
from measurement import BANKS, MODELS, PROTOCOL, load_bank, make_result, select_window, sha256  # noqa: E402

from common import DATA, http_json, log, source_revision, write_json  # noqa: E402

LLAMA = os.environ.get("LLAMA_URL", "http://model:8080")
LAB_MODEL = os.environ.get("LAB_MODEL_ID", "HuggingFaceTB/SmolLM2-1.7B-Instruct")
MODEL_REVISION = os.environ["LAB_MODEL_REVISION"]
GGUF = {k: os.environ.get(k, "") for k in ["GGUF_REPO", "GGUF_REVISION", "GGUF_FILE", "GGUF_SHA256"]}
LOCK = threading.Lock()
RUN_E2E_LOCK = threading.Lock()  # one scheduled pass at a time


def infer(prompt: str) -> dict:
    rendered, ids, raw = None, [], ""
    try:
        rendered = http_json(LLAMA + "/apply-template", {"messages": [{"role": "user", "content": prompt}]})["prompt"]
        r = http_json(LLAMA + "/completion", {"prompt": rendered, "n_predict": PROTOCOL["max_new_tokens"],
            "temperature": 0, "top_k": 1, "seed": 0, "cache_prompt": False, "return_tokens": True})
        ids = list(r.get("tokens") or [])
        raw = r.get("content", "")
        stop = r.get("stop_type") or ("eos" if r.get("stopped_eos") else "limit" if r.get("stopped_limit") else "none")
        reason = {"eos": "eos_token", "limit": "length"}.get(stop, "unknown")
        return {"answer": raw, "raw_output": raw, "rendered_prompt": rendered,
                "rendered_prompt_sha256": sha256(rendered), "output_token_ids": ids,
                "generated_tokens": len(ids), "stop_reason": reason,
                "stop_reason_source": "llama.cpp stop_type", "token_limit_reached": reason == "length",
                "error_type": None}
    except Exception as exc:  # typed failure, never graded as an answer
        return {"answer": "", "raw_output": raw, "error_type": type(exc).__name__, "rendered_prompt": rendered,
                "rendered_prompt_sha256": sha256(rendered) if rendered else None, "output_token_ids": ids,
                "generated_tokens": len(ids), "stop_reason": "error", "stop_reason_source": "exception",
                "token_limit_reached": None}


def measure(sequence: int, limit: int) -> dict:
    if MODELS[sequence % len(MODELS)] != LAB_MODEL:
        raise ValueError(f"sequence {sequence} rotates to {MODELS[sequence % len(MODELS)]}; this lab serves {LAB_MODEL} only")
    bank = BANKS[sequence % len(BANKS)]
    metadata, rows = load_bank(bank, root=MEASURE_DIR)
    offset, window = select_window(sequence, rows, bank)
    window = window[:max(1, min(limit, len(window)))]
    props = http_json(LLAMA + "/props", timeout=30)
    log("engine", f"measuring {LAB_MODEL} on {bank} seq={sequence} items={len(window)}")
    outputs = [infer(row["prompt"]) for row in window]
    runtime = {"backend": "llama.cpp llama-server, CPU, local container", "build_info": props.get("build_info"),
               "quantization": "Q4_K_M", **{k.lower(): v for k, v in GGUF.items()},
               "python": platform.python_version(), "base_image": "registry.access.redhat.com/ubi9/python-311",
               "protocol_note": "LAB VARIANT: GGUF Q4_K_M via llama.cpp on CPU, greedy. Not the bf16 Transformers protocol of the public Space; do not pool with Space results."}
    history = {"repo": "lab-local", "note": "Sequence chosen by the lab driver; not the public rotation store."}
    result = make_result(sequence, MODEL_REVISION, bank, metadata, window, offset, outputs,
                         datetime.now(timezone.utc).isoformat(), source_revision(), history, runtime)
    write_json(DATA / "results" / f"{result['run_id']}.json", result)
    log("engine", f"result run_id={result['run_id'][:16]} accuracy={result['accuracy']} hits={result['hits']}/{result['n_graded']} parse_rate={result['parse_rate']}")
    return result


class H(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        if self.path == "/health":
            try:
                http_json(LLAMA + "/health", timeout=5)
                return self._send(200, {"ok": True, "model": LAB_MODEL})
            except Exception as e:
                return self._send(503, {"ok": False, "model_server": type(e).__name__})
        self._send(404, {"error": "not found"})

    def do_POST(self):
        if self.path.split("?")[0] == "/run-e2e":
            # Scheduled pass (CronJob or manual trigger): same in-pod e2e, log kept on the lab volume.
            import contextlib, io
            from datetime import datetime, timezone
            import e2e_inpod
            q = self.path.split("?", 1)[1] if "?" in self.path else ""
            seqs = [int(x) for x in q.replace("seqs=", "").split(",") if x.strip().isdigit()] or [9]
            # No LOCK here: the e2e calls POST /measure, which takes LOCK itself (holding it here deadlocks).
            with RUN_E2E_LOCK:
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = e2e_inpod.main(seqs)
            text = buf.getvalue()
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            p = DATA / "e2e-runs" / f"scheduled-{stamp}.log"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
            body = text + f"log saved: e2e-runs/{p.name}\n"
            b = body.encode()
            self.send_response(200 if rc == 0 else 500); self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
            return
        if self.path != "/measure":
            return self._send(404, {"error": "not found"})
        try:
            req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0) or b"{}")
            with LOCK:
                r = measure(int(req.get("sequence", 3)), int(req.get("limit", 20)))
            summary = {k: r[k] for k in ["run_id", "model", "bank", "accuracy", "hits", "n_graded", "n_attempted", "parse_rate", "receipt_sha256"]}
            self._send(200, summary)
        except ValueError as e:
            self._send(400, {"error": str(e)})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    log("engine", f"listening :8090 model={LAB_MODEL} rev={MODEL_REVISION[:12]} source={source_revision()[:12]}")
    ThreadingHTTPServer(("0.0.0.0", 8090), H).serve_forever()
