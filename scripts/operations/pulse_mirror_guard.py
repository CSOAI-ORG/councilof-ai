#!/usr/bin/env python3
"""Fail-closed pre-publish guard for GSPC Pulse Hugging Face mirror (`csoai/gspc-pulse`).

Exits with status 2 (retaining diagnostics while blocking `--publish`) whenever the latest
pulse observation reflects an empty/unparsed sweep (e.g. provider HTTP 402/403 credit exhaustion,
0 measured board axes, or 0 parsed providers).
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
from typing import Any, Dict


def evaluate_pulse_tail(latest_doc: Dict[str, Any], tail_row: Dict[str, Any]) -> Dict[str, Any]:
    latest = latest_doc.get("latest") if isinstance(latest_doc.get("latest"), dict) else {}
    board = tail_row.get("board") if isinstance(tail_row.get("board"), dict) else (latest.get("board") or {})
    measured = board.get("measured")
    slots = board.get("slots")

    if not isinstance(measured, int) or measured <= 0:
        return {"ok": False, "exit_code": 2, "reason": "ZERO_MEASURED_BOARD_AXES", "measured": measured}
    if isinstance(slots, int) and slots <= 0:
        return {"ok": False, "exit_code": 2, "reason": "ZERO_BOARD_SLOTS", "slots": slots}

    # Explicit provider HTTP 402/403 / zero-parsed-provider guard when sweep telemetry is present
    sweep = tail_row.get("sweep") if isinstance(tail_row.get("sweep"), dict) else {}
    if "parsed_providers" in sweep and int(sweep.get("parsed_providers") or 0) <= 0:
        return {"ok": False, "exit_code": 2, "reason": "ZERO_PARSED_PROVIDERS_HTTP_402_403"}

    return {"ok": True, "exit_code": 0, "measured": measured, "slots": slots}


def main() -> int:
    ap = argparse.ArgumentParser(description="Fail-closed guard before mirroring GSPC pulse to Hugging Face.")
    ap.add_argument("--pulse-dir", required=True, help="Directory containing latest.json and pulse.jsonl")
    args = ap.parse_args()

    pdir = pathlib.Path(args.pulse_dir)
    latest_path = pdir / "latest.json"
    jsonl_path = pdir / "pulse.jsonl"
    if not latest_path.is_file() or not jsonl_path.is_file():
        print("PULSE_GUARD_HOLD: missing latest.json or pulse.jsonl", file=sys.stderr)
        return 2

    latest_doc = json.loads(latest_path.read_text(encoding="utf-8"))
    lines = [ln for ln in jsonl_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if not lines:
        print("PULSE_GUARD_HOLD: empty pulse.jsonl", file=sys.stderr)
        return 2

    tail_row = json.loads(lines[-1])
    verdict = evaluate_pulse_tail(latest_doc, tail_row)
    print(json.dumps(verdict))
    return int(verdict["exit_code"])


if __name__ == "__main__":
    sys.exit(main())
