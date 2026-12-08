#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Weight-file label drift: one model, two official weight files, compared one change at a time.

Evidence note: /notes/one-model-two-weight-files-different-labels/

A self-run, pre-registered factorial on Qwen2.5-0.5B-Instruct (pre-registration sha256
0505466ff55ce3c312986857eb51ceeb4d1369c175e9d15e6e29d2f5882d9d88, sealed 2026-12-04T06:33:35Z, before any
model output). 26 configurations x 420 public DBpedia-14 items, local CPU, greedy decoding. This script
reads the per-item rows (one row per item x configuration: parsed label, correctness, prompt and token-id
sha256) and reduces them to counts: labels changed and exact McNemar tests for the 32 planned
single-factor contrasts, Holm-corrected, plus the rerun checks. It then cross-checks every count against
the sealed analysis output and stops if any differs. No bank text and no model output text is written.

    python3 scripts/insights/weight_file_label_drift.py --per-item runtime_drift_per_item_results.csv \
        --analysis runtime_drift_results.json \
        --out public/interop/insights/one-model-two-weight-files-different-labels-2026-12-05.json

    # verifier: recompute the note's headline numbers from the published record alone
    python3 scripts/insights/weight_file_label_drift.py \
        --verify public/interop/insights/one-model-two-weight-files-different-labels-2026-12-05.json \
        [--notes client/src/data/evidence-notes.json]

Standard library only. Self-run, unsigned, not independent and not a GSPC measurement.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys

NOTE_ID = "one-model-two-weight-files-different-labels"
N_ITEMS = 420
WRAPPERS = ("SYS", "NOSYS", "RAW")
CELLS = ("HF-st-fp32", "HF-st-bf16", "HF-st-fp16", "LC-st-f32", "LC-st-f16", "LC-off-f16", "LC-off-q8")
LEGEND = {
    "HF": "Hugging Face transformers on CPU", "LC": "llama.cpp through llama-cpp-python on CPU",
    "st": "weights are the safetensors values (for llama.cpp: a GGUF built from them)",
    "off": "weights are the official GGUF file",
    "fp32/bf16/fp16": "whole model cast to that type in transformers",
    "f32/f16/q8": "weight storage type of the GGUF",
    "SYS": "chat template with the model's default system prompt", "NOSYS": "chat template, no system turn",
    "RAW": "no chat template (plain completion)",
    "rep": "same settings, fresh process", "thr1": "1 thread, not 4",
}


def planned_contrasts():
    out = []
    for w in WRAPPERS:
        out.append(("runtime", f"HF-st-fp32-{w}", f"LC-st-f32-{w}"))
        out.append(("weight_file", f"LC-st-f16-{w}", f"LC-off-f16-{w}"))
        out.append(("precision", f"HF-st-fp32-{w}", f"HF-st-bf16-{w}"))
        out.append(("precision", f"HF-st-fp32-{w}", f"HF-st-fp16-{w}"))
        out.append(("precision", f"LC-st-f32-{w}", f"LC-st-f16-{w}"))
        out.append(("precision", f"LC-off-f16-{w}", f"LC-off-q8-{w}"))
    for c in CELLS:
        for other in ("NOSYS", "RAW"):
            out.append(("wrapper", f"{c}-SYS", f"{c}-{other}"))
    return out


RERUNS = (("rerun", "HF-st-fp32-SYS", "HF-st-fp32-SYS-rep"), ("rerun", "LC-off-f16-SYS", "LC-off-f16-SYS-rep"),
          ("threads_4_vs_1", "HF-st-fp32-SYS", "HF-st-fp32-SYS-thr1"), ("threads_4_vs_1", "LC-off-f16-SYS", "LC-off-f16-SYS-thr1"))


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar test: binomial(b + c, 1/2) on the discordant pairs."""
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(min(b, c) + 1))
    return min(1.0, 2 * tail / 2 ** n)


def holm(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    adj, run = [0.0] * len(ps), 0.0
    for rank, i in enumerate(order):
        run = max(run, (len(ps) - rank) * ps[i])
        adj[i] = min(1.0, run)
    return adj


def headline_from(rec: dict) -> dict:
    """The numbers the note states, recomputed from the record's own tables."""
    con = rec["planned_contrasts"]
    cfg = {c["config"]: c for c in rec["configurations"]}
    by = lambda f: [c for c in con if c["factor"] == f]
    wf = {c["config_b"].rsplit("-", 1)[1]: c for c in by("weight_file")}
    rt = {c["config_b"].rsplit("-", 1)[1]: c for c in by("runtime")}
    main = [c for c in rec["configurations"] if c["role"] == "main"]
    return {
        "items": rec["bank"]["items"],
        "weight_file_labels_changed_by_wrapper": {w: wf[w]["labels_changed"] for w in WRAPPERS},
        "weight_file_labels_changed_min": min(c["labels_changed"] for c in by("weight_file")),
        "weight_file_labels_changed_max": max(c["labels_changed"] for c in by("weight_file")),
        "runtime_labels_changed_by_wrapper": {w: rt[w]["labels_changed"] for w in WRAPPERS},
        "runtime_labels_changed_max": max(c["labels_changed"] for c in by("runtime")),
        "rerun_and_thread_checks": len(rec["rerun_checks"]),
        "rerun_and_thread_labels_changed_max": max(c["labels_changed"] for c in rec["rerun_checks"]),
        "default_prompt_correct_safetensors_values": cfg["LC-st-f16-SYS"]["correct"],
        "default_prompt_correct_official_gguf": cfg["LC-off-f16-SYS"]["correct"],
        "default_prompt_right_on_safetensors_values_alone": wf["SYS"]["a_right_b_wrong"],
        "default_prompt_right_on_official_gguf_alone": wf["SYS"]["a_wrong_b_right"],
        "default_prompt_difference_significant_after_holm": wf["SYS"]["holm_p"] < 0.05,
        "planned_tests": len(con),
        "planned_tests_significant_after_holm": sum(c["holm_p"] < 0.05 for c in con),
        "wrapper_labels_changed_min": min(c["labels_changed"] for c in by("wrapper")),
        "wrapper_labels_changed_max": max(c["labels_changed"] for c in by("wrapper")),
        "precision_labels_changed_min": min(c["labels_changed"] for c in by("precision")),
        "precision_labels_changed_max": max(c["labels_changed"] for c in by("precision")),
        "model_correct_min": min(c["correct"] for c in rec["configurations"]),
        "model_correct_max": max(c["correct"] for c in rec["configurations"]),
        "main_configurations": len(main),
        "configurations": len(rec["configurations"]),
        "keyword_rule_correct": rec["bank"]["no_model_baselines"]["keyword_rule_correct"],
        "tensors_compared": rec["weight_files"]["tensors_compared"],
        "tensors_value_identical": rec["weight_files"]["tensors_value_identical"],
    }


def verify(path: str, notes_path: str | None) -> int:
    rec = json.load(open(path, encoding="utf-8"))
    fresh, stored = headline_from(rec), rec["headline"]
    bad = [k for k in sorted(set(fresh) | set(stored)) if fresh.get(k) != stored.get(k)]
    for c in rec["planned_contrasts"]:
        if abs(mcnemar_exact(c["a_right_b_wrong"], c["a_wrong_b_right"]) - c["mcnemar_exact_p"]) > 1e-12:
            bad.append("mcnemar:" + c["config_a"] + "|" + c["config_b"])
    if [round(x, 12) for x in holm([c["mcnemar_exact_p"] for c in rec["planned_contrasts"]])] != \
            [round(c["holm_p"], 12) for c in rec["planned_contrasts"]]:
        bad.append("holm")
    for k in sorted(fresh):
        print(f"  {k}: {json.dumps(fresh[k])}")
    if notes_path:
        notes = json.load(open(notes_path, encoding="utf-8"))["notes"]
        note = next(n for n in notes if n["id"] == NOTE_ID)
        h = fresh
        wf, rt = h["weight_file_labels_changed_by_wrapper"], h["runtime_labels_changed_by_wrapper"]
        must = {
            "body": [f"{wf['SYS']}, {wf['NOSYS']} and {wf['RAW']} of {h['items']}",
                     f"{h['default_prompt_correct_safetensors_values']} of {h['items']}",
                     f"{h['default_prompt_correct_official_gguf']} of {h['items']}",
                     f"{h['default_prompt_right_on_safetensors_values_alone']} items",
                     f"alone on {h['default_prompt_right_on_official_gguf_alone']};",
                     f"{h['planned_tests']} planned tests",
                     f"{rt['SYS']}, {rt['NOSYS']} and {rt['RAW']} of {h['items']}",
                     f"differed on {h['rerun_and_thread_labels_changed_max']}.",
                     f"Of {h['tensors_compared']} weight tensors", f"{h['tensors_value_identical']} hold",
                     f"{h['keyword_rule_correct']} of {h['items']}",
                     rec["preregistration"]["sha256"], rec["preregistration"]["sealed_utc"]],
            "summary": [f"{h['weight_file_labels_changed_min']} to {h['weight_file_labels_changed_max']} of {h['items']}",
                        f"0 to {h['runtime_labels_changed_max']}"],
            "social": [f"{h['weight_file_labels_changed_min']} to {h['weight_file_labels_changed_max']} of {h['items']}",
                       f"0 to {h['runtime_labels_changed_max']}"],
            "title": [f"{h['weight_file_labels_changed_min']} to {h['weight_file_labels_changed_max']} of {h['items']}"],
        }
        assert h["default_prompt_difference_significant_after_holm"], "note says significant after Holm"
        assert h["model_correct_max"] < h["keyword_rule_correct"], "note says the keyword rule is above every configuration"
        for field, needles in must.items():
            for s in needles:
                if s not in note[field]:
                    bad.append(f"note.{field} lacks {s!r}")
    if bad:
        print("FAIL: " + "; ".join(bad), file=sys.stderr)
        return 1
    print(f"OK: headline numbers recomputed from {path}" + (" and found in the note" if notes_path else ""))
    return 0


def produce(a) -> int:
    per_raw = open(a.per_item, "rb").read()
    ana_raw = open(a.analysis, "rb").read()
    ana = json.loads(ana_raw)
    rows = list(csv.DictReader(per_raw.decode("utf-8").splitlines(keepends=True)))
    by_cfg: dict[str, dict[str, dict]] = {}
    meta: dict[str, dict] = {}
    for r in rows:
        by_cfg.setdefault(r["config"], {})[r["item_id"]] = r
        meta.setdefault(r["config"], {k: r[k] for k in ("runtime", "weights", "precision", "wrapper", "role", "threads")})
    items = sorted(next(iter(by_cfg.values())))
    assert len(items) == N_ITEMS and all(sorted(v) == items for v in by_cfg.values()), "every configuration must cover the same 420 items"
    sealed_cfg = {c["name"]: c for c in ana["analysis"]["config_table"]}

    configs = []
    for name in sorted(by_cfg):
        v = by_cfg[name]
        preds = [v[i]["pred"] for i in items]
        top = max(sorted(set(preds)), key=preds.count)
        row = {"config": name, **meta[name], "threads": int(meta[name]["threads"]), "n": N_ITEMS,
               "correct": sum(v[i]["correct"] == "1" for i in items), "not_a_class_name": preds.count("INVALID"),
               "most_common_answer": top, "most_common_answer_count": preds.count(top)}
        s = sealed_cfg[name]
        assert (row["correct"], row["not_a_class_name"], row["most_common_answer_count"]) == \
               (s["correct"], s["invalid"], s["most_common_pred_count"]), "configuration counts differ from the sealed analysis: " + name
        row["weights_sha256"] = s["model_sha256"]
        configs.append(row)

    def pair(x, y):
        A, B = by_cfg[x], by_cfg[y]
        return {"config_a": x, "config_b": y, "n": N_ITEMS,
                "labels_changed": sum(A[i]["pred"] != B[i]["pred"] for i in items),
                "same_token_ids": sum(A[i]["token_ids_sha256"] == B[i]["token_ids_sha256"] for i in items),
                "a_right_b_wrong": sum(A[i]["correct"] == "1" and B[i]["correct"] == "0" for i in items),
                "a_wrong_b_right": sum(A[i]["correct"] == "0" and B[i]["correct"] == "1" for i in items)}

    contrasts = []
    for fac, x, y in planned_contrasts():
        c = {"factor": fac, **pair(x, y)}
        c["mcnemar_exact_p"] = mcnemar_exact(c["a_right_b_wrong"], c["a_wrong_b_right"])
        contrasts.append(c)
    for c, h in zip(contrasts, holm([c["mcnemar_exact_p"] for c in contrasts])):
        c["holm_p"] = h
    sealed = {(c["config_a"], c["config_b"]): c for c in ana["analysis"]["primary_contrasts"]}
    assert len(contrasts) == len(sealed) == 32
    for c in contrasts:
        s = sealed[(c["config_a"], c["config_b"])]
        assert (c["factor"], c["labels_changed"], c["a_right_b_wrong"], c["a_wrong_b_right"]) == \
               (s["factor"], s["labels_differ"], s["a_right_b_wrong"], s["a_wrong_b_right"]), "contrast counts differ from the sealed analysis"
        assert abs(c["mcnemar_exact_p"] - s["mcnemar_exact_p"]) < 1e-9 and abs(c["holm_p"] - s["holm_p"]) < 1e-9, "test values differ from the sealed analysis"
    reruns = [{"kind": k, **pair(x, y)} for k, x, y in RERUNS]

    verdict = {"MOVES": "moves labels", "NEGLIGIBLE": "negligible", "INDETERMINATE": "indeterminate"}
    factors = {}
    for fac, f in ana["analysis"]["factors"].items():
        mine = [c["labels_changed"] for c in contrasts if c["factor"] == fac]
        assert len(mine) == f["n_contrasts"] and abs(sum(mine) / len(mine) / N_ITEMS - f["mean_disagreement"]) < 1e-12
        factors[fac] = {"contrasts": len(mine), "labels_changed_min": min(mine), "labels_changed_max": max(mine),
                        "mean_percent_of_items_changed": round(100 * f["mean_disagreement"], 1),
                        "bootstrap_95_percent_interval": [round(100 * x, 1) for x in f["boot95"]],
                        "interval_source": "item bootstrap, 10,000 resamples, from the sealed analysis output (numpy); not recomputed here",
                        "preregistered_verdict": verdict[f["verdict"]]}
    pre, prov, base = ana["prechecks"], ana["provenance"], ana["analysis"]["baselines"]
    mf = prov["model_files"]
    out = {
        "schema": "csoai.insight.weight-file-label-drift/0.1",
        "signed": False,
        "status": "UNSIGNED_SELF_RUN_PREREGISTERED",
        "date": "2026-12-05",
        "run_window_utc": [prov["first_full_run_started_utc"], prov["last_run_finished_utc"]],
        "preregistration": {"sha256": prov["preregistration_sha256"], "sealed_utc": prov["sealed_utc"],
                            "note": "Sealed before any model output. The sealed file is not published; it is cited by hash and time."},
        "inputs": {"runtime_drift_per_item_results.csv_sha256": hashlib.sha256(per_raw).hexdigest(),
                   "runtime_drift_results.json_sha256": hashlib.sha256(ana_raw).hexdigest()},
        "model": {"name": "Qwen2.5-0.5B-Instruct", "licence": "Apache-2.0",
                  "safetensors": {k: mf["safetensors"][k] for k in ("repo", "revision", "sha256")},
                  "official_gguf_fp16": {k: mf["official_gguf_f16"][k] for k in ("repo", "revision", "sha256")},
                  "official_gguf_q8": {k: mf["official_gguf_q8"][k] for k in ("repo", "revision", "sha256")},
                  "gguf_built_from_safetensors_values": {
                      "f16_sha256": mf["derived_gguf_st_f16"]["sha256"], "f32_sha256": mf["derived_gguf_st_f32"]["sha256"],
                      "f32_values_not_stored_exactly": mf["derived_gguf_st_f32"]["storage_rounding"]["n_not_exact"],
                      "f16_values_not_stored_exactly": mf["derived_gguf_st_f16"]["storage_rounding"]["n_not_exact"],
                      "f16_values_total": mf["derived_gguf_st_f16"]["storage_rounding"]["n_values"],
                      "f16_largest_absolute_storage_error": mf["derived_gguf_st_f16"]["storage_rounding"]["max_abs_err"],
                      "metadata_keys_differing_from_official_gguf": len(mf["derived_gguf_st_f16"]["kv_differing_from_official"])}},
        "weight_files": {"what": "pinned safetensors against the pinned official fp16 GGUF, tensor by tensor",
                         "tensors_compared": pre["safetensors_vs_f16_gguf"]["n"],
                         "tensors_value_identical": pre["safetensors_vs_f16_gguf"]["n_exact"],
                         "why_they_differ": "not established"},
        "bank": {"dataset": ana["analysis"]["bank"]["repo"], "revision": ana["analysis"]["bank"]["revision"],
                 "licence": ana["analysis"]["bank"]["licence"], "items": ana["analysis"]["bank"]["n_items"],
                 "classes": base["n_classes"], "items_per_class": base["per_class"],
                 "bank_sha256": ana["analysis"]["bank"]["bank_sha256"],
                 "no_model_baselines": {"one_class_always_correct": base["majority_class"]["correct"],
                                        "keyword_rule_correct": base["keyword_first_match"]["correct"],
                                        "word_statistics_logistic_regression_correct": base["lexical_tfidf_logreg"]["correct"]}},
        "decoding": {"method": "greedy", "max_new_tokens": 16, "repetition_penalty": 1.0, "device": "CPU",
                     "threads": 4, "runtimes": {k: pre["versions"][k] for k in ("transformers", "torch", "llama_cpp_python")},
                     "prompt_token_ids_identical_across_runtimes": pre["token_ids_identical_hf_vs_llamacpp"]["SYS"] == N_ITEMS},
        "config_name_legend": LEGEND,
        "configurations": configs,
        "planned_contrasts": contrasts,
        "rerun_checks": reruns,
        "factors": factors,
        "overall_preregistered_verdict": "ranked, not isolated to one factor: prompt wrapper, then weight file",
        "finding": "In one runtime, with the same prompt and token ids, the official GGUF and the safetensors values of one model gave different labels on 40 to 65 of 420 items; changing the runtime on identical weights changed 0 to 2, and reruns changed 0.",
        "limits": [
            "Self-run by one organisation on one Mac CPU: unsigned, not independent and not a GSPC measurement.",
            "One small model and one public bank. A keyword rule scores above every configuration of the model on this bank, so the bank measures label stability, not skill.",
            "One run per configuration plus two reruns. MLX could not run in the sandbox; no Linux, x86 or container build was tested.",
            "Why the two files differ, and which is closer to the developer's intent, was not established.",
            "The prompt wrapper moved more labels than the weight file did.",
            "This result does not explain any earlier observation.",
        ],
        "not": "Measurement, not certification. Not a ranking, grade or endorsement of any model or file.",
    }
    out["headline"] = headline_from(out)
    text = json.dumps(out, indent=2) + "\n"
    if a.out:
        open(a.out, "w", encoding="utf-8").write(text)
    else:
        sys.stdout.write(text)
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-item")
    ap.add_argument("--analysis")
    ap.add_argument("--out")
    ap.add_argument("--verify")
    ap.add_argument("--notes")
    a = ap.parse_args(argv)
    if a.verify:
        return verify(a.verify, a.notes)
    if not (a.per_item and a.analysis):
        ap.error("--per-item and --analysis are required unless --verify is given")
    return produce(a)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
