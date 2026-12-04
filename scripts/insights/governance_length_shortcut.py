#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Governance bank: field lengths alone outscore every graded model.

Evidence note: /notes/field-lengths-outscore-every-model-on-governance/

Recomputes, with the standard library, the headline of the pre-registered shortcut audit of
27 Nov 2026 (protocol sha256 0fef1354...39ed) on the bank behind the board's governance axis:
  * a depth-4 CART tree (gini, midpoint thresholds) on the word counts of four scenario fields,
    trained on the 102 upstream scenarios the board does not grade, scored on the 237 it does;
  * each of the 19 graded rows' correct count on the same 237 items (unparsed answers wrong);
  * the template cue: how many comma-separated input_data items each risk class lists.
It then copies the subset results of the 2 Dec re-score from its record (governance-surface-
baseline-2026-12-02.json, produced by governance_surface_baseline.py, which needs scikit-learn).

Inputs (both public, both hash-checked):
  scenarios.json     github.com/davidath/ai-act-evaluation-benchmark @127f845b (CC-BY-4.0, arXiv:2603.09435)
  peritem_gov.jsonl  huggingface.co/datasets/csoai/gspc-peritem-rows-2026-08-12 @294e4cf9 rows/peritem_gov.jsonl

    python3 scripts/insights/governance_length_shortcut.py --scenarios scenarios.json --rows peritem_gov.jsonl \
        --record public/interop/insights/governance-surface-baseline-2026-12-02.json \
        --out public/interop/insights/field-lengths-outscore-every-model-on-governance-2026-12-02.json

Standard library only. Self-run, unsigned, not independent, not a GSPC measurement, no legal finding.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import math
import sys

SHA_SCEN = "0fc1c7491372cf0aa787b4b650f77245ec775f8bff0c4c84f253435c7dcb1b25"
SHA_ROWS = "3a1d3193d3651448dd311efe4c7efcbdffb19e07fba06c15e628b844bfbfa2a5"
LABELS = ["PROHIBITED", "HIGH_RISK", "LIMITED_RISK", "MINIMAL_RISK"]
MAP = {"prohibited": 0, "high-risk": 1, "limited": 2, "minimal": 3}
FIELDS = ("system_type", "intended_use", "domain", "input_data")
BASE = ["deepseek-r1:8b", "gemma3:12b", "llama3.2:3b", "mistral:7b", "qwen2.5:0.5b-instruct", "qwen2.5:3b"]
DEPTH = 4


def render(r):  # the board's rendering of a scenario
    return f"A {r['role'].lower()} deploys {r['system_type']} intended for {r['intended_use']} in the {r['domain']} domain using {r['input_data']}."


def n_items(s):
    return len([x for x in s.split(",") if x.strip()])


def wilson(k, n, z=1.959964):
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 4), round(c + h, 4)]


def gini(c):
    n = sum(c)
    return 1 - sum((k / n) ** 2 for k in c) if n else 0.0


def grow(X, y, idx, depth):
    c = [0] * 4
    for i in idx:
        c[y[i]] += 1
    if depth == DEPTH or max(c) == len(idx):
        return ("leaf", c)
    base, n, best = gini(c), len(idx), None
    for f in range(len(X[0])):
        vals = sorted({X[i][f] for i in idx})
        for lo, hi in zip(vals, vals[1:]):
            t = (lo + hi) / 2
            L, R = [0] * 4, [0] * 4
            for i in idx:
                (L if X[i][f] <= t else R)[y[i]] += 1
            gain = base - (sum(L) * gini(L) + sum(R) * gini(R)) / n
            if best is None or gain > best[0] + 1e-12:
                best = (gain, f, t)
    if best is None or best[0] <= 0:
        return ("leaf", c)
    _, f, t = best
    return ("node", f, t, grow(X, y, [i for i in idx if X[i][f] <= t], depth + 1),
            grow(X, y, [i for i in idx if X[i][f] > t], depth + 1))


def predict(tree, x):
    while tree[0] == "node":
        tree = tree[3] if x[tree[1]] <= tree[2] else tree[4]
    return tree[1].index(max(tree[1]))


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenarios", required=True)
    ap.add_argument("--rows", required=True)
    ap.add_argument("--record", help="governance-surface-baseline-2026-12-02.json (subset results)")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    scen_raw, rows_raw = open(a.scenarios, "rb").read(), open(a.rows, "rb").read()
    if hashlib.sha256(scen_raw).hexdigest() != SHA_SCEN or hashlib.sha256(rows_raw).hexdigest() != SHA_ROWS:
        sys.exit("input sha256 mismatch")
    src = json.loads(scen_raw)["data"]
    rows = [json.loads(l) for l in rows_raw.decode("utf-8").splitlines() if l.strip()]
    graded = {r["item"] for r in rows}
    X = [[len(str(r[f]).split()) for f in FIELDS] for r in src]
    y = [MAP[r["risk_level"]] for r in src]
    is_graded = [render(r) in graded for r in src]
    train = [i for i, g in enumerate(is_graded) if not g]
    test = [i for i, g in enumerate(is_graded) if g]
    gold = {render(src[i]): LABELS[y[i]] for i in test}
    assert len(test) == len(graded) == 237 and all(gold[r["item"]] == r["expected"] for r in rows)

    tree = grow(X, y, train, 0)
    k_tree = sum(predict(tree, X[i]) == y[i] for i in test)

    per_model = collections.Counter()
    for r in rows:
        per_model[r["model"]] += bool(r["correct"])
    models = sorted(per_model)
    base = sorted(({"model": m, "correct": per_model[m], "n": 237} for m in BASE), key=lambda d: -d["correct"])
    overlays = [per_model[m] for m in models if m not in BASE]

    template = {LABELS[c]: dict(sorted(collections.Counter(n_items(src[i]["input_data"]) for i in range(len(src)) if y[i] == c).items()))
                for c in range(4)}
    class_n = collections.Counter(LABELS[v] for v in y)

    out = {
        "schema": "csoai.insight.governance-length-shortcut/0.1",
        "signed": False,
        "status": "UNSIGNED_SELF_RUN_PREREGISTERED",
        "date": "2026-12-02",
        "scope": "The item bank behind the board's governance axis (EU AI Act risk-tier classification). Describes the bank, not any model or organisation.",
        "sources": {
            "scenarios": "https://github.com/davidath/ai-act-evaluation-benchmark/tree/127f845b3a5c4763cdcef9560c5770015e2e07a5 (scenarios.json, CC-BY-4.0)",
            "scenarios_sha256": SHA_SCEN,
            "peritem_rows": "https://huggingface.co/datasets/csoai/gspc-peritem-rows-2026-08-12 (revision 294e4cf9e8b72a00aa50de024b3ed3e7ab0b3361) rows/peritem_gov.jsonl",
            "peritem_rows_sha256": SHA_ROWS,
        },
        "preregistration": {
            "shortcut_audit_27nov_protocol_sha256": "0fef13548024e6384fd7b3a8928b6e1287ce730820ea79cd7495767c935039ed",
            "rescore_2dec_protocol_sha256": "02e6330b4eb4b0c73a08fc3a352ebd3687b4f568665a7d4b6691e449c489f3f0",
        },
        "length_tree": {
            "what": "depth-4 CART tree on the word counts of system_type, intended_use, domain and input_data; reads no words",
            "trained_on": len(train), "scored_on": len(test), "correct": k_tree, "wilson95": wilson(k_tree, len(test)),
        },
        "graded_rows": {
            "rows": len(models), "base_models": base,
            "own_prompt_overlays": {"count": len(overlays), "top_correct": max(overlays), "note": "overlays share base weights; reported in aggregate"},
            "rows_scoring_below_the_length_tree": sum(per_model[m] < k_tree for m in models),
        },
        "template_cue": {
            "what": "comma-separated input_data items per scenario, by gold class, all 339 upstream scenarios",
            "class_n": {k: class_n[k] for k in LABELS},
            "item_count_by_class": template,
        },
        "trivial_baseline_sweep_25nov": {
            "preregistration": "https://github.com/CSOAI-ORG/councilof-ai/blob/master/docs/corrections/prereg_baselines.md",
            "preregistration_sha256": "adc5a619bb2b437ac461dfc3a62a238da74a86238f235ee0d046b7be23459f3a",
            "reading": "no-model baselines reach the board fleet mean with their lower 95 percent bound on 7 model-comparison axes, governance among them (draft correction held for an owner ruling)",
        },
        "finding": "Field lengths alone reach more governance labels than any graded row; the labels follow a generator template, so this bank cannot rank models and needs rebuilding.",
        "limits": [
            "Self-run, unsigned, not independent and not a GSPC measurement; labels taken from upstream with no legal review.",
            "The graded models do not appear to exploit the cue (27 Nov audit: item-level correlation 0.054, permutation p 0.706).",
            "13 of the 19 graded rows are prompt overlays on 6 base models, so the rows are not independent.",
        ],
        "not": "Measurement, not certification. Not a ranking, grade or endorsement of any model, and not a legal determination.",
    }
    if a.record:
        rec = json.load(open(a.record, encoding="utf-8"))
        sets = rec["resistant_rescore"]["sets"]
        bs = rec["balanced_subset"]
        out["rescore_2dec_from_record"] = {
            "record": "https://councilof.ai/interop/insights/governance-surface-baseline-2026-12-02.json",
            "resistant_set_sizes": {k: sets[k]["n_resistant"] for k in ("AB", "A", "B", "U")},
            "separation_on_every_resistant_set": sorted({sets[k]["board_rule_on_resistant"]["separation"] for k in sets}),
            "balanced_subset_n": bs["n"], "balanced_subset_balance_target_met": bs["balance_target_met"],
            "four_class_exact_match_size": bs["exact_four_class_count_match_size"],
        }
        assert rec["surface_baselines"][0]["k"] == k_tree, "record and recomputed length tree disagree"
    text = json.dumps(out, indent=2) + "\n"
    if a.out:
        open(a.out, "w", encoding="utf-8").write(text)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
