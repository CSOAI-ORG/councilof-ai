#!/usr/bin/env python3
"""Build the two blank auditor sheets and ANSWER_KEY_COMMITMENT.md from committed files only.

    python3 make_packet.py            # writes into this folder; deterministic, byte-identical on rerun
    python3 make_packet.py --check    # rebuild in memory and compare with the files on disk

Sheets list the 80 E2 analysis-set sites in a seeded random order (different seed per sheet). They
carry no machine label, no stratum, no reserve flag and no site id: only an opaque site_key
(analyse_audit.site_key), the organisation name and country from the frozen list, and the entry URL.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import analyse_audit as AA  # noqa: E402

FROZEN = os.path.join(HERE, "..", "freeze", "e2_sites_frozen.csv")
FREEZE_TXT = os.path.join(HERE, "..", "freeze", "FREEZE.txt")
SEEDS = {"1": 202612051, "2": 202612052}
SHEET_NAME = "auditor_sheet_{}_blank.csv"
SOURCE_COMMIT = "554bc46572decd76ee6b0991dbb6a293133aadb4"
RESULTS_PATH = "research/experiments-v2/e2-public-trace-v03/results/e2_results_v030_20261203.csv"


def sites():
    rows, _ = AA.canonical_machine_table(AA.DEFAULT_RESULTS)
    by_host = {}
    with open(FROZEN, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            by_host[r["host"]] = r
    out = {}
    for r in rows:
        if r["site_id"] in out:
            continue
        fz = by_host.get(r["host"], {})
        out[r["site_id"]] = {"site_key": AA.site_key(r["site_id"]), "organisation": (fz.get("name") or "").strip(),
                             "country": (fz.get("country") or "").strip(), "entry_url": r["entry_url"]}
    return [out[k] for k in sorted(out)]


def sheet_bytes(n: str) -> bytes:
    order = sites()
    random.Random(SEEDS[n]).shuffle(order)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=AA.SHEET_COLUMNS, lineterminator="\n")
    w.writeheader()
    for i, s in enumerate(order, start=1):
        w.writerow({c: "" for c in AA.SHEET_COLUMNS} | s | {"row": i})
    return buf.getvalue().encode("utf-8")


def git_blob_sha(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def commitment_bytes(sheets: dict) -> bytes:
    rows, canon = AA.canonical_machine_table(AA.DEFAULT_RESULTS)
    with open(AA.DEFAULT_RESULTS, "rb") as f:
        res = f.read()
    n_sites = len({r["site_id"] for r in rows})
    counts = {}
    for r in rows:
        counts.setdefault(r["predicate"], {}).setdefault(r["outcome_strict"], 0)
        counts[r["predicate"]][r["outcome_strict"]] += 1
    L = ["# E2 blinded audit: answer-key commitment", "",
         "This file fixes the machine labels before any auditor starts. The key itself is not repeated here: it is",
         f"the results file already committed at `{SOURCE_COMMIT}` on this branch (`{RESULTS_PATH}`).",
         "analyse_audit.py rebuilds the canonical table from that file and stops if either hash below differs.", "",
         "## Hashes", "",
         f"- results_file_sha256: `{hashlib.sha256(res).hexdigest()}`",
         f"- results_file_git_blob_sha1: `{git_blob_sha(res)}`",
         f"- canonical_machine_label_table_sha256: `{hashlib.sha256(canon).hexdigest()}`",
         f"- frozen_site_list_sha256: `{AA.sha256_file(FROZEN)}`",
         f"- freeze_txt_sha256: `{AA.sha256_file(FREEZE_TXT)}`",
         f"- sheet_1_blank_sha256: `{hashlib.sha256(sheets['1']).hexdigest()}`",
         f"- sheet_2_blank_sha256: `{hashlib.sha256(sheets['2']).hexdigest()}`", "",
         "## Canonical machine-label table (definition)", "",
         "- Source rows: `in_analysis_set == True` and predicate in {cra-13-cvd, gdpr-13, gdpr-37}.",
         f"- Rows: {len(rows)} ({n_sites} sites x 3 predicates). Columns, in order: `{', '.join(AA.CANON_COLUMNS)}`.",
         "- `site_id` = `<stratum>/<role>/<order, 3 digits>`; rows sorted by (site_id, predicate).",
         "- UTF-8, comma-separated, minimal quoting (Python csv), `\\n` line ends, header row first.",
         "- Labels used for scoring: `outcome_strict` (primary); `outcome_asrun_broad` (sensitivity S3 only).", "",
         "| predicate | " + " | ".join(("DETECTED", "NOT_DETECTED_BY_METHOD", "UNREACHABLE", "BLOCKED")) + " |",
         "|---|---|---|---|---|"]
    for p in sorted(counts):
        L.append(f"| {p} | " + " | ".join(str(counts[p].get(k, 0)) for k in
                                         ("DETECTED", "NOT_DETECTED_BY_METHOD", "UNREACHABLE", "BLOCKED")) + " |")
    L += ["", "## Sheet order", "",
          f"- Each blank sheet lists the {n_sites} sites sorted by site_id, then shuffled with Python "
          "`random.Random(seed).shuffle`.",
          f"- sheet 1 seed: {SEEDS['1']}; sheet 2 seed: {SEEDS['2']}.",
          "- `site_key` = `S` + first 8 hex of sha256(`e2-audit-v1|` + site_id). It hides stratum and reserve status.",
          "- Rebuild and compare: `python3 make_packet.py --check`.", "",
          "The time of this commitment is the GitHub commit time of the commit that adds this file; no audit may start",
          "before it.", ""]
    return "\n".join(L).encode("utf-8")


def build():
    sheets = {n: sheet_bytes(n) for n in SEEDS}
    files = {SHEET_NAME.format(n): b for n, b in sheets.items()}
    files["ANSWER_KEY_COMMITMENT.md"] = commitment_bytes(sheets)
    return files


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--out", default=HERE)
    a = ap.parse_args(argv)
    files = build()
    bad = 0
    for name, data in files.items():
        path = os.path.join(a.out, name)
        if a.check:
            ok = os.path.exists(path) and open(path, "rb").read() == data
            print(("ok  " if ok else "DIFF"), name)
            bad += not ok
        else:
            with open(path, "wb") as f:
                f.write(data)
            print("wrote", name, hashlib.sha256(data).hexdigest())
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
