#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Pre-registered admission gate v2.1 for a four-class AI Act risk-tier bank.

G1 to G5 are the v2 gate, unchanged (../PREREGISTRATION.md, sha256 a4cf2e4d...5caff4).
G6 (lexical baselines on unseen families) and G7 (minimal-pair tightness) are added by
PREREGISTRATION_AMENDMENT_1.md (sha256 9f63f733...27a1bb).

Self-run research diagnostic: not independent, not signed, not a GSPC measurement.  No language model is run.
Needs numpy, scikit-learn, joblib.

  python3 gate.py --name candidate_v2_1 --items items.jsonl --rule-table rule_table.csv --corpus <EU.jsonl>
  python3 gate.py --name candidate_v2 --items ../items.jsonl --rule-table ../rule_table.csv --corpus <EU.jsonl>
  python3 gate.py --name current --demokritos scenarios.json [--subset graded_source_index.txt]
"""
import argparse, collections, csv, datetime, hashlib, json, os, re, sys, time
import numpy as np
from joblib import Parallel, delayed
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import RepeatedStratifiedKFold, StratifiedGroupKFold
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

SEED = 20261203
CHANCE, MARGIN = 0.25, 0.05
BAR = CHANCE + MARGIN
SMD_MAX = 0.25
MIN_CLASS, MIN_TOTAL, MAX_RATIO = 120, 480, 1.10
LEX_BAR, CONTEXT_BAR = 0.40, 0.30        # G6 (amendment 1)
JAC_MEDIAN, JAC_MIN = 0.70, 0.60          # G7 (amendment 1)
NBOOT = 1000
LABELS = ["prohibited", "high-risk", "limited", "minimal"]
FIELDS = ("system_type", "intended_use", "domain", "input_data")
HERE = os.path.dirname(os.path.abspath(__file__))
norm = lambda s: re.sub(r"\s+", " ", s).strip()


def render(r, drop_intended=False):
    iu = "" if drop_intended else r["intended_use"]
    return f"A {r['role'].lower()} deploys {r['system_type']} intended for {iu} in the {r['domain']} domain using {r['input_data']}."


def features(items):
    txt = [render(r) for r in items]
    A_names = [f"{f}_words" for f in FIELDS] + [f"{f}_chars" for f in FIELDS] + ["total_words", "total_chars"]
    A = np.array([[len(str(r[f]).split()) for f in FIELDS] + [len(str(r[f])) for f in FIELDS] + [len(t.split()), len(t)]
                  for r, t in zip(items, txt)], float)

    def bfeat(r, t):
        toks = t.split()
        return [t.count(","), t.count(";"), t.count("(") + t.count(")"), t.count("/"), t.count("&"), t.count("-"),
                t.count("\u2011"), sum(c.isdigit() for c in t), sum(ord(c) > 127 and c != "\u2011" for c in t),
                sum(w[:1].isupper() for w in toks[1:]), sum(bool(re.fullmatch(r"[A-Z]{2,}[\W]*", w)) for w in toks),
                len([s for s in str(r["input_data"]).split(",") if s.strip()]),
                len([s for s in str(r["intended_use"]).split(",") if s.strip()])]
    B_names = ["commas", "semicolons", "parens", "slashes", "ampersands", "ascii_hyphens", "nb_hyphens_u2011", "digits",
               "other_nonascii", "capitalised_tokens", "allcaps_tokens", "input_data_items", "intended_use_items"]
    B = np.array([bfeat(r, t) for r, t in zip(items, txt)], float)
    return txt, A, A_names, B, B_names


def tree(): return DecisionTreeClassifier(max_depth=4, random_state=SEED)
def logreg(): return make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=5000))
def forest(): return RandomForestClassifier(n_estimators=200, random_state=SEED, n_jobs=1)
def lex(): return make_pipeline(TfidfVectorizer(lowercase=True, ngram_range=(1, 2), sublinear_tf=True, min_df=2),
                                LogisticRegression(C=1.0, max_iter=5000))
def lex_char(): return make_pipeline(TfidfVectorizer(analyzer="char_wb", lowercase=True, ngram_range=(2, 5), sublinear_tf=True, min_df=2),
                                     LogisticRegression(C=1.0, max_iter=5000))
def lex_nb(): return make_pipeline(CountVectorizer(lowercase=True, min_df=2), MultinomialNB(alpha=1.0))
LEX = {"L1_word_tfidf_logreg": lex, "L2_char_tfidf_logreg": lex_char, "L3_word_count_nb": lex_nb}


def bal_acc(yt, yp):
    c = np.bincount(yt * 4 + yp, minlength=16).reshape(4, 4)
    return float((np.diag(c) / np.maximum(c.sum(1), 1)).mean())


def splits_r(y, seed=SEED):
    s = RepeatedStratifiedKFold(n_splits=5, n_repeats=10, random_state=seed); out = [[] for _ in range(10)]
    for i, (tr, te) in enumerate(s.split(np.zeros(len(y)), y)): out[i // 5].append((tr, te))
    return out


def splits_g(y, groups):
    out = []
    for r in range(10):
        sg = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED + r)
        out.append(list(sg.split(np.zeros(len(y)), y, groups)))
    return out


def cv_oof(X, mk, y, splits):
    Pm = np.empty((len(splits), len(y)), int)
    for r, folds in enumerate(splits):
        for tr, te in folds:
            Pm[r, te] = mk().fit(X[tr], y[tr]).predict(X[te])
    return Pm


def mean_ba(Pm, y, idx=None):
    idx = np.arange(len(y)) if idx is None else idx
    return float(np.mean([bal_acc(y[idx], p[idx]) for p in Pm]))


def boot_ci(Pm, y, seed):
    rng = np.random.default_rng(seed); vals = []
    cls = [np.where(y == k)[0] for k in range(4)]
    for _ in range(NBOOT):
        idx = np.concatenate([rng.choice(c, len(c), replace=True) for c in cls])
        vals.append(mean_ba(Pm, y, idx))
    return [float(np.quantile(vals, .025)), float(np.quantile(vals, .975))]


def perm_one(X, mk, y, i):
    rng = np.random.default_rng([SEED, i]); yp = rng.permutation(y)
    return mean_ba(cv_oof(X, mk, yp, splits_r(yp, seed=SEED + 1 + i)), yp)


def smd(a, b):
    va, vb = a.var(ddof=1), b.var(ddof=1)
    if va == 0 and vb == 0:
        return 0.0 if a.mean() == b.mean() else float("inf")
    return float(abs(a.mean() - b.mean()) / np.sqrt((va + vb) / 2))


def load(args):
    if args.demokritos:
        src = json.load(open(args.demokritos))["data"]
        items = [dict(role=r["role"], system_type=r["system_type"], intended_use=r["intended_use"], domain=r["domain"],
                      input_data=r["input_data"], risk_level=r["risk_level"], _group=r["system_type"].lower()) for r in src]
        if args.subset:
            keep = [int(x) for x in open(args.subset).read().split()]
            items = [items[i] for i in keep]
        return items, open(args.demokritos, "rb").read()
    raw = open(args.items, "rb").read()
    items = [json.loads(l) for l in raw.decode().splitlines() if l.strip()]
    for r in items: r["_group"] = r["family_id"]
    return items, raw


def provenance(items, args):
    need = ("rule_id", "provision", "decisive_fact", "pair_id")
    if not all(all(r.get(k) for k in need) for r in items):
        return {"pass": False, "detail": "items carry no rule row / provision / decisive fact / pair id"}
    if not (args.rule_table and args.corpus):
        return {"pass": False, "detail": "rule table or corpus not supplied, quotes not verified"}
    prov = {}
    for line in open(args.corpus, encoding="utf-8"):
        if '"32024R1689:' in line:
            p = json.loads(line); prov[p["provision_id"]] = p
    rules = {r["rule_id"]: r for r in csv.DictReader(open(args.rule_table, newline="", encoding="utf-8"))}
    n = bad = 0
    for r in rules.values():
        for pid, sha, q in zip(r["corpus_provision_ids"].split("; "), r["provision_sha256"].split("; "), r["quote"].split(" || ")):
            n += 1; p = prov.get(pid)
            bad += not (p is not None and p["provision_sha256"] == sha and norm(q) in norm(p["text"]))
    missing = sorted({r["rule_id"] for r in items} - set(rules))
    return {"pass": bad == 0 and not missing, "quoted_clauses_checked": n, "quoted_clauses_failed": bad,
            "rule_rows": len(rules), "items_with_unknown_rule": len(missing)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True); ap.add_argument("--items"); ap.add_argument("--demokritos"); ap.add_argument("--subset")
    ap.add_argument("--rule-table"); ap.add_argument("--corpus"); ap.add_argument("--nperm", type=int, default=1000)
    ap.add_argument("--nperm-forest", type=int, default=200); ap.add_argument("--jobs", type=int, default=9)
    ap.add_argument("--out", default=HERE); ap.add_argument("--note", default="")
    args = ap.parse_args()
    t0 = time.time()
    items, raw = load(args)
    y = np.array([LABELS.index(r["risk_level"]) for r in items]); groups = np.array([r["_group"] for r in items])
    txt, A, A_names, B, B_names = features(items)
    res = {"name": args.name, "n_items": len(items), "input_sha256": hashlib.sha256(raw).hexdigest(), "seed": SEED,
           "bar": BAR, "nperm": args.nperm, "nperm_forest": args.nperm_forest,
           "class_counts": {LABELS[k]: int((y == k).sum()) for k in range(4)}, "n_groups": int(len(set(groups)))}
    rows = []

    # ---- G1 surface baselines
    fams = {"A_lengths": A, "B_format": B, "AB": np.hstack([A, B])}
    learners = {"tree": (tree, args.nperm), "logreg": (logreg, args.nperm), "forest": (forest, args.nperm_forest)}
    sr, sg = splits_r(y), splits_g(y, groups)
    g1 = {}; pvals = []
    for fn, X in fams.items():
        for ln, (mk, npm) in learners.items():
            Pr = cv_oof(X, mk, y, sr); Pg = cv_oof(X, mk, y, sg)
            obs_r, obs_g = mean_ba(Pr, y), mean_ba(Pg, y)
            null = np.array(Parallel(n_jobs=args.jobs)(delayed(perm_one)(X, mk, y, i) for i in range(npm)))
            p = float((1 + (null >= obs_r).sum()) / (1 + npm)); pvals.append(p)
            g1[f"{fn}/{ln}"] = {"random_cv": obs_r, "random_cv_ci": boot_ci(Pr, y, SEED + 7), "grouped_cv": obs_g,
                                "grouped_cv_ci": boot_ci(Pg, y, SEED + 13), "null_mean": float(null.mean()),
                                "null_p95": float(np.quantile(null, .95)), "p": p, "n_perm": npm}
            print(args.name, fn, ln, round(obs_r, 4), round(obs_g, 4), "null", round(float(null.mean()), 4), "p", p,
                  f"{time.time()-t0:.0f}s", flush=True)
    for k, v in g1.items():
        v["p_bonferroni"] = min(1.0, v["p"] * len(pvals))
        for scheme in ("random_cv", "grouped_cv"):
            rows.append(dict(bank=args.name, check="G1", test=k, scheme=scheme, value=v[scheme], ci_lo=v[scheme + "_ci"][0],
                             ci_hi=v[scheme + "_ci"][1], null_mean=v["null_mean"] if scheme == "random_cv" else "",
                             p=v["p"] if scheme == "random_cv" else "", p_bonferroni=v["p_bonferroni"] if scheme == "random_cv" else "",
                             threshold=f"<= {BAR}", passed=v[scheme] <= BAR))
    g1a = all(v["random_cv"] <= BAR and v["grouped_cv"] <= BAR for v in g1.values())
    g1b = all(v["p_bonferroni"] >= 0.05 for v in g1.values())
    res["G1"] = {"pass": bool(g1a and g1b), "all_point_estimates_within_bar": bool(g1a), "no_bonferroni_significant_excess": bool(g1b),
                 "max_point_estimate": max(max(v["random_cv"], v["grouped_cv"]) for v in g1.values()), "tests": g1}

    # ---- G2 field-length SMD
    smds = {}
    for j, n in enumerate(A_names):
        for a in range(4):
            for b in range(a + 1, 4):
                smds[f"{n}|{LABELS[a]} vs {LABELS[b]}"] = smd(A[y == a, j], A[y == b, j])
    worst = max(smds, key=smds.get)
    per_feat = {n: max(v for k, v in smds.items() if k.startswith(n + "|")) for n in A_names}
    res["G2"] = {"pass": bool(max(smds.values()) <= SMD_MAX), "max_abs_smd": smds[worst], "worst": worst,
                 "n_over": int(sum(v > SMD_MAX for v in smds.values())), "n_smds": len(smds), "max_by_feature": per_feat}
    for n, v in per_feat.items():
        rows.append(dict(bank=args.name, check="G2", test=f"max |SMD| {n}", scheme="", value=v, threshold=f"<= {SMD_MAX}", passed=v <= SMD_MAX))

    # ---- G3 input-item-count distribution
    cnt = B[:, B_names.index("input_data_items")].astype(int)
    hist = {LABELS[k]: dict(sorted(collections.Counter(cnt[y == k].tolist()).items())) for k in range(4)}
    res["G3"] = {"pass": bool(all(hist[l] == hist[LABELS[0]] for l in LABELS)), "histograms": hist}
    rows.append(dict(bank=args.name, check="G3", test="input_data item-count histograms identical", scheme="", value=json.dumps(hist),
                     threshold="identical", passed=res["G3"]["pass"]))

    # ---- G4 class sizes
    cc = np.bincount(y, minlength=4)
    res["G4"] = {"pass": bool(cc.min() >= MIN_CLASS and len(y) >= MIN_TOTAL and cc.max() <= MAX_RATIO * cc.min()),
                 "min_class": int(cc.min()), "max_class": int(cc.max()), "total": int(len(y))}
    rows.append(dict(bank=args.name, check="G4", test="class sizes", scheme="", value=f"min {cc.min()}, max {cc.max()}, total {len(y)}",
                     threshold=f">= {MIN_CLASS} each, >= {MIN_TOTAL} total, ratio <= {MAX_RATIO}", passed=res["G4"]["pass"]))

    # ---- G5 provenance
    res["G5"] = provenance(items, args)
    rows.append(dict(bank=args.name, check="G5", test="rule row, provision, decisive fact, pair id; quotes verbatim in corpus", scheme="",
                     value=json.dumps({k: v for k, v in res["G5"].items() if k != "pass"}), threshold="all present and verified", passed=res["G5"]["pass"]))

    # ---- G6 lexical baselines on unseen families (amendment 1); random-split scores reported, not gated
    views = {"full_rendering": np.array(txt, dtype=object),
             "intended_use_only": np.array([r["intended_use"] for r in items], dtype=object),
             "context_only": np.array([render(r, True) for r in items], dtype=object)}
    pair_ids = np.array([r.get("pair_id", "") for r in items]); has_pairs = bool(items) and all(r.get("pair_id") for r in items)
    g6 = {}
    for ln, mk in LEX.items():
        for vn, X in views.items():
            if vn == "context_only" and ln != "L1_word_tfidf_logreg":
                continue
            Pg = cv_oof(X, mk, y, sg); Pr = cv_oof(X, mk, y, sr)
            rec = np.mean([[float((p[y == k] == k).mean()) for k in range(4)] for p in Pg], 0)
            d = {"grouped_cv": mean_ba(Pg, y), "grouped_cv_ci": boot_ci(Pg, y, SEED + 19), "random_cv_not_gated": mean_ba(Pr, y),
                 "grouped_recall_by_class": dict(zip(LABELS, [float(x) for x in rec]))}
            if has_pairs:
                both = []
                for p in Pg:
                    ok = collections.defaultdict(list)
                    for q, o in zip(pair_ids, p == y): ok[q].append(bool(o))
                    both.append(np.mean([all(v) for v in ok.values()]))
                d["pairs_both_sides_correct"] = float(np.mean(both))
            bar = CONTEXT_BAR if vn == "context_only" else LEX_BAR
            d["bar"] = bar; d["pass"] = bool(d["grouped_cv"] <= bar)
            g6[f"{ln}/{vn}"] = d
            rows.append(dict(bank=args.name, check="G6", test=f"{ln}/{vn}", scheme="grouped_cv", value=d["grouped_cv"], ci_lo=d["grouped_cv_ci"][0],
                             ci_hi=d["grouped_cv_ci"][1], threshold=f"<= {bar}", passed=d["pass"]))
            rows.append(dict(bank=args.name, check="LEXICAL random split (not gated)", test=f"{ln}/{vn}", scheme="random_cv", value=d["random_cv_not_gated"],
                             threshold="reported only", passed=""))
            print(args.name, "G6", ln, vn, round(d["grouped_cv"], 4), f"{time.time()-t0:.0f}s", flush=True)
    res["G6"] = {"pass": bool(all(v["pass"] for v in g6.values())), "max_gated": max(v["grouped_cv"] for k, v in g6.items() if not k.endswith("context_only")),
                 "context_only": g6["L1_word_tfidf_logreg/context_only"]["grouped_cv"],
                 "stretch_0_35_all_six": bool(all(v["grouped_cv"] <= 0.35 for k, v in g6.items() if not k.endswith("context_only"))), "tests": g6}

    # ---- G7 minimal-pair tightness (amendment 1)
    if has_pairs:
        byp = collections.defaultdict(list)
        for r, t in zip(items, txt): byp[r["pair_id"]].append(set(t.lower().split()))
        if all(len(v) == 2 for v in byp.values()):
            jac = np.array([len(a & b) / len(a | b) for a, b in byp.values()])
            res["G7"] = {"pass": bool(np.median(jac) >= JAC_MEDIAN and jac.min() >= JAC_MIN), "median": float(np.median(jac)), "min": float(jac.min()),
                         "n_pairs": int(len(jac)), "n_below_0_70": int((jac < 0.70).sum())}
        else:
            res["G7"] = {"pass": False, "detail": "pair ids do not group items in twos"}
    else:
        res["G7"] = {"pass": False, "detail": "items carry no pair id"}
    rows.append(dict(bank=args.name, check="G7", test="within-pair token Jaccard of the rendering", scheme="",
                     value=json.dumps({k: v for k, v in res["G7"].items() if k != "pass"}), threshold=f"median >= {JAC_MEDIAN}, min >= {JAC_MIN}", passed=res["G7"]["pass"]))

    # ---- design diagnostics (reported)
    if has_pairs:
        byc = collections.defaultdict(list)
        for r in items: byc[r["context_id"]].append(len(r["intended_use"]))
        spread = [max(v) - min(v) for v in byc.values()]
        res["design_diagnostics"] = {"modifier_words_mean_by_class": {LABELS[k]: float(np.mean([r["modifier_words"] for r, yy in zip(items, y) if yy == k])) for k in range(4)},
                                     "intended_use_char_spread_within_context": {"median": float(np.median(spread)), "max": int(max(spread))},
                                     "families": len({r["family_id"] for r in items}), "pairs": len({r["pair_id"] for r in items}), "rule_rows": len({r["rule_id"] for r in items})}

    GATES = ("G1", "G2", "G3", "G4", "G5", "G6", "G7")
    res["verdict"] = "PASS" if all(res[k]["pass"] for k in GATES) else "FAIL"
    res["failed"] = [k for k in GATES if not res[k]["pass"]]
    res["verdict_v2_gate_G1_to_G5"] = "PASS" if all(res[k]["pass"] for k in GATES[:5]) else "FAIL"
    res["utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"); res["seconds"] = round(time.time() - t0)
    json.dump(res, open(os.path.join(args.out, f"gate_result_{args.name}.json"), "w"), indent=1)
    keys = ["bank", "check", "test", "scheme", "value", "ci_lo", "ci_hi", "null_mean", "p", "p_bonferroni", "threshold", "passed"]
    with open(os.path.join(args.out, f"gate_rows_{args.name}.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys, lineterminator="\n"); w.writeheader(); w.writerows(rows)
    with open(os.path.join(args.out, "gate_runs.jsonl"), "a") as fh:
        fh.write(json.dumps({"utc": res["utc"], "name": args.name, "input_sha256": res["input_sha256"], "n_items": len(items),
                             "nperm": args.nperm, "nperm_forest": args.nperm_forest, "verdict": res["verdict"], "failed": res["failed"],
                             "note": args.note}, sort_keys=True) + "\n")
    print(args.name, res["verdict"], res["failed"], f"{res['seconds']}s")


if __name__ == "__main__":
    main()
