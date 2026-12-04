#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Weight lineage from sampled weights: what a similarity rule separated, and where it fails.

Evidence note: /notes/weight-similarity-finds-shared-ancestry-not-derivation/

Extends merged PR #4944 (range-read centre slices of safetensors tensors). Two self-run,
pre-registered studies, each read from its labelled pairs table and reduced to counts:
  * exploratory, 27 Nov 2026 (protocol sha256 8a8fbaf4...2588): threshold tau = maximum median-Pearson
    score over 9 calibration negatives, applied unchanged to 35 held-out pairs;
  * confirmatory, 2 Dec 2026 (protocol sha256 eebf003b...58a9): the post-hoc rule Stouffer Z > 3.7731,
    frozen after 27 Nov, applied unchanged to 45 new pairs, plus controls.
The tables carry model ids, pinned revisions, licences and statistics; no weights.

    python3 scripts/insights/weight_lineage_limits.py --pairs-27nov lineage_pairs.csv \
        --pairs-2dec lineage_confirm_pairs.csv \
        --out public/interop/insights/weight-similarity-finds-shared-ancestry-not-derivation-2026-12-02.json

Standard library only. Self-run, unsigned, not independent and not a GSPC measurement.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys

Z_RULE = 3.0902 * 1.221  # frozen 27 Nov (post hoc there), confirmatory 2 Dec


def load(path):
    raw = open(path, "rb").read()
    return raw, list(csv.DictReader(raw.decode("utf-8").splitlines()))


def rates(rows, called):
    pos = [r for r in rows if r["label"] == "1"]
    neg = [r for r in rows if r["label"] == "0"]
    return {"derivatives_called_derived": f"{sum(map(called, pos))} of {len(pos)}",
            "independent_called_derived": f"{sum(map(called, neg))} of {len(neg)}"}


def control(r, z_called, study):
    return {"study": study, "id": r["pair_id"], "class": r["pair_class"], "model_a": r["model_a"], "model_b": r["model_b"],
            "stouffer_z": round(float(r["stouffer_z"]), 2), "called_derived_at_z_rule": z_called(r)}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs-27nov", required=True)
    ap.add_argument("--pairs-2dec", required=True)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    raw1, p1 = load(a.pairs_27nov)
    raw2, p2 = load(a.pairs_2dec)
    zc = lambda r: float(r["stouffer_z"]) > Z_RULE

    cal = [r for r in p1 if r["split"] == "calibration"]
    tau = max(float(r["pearson"]) for r in cal if r["label"] == "0")
    held = [r for r in p1 if r["split"] == "heldout"]
    pc = lambda r: float(r["pearson"]) > tau
    fps = [r for r in held if r["label"] == "0" and pc(r)]
    neg_held_z = max(float(r["stouffer_z"]) for r in held if r["label"] == "0")
    pos_held_z = min(float(r["stouffer_z"]) for r in held if r["label"] == "1")

    prim = [r for r in p2 if r["split"] == "primary"]
    pos2 = [r for r in prim if r["label"] == "1"]
    neg2 = [r for r in prim if r["label"] == "0"]
    ctrl = [(r, "2026-12-02") for r in p2 if r["split"] == "control"] + \
           [(r, "2026-11-27") for r in p1 if r["pair_class"].startswith("permuted_child") or r["split"] == "exploratory"
            or r["pair_class"] == "exploratory_shared_init_check_POSTHOC"]

    out = {
        "schema": "csoai.insight.weight-lineage-limits/0.1",
        "signed": False,
        "status": "UNSIGNED_SELF_RUN_PREREGISTERED",
        "date": "2026-12-02",
        "builds_on": "https://github.com/CSOAI-ORG/councilof-ai/pull/4944",
        "inputs": {"lineage_pairs.csv_sha256": hashlib.sha256(raw1).hexdigest(),
                   "lineage_confirm_pairs.csv_sha256": hashlib.sha256(raw2).hexdigest()},
        "exploratory_27nov": {
            "protocol_sha256": "8a8fbaf4fde600772088ea572f40432fb6abd0f00e0a8721774e2e1874612588",
            "rule": "DERIVED iff median Pearson over aligned slices > tau, tau = maximum over the 9 calibration negatives",
            "tau": round(tau, 6),
            "calibration": rates(cal, pc),
            "heldout_preregistered_rule": rates(held, pc),
            "heldout_false_positive_class": sorted({r["pair_class"] for r in fps}),
            "heldout_preregistered_outcome": "NOT SUPPORTED: false-positive limit was 1 of 17",
            "heldout_z_rule_post_hoc": rates(held, zc),
            "heldout_lowest_derivative_z": round(pos_held_z, 1),
            "heldout_highest_independent_z": round(neg_held_z, 2),
        },
        "confirmatory_2dec": {
            "protocol_sha256": "eebf003b0a2ea087f59cba154e14b6eebdfbf1e74cc338a62698b71d581558a9",
            "rule": "DERIVED iff Stouffer Z of per-slice Fisher z > 3.7731 (frozen, not re-estimated)",
            "new_pairs": len(prim),
            **rates(prim, zc),
            "negatives_are": "cross-organisation, independently pre-trained models; almost all of different architecture",
            "lowest_derivative_z": round(min(float(r["stouffer_z"]) for r in pos2), 1),
            "highest_independent_z": round(max(float(r["stouffer_z"]) for r in neg2), 2),
            "old_median_pearson_rule_on_new_pairs": rates(prim, lambda r: float(r["pearson"]) > 0.00751296),
            "outcome": "CONFIRMED on this population",
        },
        "controls": [control(r, zc, study) for r, study in ctrl],
        "finding": "Sampled-weight similarity separated every declared derivative from unrelated models in both studies, but it measures shared weight ancestry: a free neuron permutation hides a derivative, and two runs from one random initialisation are called derived.",
        "limits": [
            "Same-architecture independent runs (different seeds, SmolLM-vs-SmolLM2-type pairs) are untested by the confirmation; that null is where the 27 Nov threshold failed.",
            "Labels rest on model-card declarations; pairs share models, so intervals treat dependent pairs as independent.",
            "Models up to about 0.6B parameters; distilled, re-initialised and shape-changing derivatives are out of reach.",
            "Self-run on one machine, unsigned, not replicated.",
        ],
        "not": "Measurement, not certification. Not a finding about any model's provenance or licence compliance.",
    }
    text = json.dumps(out, indent=2) + "\n"
    if a.out:
        open(a.out, "w", encoding="utf-8").write(text)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
