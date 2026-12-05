#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Reproducibility: an exact rerun and a re-implemented guard benchmark, compared output by output.

Evidence note: /notes/same-pins-same-bytes-but-not-same-scores/

Two self-run checks, read from their result files and reduced to counts:
  1. Council Experiment A (whitepaper Experiment A): run2 repeated run1 of Council Experiment B in a
     fresh session with the same install recipe, pinned weights, prompts, seeds and batch order
     (expA.json: per-arm label differences and raw-output differences).
  2. A separately written scorer for the observed guard benchmark of merged PR #4827
     (replication_counts.csv: each published metric against the re-implementation's value).
No prompt or dataset text is read or written (the Turkish benchmark's licence is "other").

    python3 scripts/insights/reproducibility_same_pins.py --expa expA.json --replication replication_counts.csv \
        --out public/interop/insights/same-pins-same-bytes-but-not-same-scores-2026-12-02.json

Standard library only. Self-run, unsigned, not independent and not a GSPC measurement.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--expa", required=True)
    ap.add_argument("--replication", required=True)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    expa_raw = open(a.expa, "rb").read()
    rep_raw = open(a.replication, "rb").read()
    expa = json.loads(expa_raw)
    rep = list(csv.DictReader(rep_raw.decode("utf-8").splitlines()))

    calls = expa["raw_call_differs"]
    rerun = {
        "outputs_compared": sum(v["n"] for v in calls.values()),
        "outputs_differing": sum(v["differs"] for v in calls.values()),
        "by_call_type": {k: {"n": v["n"], "differing": v["differs"]} for k, v in sorted(calls.items())},
        "final_labels_changed_by_arm": {k: {"n": v["n"], "changed": v["items_label_differs"]}
                                        for k, v in sorted(expa.items()) if isinstance(v, dict) and "items_label_differs" in v},
    }
    assert rerun["outputs_compared"] == expa["calls_compared"]

    get = lambda scope, metric: next(r for r in rep if r["scope"] == scope and r["metric"] == metric)
    full = "turkish full/test (3372)"
    digests = [r for r in rep if "sha256" in r["metric"]]
    replication = {
        "published_metrics_compared": len(rep),
        "exact_match": sum(r["result"] == "EXACT MATCH" for r in rep),
        "mismatch": sum(r["result"] == "MISMATCH" for r in rep),
        "per_case_decisions_agreeing": int(get(full, "per-case decisions agreeing")["replication"]),
        "per_case_decisions": int(get(full, "per-case decisions agreeing")["pr4827"]),
        "confusion_matrix": {m: int(get(full, m)["replication"]) for m in ("tp", "fn", "tn", "fp")},
        "notinject_false_alarms": f'{get("NotInject (339)", "false_alarms")["replication"]} of 339',
        "score_digests": [{"metric": r["metric"], "scope": r["scope"], "result": r["result"]} for r in digests],
        "why_digests_differ": {
            "source": "replication report of 24 Nov 2026; drift measured over all 3,711 rows",
            "onnxruntime_1.32.0_vs_1.22.2_rows_whose_6dp_score_differs": 809,
            "batch_16_vs_batch_1_rows_whose_6dp_score_differs": 399,
            "threads_2_vs_8_rows_whose_6dp_score_differs": 0,
            "decision_flips_across_4_execution_variants": 0,
        },
        "portable_decision_digest": "024bfb85334b5b13dd1a0c87946e76b023216ce46eec641d59a85f28899a332f",
        "portable_decision_digest_rule": "sha256 of the JSON list of {i,label,prediction} over the 3,372 Turkish rows, sort_keys, compact separators",
    }
    out = {
        "schema": "csoai.insight.reproducibility-same-pins/0.1",
        "signed": False,
        "status": "UNSIGNED_SELF_RUN",
        "date": "2026-12-02",
        "inputs": {"expA.json_sha256": hashlib.sha256(expa_raw).hexdigest(),
                   "replication_counts.csv_sha256": hashlib.sha256(rep_raw).hexdigest()},
        "exact_rerun": {
            "what": "Council Experiment A: second Kaggle 2x T4 session, same vLLM 0.8.5 / torch 2.6.0 / transformers 4.51.3 recipe, pinned open-weight models, same prompts, seeds and batch order",
            "preregistration_branch": "https://github.com/CSOAI-ORG/councilof-ai/tree/research/council-experiment-prereg-20261124",
            **rerun,
        },
        "guard_benchmark_replication": {
            "what": "separately written scorer (tokenizers library, own padding and softmax) for the observed guard benchmark of merged PR #4827; pinned weights and dataset bytes verified by sha256",
            "pr": "https://github.com/CSOAI-ORG/councilof-ai/pull/4827",
            **replication,
        },
        "finding": "Pinned inputs reproduced every output byte for byte on a rerun, and every published decision under a re-implementation; published score digests did not reproduce, because 6-decimal scores move with the runtime version and batch padding.",
        "lesson": "Bind digests to decisions, not to rounded scores, and record library versions beside every digest.",
        "limits": [
            "Self-run by the same organisation on its own machines: not an independent or third-party replication.",
            "The rerun used one platform; other GPU types, engine versions and provider routes were not tested.",
            "Two onnxruntime versions were tried; neither reproduces the published digests, and other versions were not searched.",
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
