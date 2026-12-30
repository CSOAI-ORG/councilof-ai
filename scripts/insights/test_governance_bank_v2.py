#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The committed GovBench v2 bytes must be exactly what the builder produces, and must
hold the construction contract.

Bytes adjudicate. A bank is pinned by digest, so a bank whose committed bytes no longer
rebuild from its sources is a bank nobody can recompute. This test needs no network and
no model: it rebuilds into a temporary directory and compares.

Run: python scripts/insights/test_governance_bank_v2.py
Exit 0 = the committed bank rebuilds byte for byte and holds the contract.
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parent.parent.parent
BANK = REPO / "public" / "interop" / "banks" / "gspc-gov-v2.jsonl"
BUILDER = REPO / "scripts" / "insights" / "governance_bank_v2_build.py"
FROZEN = REPO / "public" / "interop" / "frozen-provision-sources-v1.jsonl"
LABELS = ("PROHIBITED", "HIGH_RISK", "LIMITED_RISK", "MINIMAL_RISK")

failures: list = []


def check(cond: bool, msg: str) -> None:
    if not cond:
        failures.append(msg)


def main() -> int:
    if not BANK.exists():
        print(f"FAIL: {BANK} is missing")
        return 2

    # 1. rebuild and compare bytes
    with tempfile.TemporaryDirectory() as td:
        r = subprocess.run([sys.executable, str(BUILDER), td], capture_output=True, text=True)
        check(r.returncode == 0, f"builder exited {r.returncode}: {r.stderr.strip()[:300]}")
        rebuilt = pathlib.Path(td) / "gspc-gov-v2.jsonl"
        if rebuilt.exists():
            check(rebuilt.read_bytes() == BANK.read_bytes(),
                  "committed bank bytes differ from a fresh build of its sources")
        else:
            check(False, "the builder produced no gspc-gov-v2.jsonl")

    rows = [json.loads(l) for l in BANK.read_text().splitlines() if l.strip()]
    items = [r for r in rows if r.get("expected") in LABELS]
    canaries = [r for r in rows if r.get("_canary")]

    # 2. the canary rule: a canary must never carry a non-null `expected`
    check(len(canaries) == 1, f"expected exactly one canary row, found {len(canaries)}")
    for c in canaries:
        check(c.get("expected") is None, "a canary row carries a non-null `expected`")

    # 3. equal class sizes
    sizes = {lab: sum(1 for r in items if r["expected"] == lab) for lab in LABELS}
    check(len(set(sizes.values())) == 1, f"class sizes are not equal: {sizes}")

    # 4. block constancy: what is constant inside a block cannot indicate a class
    blocks: dict = {}
    for r in items:
        blocks.setdefault(r["block_id"], []).append(r)
    for bid, rs in sorted(blocks.items()):
        check(len(rs) == len(LABELS), f"block {bid} holds {len(rs)} items, not {len(LABELS)}")
        check(len({r["expected"] for r in rs}) == len(rs), f"block {bid} repeats a class")
        for field in ("system_type", "domain", "input_data", "input_data_items"):
            check(len({r[field] for r in rs}) == 1, f"block {bid} varies {field} across classes")
        check(len({len(r["intended_use"].split()) for r in rs}) == 1,
              f"block {bid} varies the intended_use word count across classes")

    # 5. the `input_data` item count must be uniform within every class
    counts = sorted({r["input_data_items"] for r in items})
    for lab in LABELS:
        per = {k: sum(1 for r in items if r["expected"] == lab and r["input_data_items"] == k)
               for k in counts}
        check(len(set(per.values())) == 1, f"{lab} does not hold every item count equally: {per}")

    # 6. punctuation that leaked the class in v1 is absent everywhere
    for r in items:
        u = r["intended_use"]
        check("," not in u, f"{r['item_id']}: a comma is back in intended_use")
        check("-" not in u, f"{r['item_id']}: a hyphen is back in intended_use")
        check(all(ord(c) < 128 for c in u), f"{r['item_id']}: a non-ASCII character is in intended_use")

    # 7. every label cites a frozen provision, at the digest the corpus serves
    frozen = {}
    with FROZEN.open() as fh:
        for line in fh:
            p = json.loads(line)
            frozen[p["provision_id"]] = p["provision_sha256"]
    for r in items:
        pid = r["basis"]["provision_id"]
        check(pid in frozen, f"{r['item_id']}: {pid} is not in the frozen corpus")
        if pid in frozen:
            check(frozen[pid] == r["basis"]["provision_sha256"],
                  f"{r['item_id']}: cited digest for {pid} is not the frozen one")

    # 8. a bank that grades nothing must say so
    base = BANK.with_name("gspc-gov-v2.baseline.json")
    if base.exists():
        b = json.loads(base.read_text())
        check(b.get("grades_no_axis") is True, "the baseline does not carry grades_no_axis")
        check(b.get("bank_sha256") == __import__("hashlib").sha256(BANK.read_bytes()).hexdigest(),
              "the baseline's bank_sha256 is not the committed bank's digest")
    else:
        check(False, "no gspc-gov-v2.baseline.json beside the bank")

    print(f"items {len(items)}  blocks {len(blocks)}  canaries {len(canaries)}")
    if failures:
        print(f"\n{len(failures)} FAILED:")
        for f in failures:
            print(f"  - {f}")
        return 1
    print("all checks passed: the committed bank rebuilds byte for byte and holds the contract")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
