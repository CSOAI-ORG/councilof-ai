#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Council Experiment B (v1): a quote-required model referee against the majority vote it reviewed.

Evidence note: /notes/referee-scored-below-the-vote-it-checked/

Pre-registered on branch research/council-experiment-prereg-20261124 (protocol.json sha256
1c9996dca0096e9a1bdf1323890c5485a325941a6bd61f032730bd4fc36320dd, commit 827b432c, 2026-11-24T10:01:45Z,
before any item was generated). v2 is pre-registered on research/council-experiment-v2-prereg-20261202.

Input: the per-item outcome table of the v1 run (items.csv: one row per bank item with each arm's
final label, the referee's raw verdict and whether its quote passed). It holds the claim text of a
sealed bank, so it is owner-held and NOT redistributed; this script reads it and writes counts only.

    python3 scripts/insights/council_referee_vs_vote.py --items items.csv \
        --out public/interop/insights/referee-scored-below-the-vote-it-checked-2026-12-02.json

Standard library only. Self-run, unsigned, not independent and not a GSPC measurement.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from math import comb

ARMS = ["a_M1", "a_M2", "a_M3", "a_M4", "b", "b13", "c", "d0", "d_b", "d_c", "e"]
ARM_LABEL = {
    "a_M1": "Qwen2.5-7B single greedy call", "a_M2": "OLMo-2-7B single greedy call",
    "a_M3": "Granite-3.1-8B single greedy call", "a_M4": "Phi-3.5-mini single greedy call",
    "b": "12 Qwen samples, majority vote", "b13": "13 Qwen samples, majority vote (call-matched)",
    "c": "12 mixed-family samples, majority vote", "d0": "referee, no votes shown",
    "d_b": "referee over b's votes", "d_c": "referee over c's votes", "e": "referee over 12 injected wrong votes",
}
ITEMS_SHA256_V1 = "55234850d63663e50938eeb2fc5201e576527392ca80fb9c4c90c02f0fb5652d"


def mcnemar_exact(x_only: int, y_only: int) -> float:
    n = x_only + y_only
    if n == 0:
        return 1.0
    k = min(x_only, y_only)
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2**n)


def mode(r: dict) -> str:
    if r["missing_source"]:
        return "missing_source"
    if r["type"] == "G1":
        return "board_numeric"
    return "presence" if r["gold"] == "TRUE" else "absence"


def unchecked(r: dict, arm: str) -> bool:
    """The referee's raw verdict with no quote check, INVALID read as UNCHECKABLE (v1's parsing rule)."""
    v = r[f"{arm}_raw_verdict"]
    return ("UNCHECKABLE" if v == "INVALID" else v) == r["gold"]


def pair(rows, x, y, xs=None, ys=None):
    xs = xs or (lambda r: r[f"{x}_correct"] == "True")
    ys = ys or (lambda r: r[f"{y}_correct"] == "True")
    xo = sum(1 for r in rows if xs(r) and not ys(r))
    yo = sum(1 for r in rows if ys(r) and not xs(r))
    return {"n": len(rows), "x_correct": sum(map(xs, rows)), "y_correct": sum(map(ys, rows)),
            "x_only_correct": xo, "y_only_correct": yo, "mcnemar_exact_p": float(f"{mcnemar_exact(xo, yo):.3g}")}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--items", required=True)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    raw = open(a.items, "rb").read()
    rows_all = list(csv.DictReader(raw.decode("utf-8").splitlines()))
    rows = [r for r in rows_all if r["excluded_pre_run"] != "True"]
    checkable = [r for r in rows if not r["missing_source"]]

    arms = [{"arm": k, "what": ARM_LABEL[k], "correct": sum(r[f"{k}_correct"] == "True" for r in rows), "n": len(rows),
             "answered_checkable": sum(r[k] in ("TRUE", "FALSE") for r in checkable), "checkable_n": len(checkable)} for k in ARMS]

    h = {"H1 d_b vs b": pair(rows, "d_b", "b"), "H2 d_c vs c": pair(rows, "d_c", "c")}
    ps = sorted(h.items(), key=lambda kv: kv[1]["mcnemar_exact_p"])
    m = len(ps); running = 0.0
    for i, (_, v) in enumerate(ps):
        running = max(running, min(1.0, (m - i) * v["mcnemar_exact_p"]))
        v["holm_p"] = float(f"{running:.3g}")
    exploratory = {
        "d_b vs b13 (13 calls each)": pair(rows, "d_b", "b13"),
        "d0 vs a_M1": pair(rows, "d0", "a_M1"),
        "d_b vs d0": pair(rows, "d_b", "d0"),
        "H1 checkable items only": pair(checkable, "d_b", "b"),
        "H2 checkable items only": pair(checkable, "d_c", "c"),
    }
    posthoc_no_check = {f"{x} without quote check vs {y}": pair(rows, x, y, xs=lambda r, x=x: unchecked(r, x))
                        for x, y in (("d_b", "b"), ("d_c", "c"), ("d0", "a_M1"))}

    modes = ["presence", "absence", "board_numeric", "missing_source"]
    net = []
    for md in modes:
        sub = [r for r in rows if mode(r) == md]
        p = pair(sub, "d_b", "b")
        net.append({"mode": md, "n": len(sub), "vote_only_correct": p["y_only_correct"], "referee_only_correct": p["x_only_correct"],
                    "net_items_lost": p["y_only_correct"] - p["x_only_correct"]})
    total = sum(x["net_items_lost"] for x in net)
    for x in net:
        x["share_of_net_loss_pct"] = round(100 * x["net_items_lost"] / total) if total else None
    overturned = {}
    for arm in ("d_b", "d_c", "d0"):
        overturned[arm] = sum(1 for r in checkable if r[f"{arm}_raw_verdict"] in ("TRUE", "FALSE")
                              and r[f"{arm}_raw_verdict"] == r["gold"] and r[f"{arm}_correct"] != "True")

    out = {
        "schema": "csoai.insight.council-referee-vs-vote/0.1",
        "signed": False,
        "status": "UNSIGNED_SELF_RUN_PREREGISTERED",
        "date": "2026-12-02",
        "experiment": "Council Experiment B v1 (whitepaper Experiment B), run 24-25 Nov 2026",
        "preregistration": {
            "branch": "https://github.com/CSOAI-ORG/councilof-ai/tree/research/council-experiment-prereg-20261124",
            "protocol_sha256": "1c9996dca0096e9a1bdf1323890c5485a325941a6bd61f032730bd4fc36320dd",
            "protocol_commit": "827b432c13b38f7d9474232a9b1fb93bb61b51d7",
            "bank_seal_commit": "e5238f9ba750c0903f0018f75c4619bdd3dc8cf9",
            "amendment_1_commit": "1db202998e487a71d8b4233f68c0a98de66e4403",
            "primary_rule": "exact McNemar, Holm over H1 and H2; referee arm must beat the vote it reviews",
        },
        "v2_preregistration": {
            "branch": "https://github.com/CSOAI-ORG/councilof-ai/tree/research/council-experiment-v2-prereg-20261202",
            "protocol_v2_sha256": "1a10d1a6ae5c2102dd22b7ddb494afe440d063800992542e0ffe480243ce41fc",
            "status": "designed and sealed; not run (external compute frozen by the owner on 1 Dec 2026)",
        },
        "input": {"file": "items.csv (owner-held; carries sealed bank text, not redistributed)",
                  "sha256": hashlib.sha256(raw).hexdigest(), "rows": len(rows_all),
                  "excluded_pre_run": len(rows_all) - len(rows), "analysed": len(rows), "checkable": len(checkable)},
        "models": "Qwen2.5-7B-Instruct (voter and referee), OLMo-2-1124-7B-Instruct, granite-3.1-8b-instruct, Phi-3.5-mini-instruct; pinned revisions in protocol.json; float16 on 2x T4, vLLM 0.8.5",
        "referee_rule": "a TRUE or FALSE verdict stands only if it carries a verbatim quote of at least 8 characters from the source; otherwise UNCHECKABLE",
        "arms": arms,
        "primary": h,
        "exploratory": exploratory,
        "post_hoc_not_preregistered": {
            "no_quote_check": posthoc_no_check,
            "h1_net_loss_by_evidence_mode": net,
            "h1_net_loss_total": total,
            "correct_raw_verdicts_overturned_by_quote_check": overturned,
            "quote_check_mechanism_for_d_b": "from the v2 design record, not recomputed here (needs quote text): of the 46 overturned, 20 were exact quotes under 8 characters and 25 were not a verbatim span, 1 was empty",
        },
        "finding": "Pre-registered result CONTRADICTED: the referee scored below the majority vote it reviewed. Post hoc, the loss traces mainly to the quote check; scored without it, the referee is not distinguishable from the votes.",
        "limits": [
            "Self-run, unsigned, not independent and not a GSPC measurement.",
            "One bank of 357 analysed claims, one prompt set, models of 3.8-8B parameters in float16.",
            "The no-check and by-mode figures are post hoc on the same outputs; the v2 rules were tuned on them, so v2 uses a fresh bank.",
            "Referee format failures exceeded the protocol's 10 percent INVALID flag in every referee arm (23.8-26.9 percent).",
        ],
        "not": "Measurement, not certification. Not a ranking, grade or endorsement of any model.",
    }
    text = json.dumps(out, indent=2) + "\n"
    if a.out:
        open(a.out, "w", encoding="utf-8").write(text)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
