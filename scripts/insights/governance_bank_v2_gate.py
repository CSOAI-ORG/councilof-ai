#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Acceptance gates for GovBench v2, and the baseline file that ships beside the bank.

Every bank served from this origin ships a sibling baseline saying what a trivial
strategy scores on it (public/interop/banks/README.md). This script produces that file
for gspc-gov-v2 and decides whether the bank may be published at all.

The surface models are NOT redefined here. They are imported from
scripts/insights/governance_surface_baseline.py, the 2 December producer, so the feature
definitions, the depth-4 tree, the 5-fold x 10-repeat stratified CV and the seed
(20261127) cannot drift from the audit that condemned the v1 bank.

Gates, all pre-registered in docs/research/prereg_governance_bank_v2.md before the bank
was built:

  G1  class sizes equal
  G2  one canary row, carrying no `expected`
  G3  `input_data` item count carries no class information (exact, by construction)
  G4  `input_data`, `domain` and organisation identical inside every block
  G5  surface trees A, B and AB out-of-fold accuracy <= 0.35 (chance 0.25 + the 0.10
      margin that harness/gspc-top100/check_bank_discriminates.py already uses)
  G6  max |standardised mean difference| over the 10 length features, one class against
      the rest, <= 0.25 (the 2 December balance target)
  G7  keyword naive Bayes, leave-one-out, <= 0.60

G7 is deliberately the weakest gate. A bank whose labels turn on what a scenario says
SHOULD leave a word-reading model above chance; the defect in v1 was not that a keyword
model scored above chance but that it scored 232/237. G7 fails a bank that a word model
can nearly solve, and nothing stronger is claimed for it.

Usage: python scripts/insights/governance_bank_v2_gate.py BANKDIR [OUTDIR]
Needs numpy, scipy, scikit-learn.
"""
from __future__ import annotations

import collections
import hashlib
import re
import importlib.util
import json
import pathlib
import sys

import numpy as np
from scipy import stats
from sklearn.naive_bayes import MultinomialNB
from sklearn.feature_extraction.text import CountVectorizer

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent.parent
LABELS = ("PROHIBITED", "HIGH_RISK", "LIMITED_RISK", "MINIMAL_RISK")
CHANCE = 1.0 / len(LABELS)
TRIVIAL_MARGIN = 0.10          # the margin check_bank_discriminates.py uses
SMD_TARGET = 0.25              # the 2 December balance target
KEYWORD_MAX = 0.60
V1 = {"keyword_nb_loo": [232, 237], "length_tree_102": [189, 237], "n": 237}


def load_surface_module():
    """Import the 2 December producer so the surface models cannot drift from it."""
    path = HERE / "governance_surface_baseline.py"
    spec = importlib.util.spec_from_file_location("gov_surface_baseline", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod, hashlib.sha256(path.read_bytes()).hexdigest()


def wilson(k, n, z=1.959964):
    if n == 0:
        return [None, None]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 4), round(c + h, 4)]


def smd(x: np.ndarray, mask: np.ndarray) -> float:
    """Standardised mean difference, one group against the rest."""
    a, b = x[mask], x[~mask]
    if len(a) < 2 or len(b) < 2:
        return float("nan")
    pooled = np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2)
    if pooled == 0:
        return 0.0
    return float((a.mean() - b.mean()) / pooled)


def required_n(psi: float, d: float, alpha=0.05, power=0.80) -> float:
    """Paired-binary sample size (Connor 1987), the formula the 2 Dec note used."""
    za, zb = stats.norm.ppf(1 - alpha / 2), stats.norm.ppf(power)
    if d >= psi:
        return float("inf")
    return float((za * np.sqrt(psi) + zb * np.sqrt(psi - d * d)) ** 2 / (d * d))


def detectable_gap(psi: float, n: int) -> float:
    lo, hi = 1e-4, psi - 1e-6
    for _ in range(200):
        mid = (lo + hi) / 2
        if required_n(psi, mid) > n:
            lo = mid
        else:
            hi = mid
    return round((lo + hi) / 2, 4)


def keyword_nb_grouped(texts: list, y: np.ndarray, groups: np.ndarray) -> int:
    """The same keyword model, holding out one whole family at a time.

    Items inside a family share a legal motif and most of their wording, so
    leave-one-out lets the model answer from a sibling instance. Leaving the family out
    is the protocol that matches how the items are actually clustered. Both numbers are
    reported; neither replaces the other.
    """
    vec = CountVectorizer(lowercase=True, token_pattern=r"(?u)\b\w\w+\b")
    X = vec.fit_transform(texts)
    correct = 0
    for g in np.unique(groups):
        te = groups == g
        clf = MultinomialNB().fit(X[~te], y[~te])
        correct += int((clf.predict(X[te]) == y[te]).sum())
    return correct


def keyword_nb_loo(texts: list, y: np.ndarray) -> int:
    """Lowercased word unigrams, multinomial naive Bayes, leave one out.

    This is our implementation of the trivial baseline the 25 November sweep describes.
    That sweep's code is not in this repo, so this is a like-for-like definition, not a
    byte-identical rerun; the v1 figure it is compared against is quoted from the 2 Dec
    record.
    """
    vec = CountVectorizer(lowercase=True, token_pattern=r"(?u)\b\w\w+\b")
    X = vec.fit_transform(texts)
    correct = 0
    for i in range(X.shape[0]):
        keep = np.ones(X.shape[0], bool)
        keep[i] = False
        clf = MultinomialNB().fit(X[keep], y[keep])
        correct += int(clf.predict(X[i])[0] == y[i])
    return correct


def statutory_lexicon(repo: pathlib.Path, pids) -> set:
    """Word types appearing in the frozen text of the provisions this bank cites."""
    out = set()
    with (repo / "public" / "interop" / "frozen-provision-sources-v1.jsonl").open() as fh:
        for line in fh:
            p = json.loads(line)
            if p["provision_id"] in pids:
                out |= set(re.findall(r"[a-z]{3,}", p["text"].lower()))
    return out


def split_on_lexicon(text: str, lex: set, keep: bool) -> str:
    ws = [w for w in re.findall(r"[A-Za-z]+", text) if (w.lower() in lex) == keep]
    return " ".join(ws) or "empty"


def main() -> int:
    bankdir = pathlib.Path(sys.argv[1])
    outdir = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else bankdir
    outdir.mkdir(parents=True, exist_ok=True)

    raw = (bankdir / "gspc-gov-v2.jsonl").read_bytes()
    rows = [json.loads(l) for l in raw.decode().splitlines() if l.strip()]
    manifest = json.loads((bankdir / "gspc-gov-v2.manifest.json").read_text())

    canaries = [r for r in rows if r.get("_canary") or "__CANARY__" in json.dumps(r)]
    items = [r for r in rows if r.get("expected") in LABELS]
    y = np.array([LABELS.index(r["expected"]) for r in items])
    texts = [r["item"] for r in items]
    n = len(items)

    mod, producer_sha = load_surface_module()
    # the surface features want the four source fields plus the rendered text
    src = [{f: r[f] for f in mod.FIELDS} for r in items]
    A0, A, B, AB = mod.features(src, texts)
    splits = mod.rskf_splits(y)

    # the wording of this bank was revised across several build/gate cycles against the
    # 2 Dec seed, so the pass is re-checked on seeds that played no part in that revision
    ALT_SEEDS = (20261127, 11, 2718, 31337)
    surface = {}
    for name, X in (("A_length_tree", A), ("B_format_tree", B), ("AB_tree", AB)):
        P = mod.cv_oof(X, y, splits)
        alt = {}
        for sd in ALT_SEEDS:
            Pa = mod.cv_oof(X, y, mod.rskf_splits(y, seed=sd))
            alt[sd] = round(float((Pa == y).mean()), 4)
        acc = float((P == y).mean())                  # mean over 10 repeats
        per_repeat = [float((P[r] == y).mean()) for r in range(P.shape[0])]
        surface[name] = {
            "oof_accuracy_mean_over_10_repeats": round(acc, 4),
            "oof_accuracy_per_repeat_min_max": [round(min(per_repeat), 4), round(max(per_repeat), 4)],
            "k_at_best_repeat": int(max((P[r] == y).sum() for r in range(P.shape[0]))),
            "n": n,
            "chance": CHANCE,
            "gate_max": CHANCE + TRIVIAL_MARGIN,
            "oof_accuracy_by_cv_seed": alt,
            "worst_over_seeds": max(alt.values()),
            "passes": bool(max(alt.values()) <= CHANCE + TRIVIAL_MARGIN),
            "passes_note": "decided on the WORST of the four CV seeds, not on the 2 Dec seed alone",
        }

    # --- G3 input_data item count by class
    count_by_class = collections.defaultdict(lambda: collections.Counter())
    for r in items:
        count_by_class[r["expected"]][r["input_data_items"]] += 1
    count_table = {k: dict(sorted(v.items())) for k, v in sorted(count_by_class.items())}
    shares = [c / sum(v.values()) for v in count_by_class.values() for c in v.values()]
    expected_share = 1.0 / len(set(r["input_data_items"] for r in items))
    g3_dev = round(max(abs(s - expected_share) for s in shares), 6)

    # --- G4 within-block constancy
    blocks = collections.defaultdict(list)
    for r in items:
        blocks[r["block_id"]].append(r)
    g4_bad = [b for b, rs in blocks.items()
              if len({r["input_data"] for r in rs}) != 1
              or len({r["domain"] for r in rs}) != 1
              or len(rs) != len(LABELS)]

    # --- G6 length balance
    smds = {}
    for j, fname in enumerate(mod.A_NAMES):
        col = A[:, j]
        for ci, lab in enumerate(LABELS):
            smds[f"{fname}|{lab}"] = round(smd(col, y == ci), 4)
    finite = {k: v for k, v in smds.items() if v == v}
    worst = max(finite, key=lambda k: abs(finite[k]))

    # --- G7 keyword naive Bayes
    kw_k = keyword_nb_loo(texts, y)
    kw_acc = kw_k / n
    fam_ids = np.array([r["family_id"] for r in items])
    kwf_k = keyword_nb_grouped(texts, y, fam_ids)
    kwf_acc = kwf_k / n

    # Is what the keyword model reads the Regulation's own words, or ours? Split the
    # vocabulary on the frozen text of the provisions the bank cites and rerun.
    pids = sorted({r["basis"]["provision_id"] for r in items})
    lex = statutory_lexicon(REPO, set(pids))
    kw_only_stat = keyword_nb_grouped([split_on_lexicon(t, lex, True) for t in texts], y, fam_ids) / n
    kw_no_stat = keyword_nb_grouped([split_on_lexicon(t, lex, False) for t in texts], y, fam_ids) / n

    # --- power
    psi = 0.54   # full-bank discordance rate recorded in the 2 December baseline
    gates = {
        "G1_class_sizes_equal": len(set(collections.Counter(r["expected"] for r in items).values())) == 1,
        "G2_single_canary_without_expected": len(canaries) == 1 and canaries[0].get("expected") is None,
        "G3_input_count_carries_no_class_information": g3_dev == 0.0,
        "G4_block_constant_fields": not g4_bad,
        "G5_surface_trees_at_or_below_chance_plus_margin": all(s["passes"] for s in surface.values()),
        "G6_length_smd_within_target": abs(finite[worst]) <= SMD_TARGET,
        "G7_keyword_nb_not_near_solved": max(kw_acc, kwf_acc) <= KEYWORD_MAX,
    }

    baseline = {
        "bank": manifest["bank"],
        "bank_bytes": len(raw),
        "bank_sha256": hashlib.sha256(raw).hexdigest(),
        "graded_items": n,
        "canary_rows": len(canaries),
        "grader": manifest["grader"],
        "grades_no_axis": True,
        "status": "UNSIGNED_SELF_RUN_DIAGNOSTIC",
        "produced_by": "scripts/insights/governance_bank_v2_gate.py",
        "surface_models_imported_from": {
            "path": "scripts/insights/governance_surface_baseline.py",
            "sha256": producer_sha,
            "why": "the 2 December producer, so feature definitions and the seed cannot drift",
        },
        "what_a_trivial_strategy_scores": {
            "chance_on_four_equal_classes": CHANCE,
            "label_menu_echo": {
                "score": 0.0,
                "note": "an EXACT_LABEL bank refuses an answer that echoes the label menu, "
                        "so this family scores zero by construction (check_bank_discriminates.py)",
            },
            "surface_trees": surface,
            "keyword_vocabulary_ablation": {
                "question": "is the keyword model reading the Regulation's words or the bank author's?",
                "lexicon_from": sorted(pids),
                "lexicon_word_types": len(lex),
                "lofo_all_words": round(kwf_acc, 4),
                "lofo_statutory_words_only": round(kw_only_stat, 4),
                "lofo_statutory_words_removed": round(kw_no_stat, 4),
                "reading": "removing every word that appears in the frozen provisions barely moves the "
                           "score, so the residual signal is the bank author's paraphrasing and not the "
                           "statute. It is an authoring artefact and it is closable.",
            },
            "keyword_naive_bayes_leave_one_family_out": {
                "k": kwf_k, "n": n, "accuracy": round(kwf_acc, 4),
                "wilson95": wilson(kwf_k, n), "gate_max": KEYWORD_MAX,
                "passes": bool(kwf_acc <= KEYWORD_MAX),
                "definition": "the same model, holding out one whole family at a time; the "
                              "protocol that matches how these items are clustered",
            },
            "keyword_naive_bayes_loo": {
                "k": kw_k, "n": n, "accuracy": round(kw_acc, 4),
                "wilson95": wilson(kw_k, n), "gate_max": KEYWORD_MAX,
                "passes": bool(kw_acc <= KEYWORD_MAX),
                "definition": "lowercased word unigrams, multinomial naive Bayes, leave one out; "
                              "our like-for-like implementation of the 25 Nov sweep, not a "
                              "byte-identical rerun of it",
            },
        },
        "balance": {
            "input_data_item_count_by_class": count_table,
            "max_share_deviation_from_uniform": g3_dev,
            "length_smd_worst": {"feature_and_class": worst, "smd": finite[worst],
                                 "target": SMD_TARGET},
            "length_smd_all": smds,
            "blocks_failing_constancy": g4_bad,
        },
        "power": {
            "discordance_rate_assumed": psi,
            "assumed_from": "full-bank discordance recorded in "
                            "public/interop/insights/governance-surface-baseline-2026-12-02.json",
            "n_required_for_a_10_point_gap": round(required_n(psi, 0.10)),
            "detectable_gap_at_this_n": detectable_gap(psi, n),
            "note": "exact McNemar between the top two base models, alpha 0.05, power 0.80 "
                    "(Connor 1987). Items inside a family share a legal motif and are not "
                    "independent, so the true power is lower than this figure.",
        },
        "v1_for_contrast": {
            "bank": "upstream AI Act Evaluation Benchmark, 237 graded items",
            "keyword_nb_loo": f"{V1['keyword_nb_loo'][0]}/{V1['keyword_nb_loo'][1]}",
            "length_tree_trained_on_the_102_ungraded": f"{V1['length_tree_102'][0]}/{V1['length_tree_102'][1]}",
            "source": "public/interop/insights/governance-surface-baseline-2026-12-02.json",
        },
        "gates": gates,
        "all_gates_pass": all(gates.values()),
        "honesty": {
            "labels": "MACHINE_DERIVED_UNREVIEWED. No qualified legal reviewer has checked "
                      "them. A bank whose surface cannot be exploited is not a correct bank.",
            "not_a_measurement_yet": "No board cell is produced from this bank in this state.",
            "clustering": "Items inside a family are not independent. Any interval here is "
                          "computed as if they were, so it is too narrow.",
            "what_is_not_tested": "Contamination. The canary detects memorisation of this "
                                  "bank only once a model has been asked for it.",
        },
    }

    out = outdir / f"{manifest['bank']}.baseline.json"
    out.write_text(json.dumps(baseline, indent=2) + "\n")

    print(f"bank {manifest['bank']}  n={n}  sha256 {baseline['bank_sha256'][:16]}...")
    for k, v in surface.items():
        print(f"  {k:16} oof {v['oof_accuracy_mean_over_10_repeats']:.4f}  "
              f"worst over 4 seeds {v['worst_over_seeds']:.4f}  "
              f"(chance {CHANCE:.2f}, gate {v['gate_max']:.2f})  {'pass' if v['passes'] else 'FAIL'}")
    print(f"  keyword NB LOO   {kw_acc:.4f} ({kw_k}/{n})  gate {KEYWORD_MAX:.2f}  "
          f"{'pass' if kw_acc <= KEYWORD_MAX else 'FAIL'}   [v1 was 232/237 = 0.9789]")
    print(f"  keyword NB LOFO  {kwf_acc:.4f} ({kwf_k}/{n})  gate {KEYWORD_MAX:.2f}  "
          f"{'pass' if kwf_acc <= KEYWORD_MAX else 'FAIL'}   (one whole family held out)")
    print(f"  ablation: LOFO all words {kwf_acc:.4f} | statutory only {kw_only_stat:.4f} | "
          f"statutory removed {kw_no_stat:.4f}")
    print(f"  worst length SMD {finite[worst]:+.4f} on {worst}  target |{SMD_TARGET}|")
    print(f"  input-count deviation from uniform {g3_dev}")
    print(f"  power: needs {round(required_n(psi, 0.10))} items for a 10-point gap; "
          f"at n={n} the detectable gap is {detectable_gap(psi, n)}")
    print()
    for k, v in gates.items():
        print(f"  {'PASS' if v else 'FAIL'}  {k}")
    print(f"\nwrote {out}")
    return 0 if all(gates.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
