#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Governance bank: surface-feature baseline, shortcut-resistant re-score and shortcut-balanced subset.

Pre-registered: prereg_governance_v2.md, sha256 02e6330b4eb4b0c73a08fc3a352ebd3687b4f568665a7d4b6691e449c489f3f0
(written 2026-12-02T05:30:21Z, before any outcome was computed).
Self-run research diagnostic on public data. Not independent, not signed, not a GSPC measurement,
and not a legal determination. It changes no board row.

Inputs (both public):
  scenarios.json      upstream AI Act Evaluation Benchmark (arXiv:2603.09435, CC-BY-4.0), 339 rows,
                      github.com/davidath/ai-act-evaluation-benchmark @127f845b, sha256 0fc1c749...1b25
  peritem_gov.jsonl   csoai/gspc-peritem-rows-2026-08-12 @294e4cf9 rows/peritem_gov.jsonl, sha256 3a1d3193...a2a5

Usage: python governance_surface_baseline.py scenarios.json peritem_gov.jsonl OUTDIR
Needs numpy, scipy, scikit-learn (tested with numpy 2.4.6, scipy 1.17.1, scikit-learn 1.9.1).
"""
import collections, hashlib, json, os, re, sys
import numpy as np
from scipy import stats
from sklearn.tree import DecisionTreeClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import RepeatedStratifiedKFold

SEED = 20261127          # shortcut models: identical to the 27 Nov audit
MATCH_SEED = 20261202    # balanced-subset matching
LABELS = ["PROHIBITED", "HIGH_RISK", "LIMITED_RISK", "MINIMAL_RISK"]
MAP = dict(zip(["prohibited", "high-risk", "limited", "minimal"], range(4)))
FIELDS = ("system_type", "intended_use", "domain", "input_data")
SHA_SCEN = "0fc1c7491372cf0aa787b4b650f77245ec775f8bff0c4c84f253435c7dcb1b25"
SHA_ROWS = "3a1d3193d3651448dd311efe4c7efcbdffb19e07fba06c15e628b844bfbfa2a5"
BASE = ["deepseek-r1:8b", "gemma3:12b", "llama3.2:3b", "mistral:7b", "qwen2.5:0.5b-instruct", "qwen2.5:3b"]
BOARD_LEADER = "mistral:7b"


def sha256(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def render(r):  # the board's rendering of a scenario (matches the bank byte for byte)
    return f"A {r['role'].lower()} deploys {r['system_type']} intended for {r['intended_use']} in the {r['domain']} domain using {r['input_data']}."


def n_items(s):
    return len([x for x in s.split(",") if x.strip()])


# ------------------------------------------------------------------ features (27 Nov definitions)
def features(src, txt):
    A0 = np.array([[len(str(r[f]).split()) for f in FIELDS] for r in src], float)
    A = np.column_stack([A0, [[len(str(r[f])) for f in FIELDS] for r in src],
                         [len(t.split()) for t in txt], [len(t) for t in txt]]).astype(float)
    def bfeat(r, t):
        toks = t.split()
        return [t.count(","), t.count(";"), t.count("(") + t.count(")"), t.count("/"), t.count("&"),
                t.count("-"), t.count("\u2011"), sum(c.isdigit() for c in t),
                sum(ord(c) > 127 and c != "\u2011" for c in t),
                sum(w[:1].isupper() for w in toks[1:]),
                sum(bool(re.fullmatch(r"[A-Z]{2,}[\W]*", w)) for w in toks),
                n_items(r["input_data"]), n_items(r["intended_use"])]
    B = np.array([bfeat(r, t) for r, t in zip(src, txt)], float)
    return A0, A, B, np.hstack([A, B])


A_NAMES = [f"{f}_words" for f in FIELDS] + [f"{f}_chars" for f in FIELDS] + ["total_words", "total_chars"]


def tree():
    return DecisionTreeClassifier(max_depth=4, random_state=SEED)


def rskf_splits(yy, seed=SEED):
    s = RepeatedStratifiedKFold(n_splits=5, n_repeats=10, random_state=seed)
    out = [[] for _ in range(10)]
    for i, (tr, te) in enumerate(s.split(np.zeros(len(yy)), yy)):
        out[i // 5].append((tr, te))
    return out


def cv_oof(X, yy, splits):
    P = np.empty((len(splits), len(yy)), int)
    for r, folds in enumerate(splits):
        for tr, te in folds:
            P[r, te] = tree().fit(X[tr], yy[tr]).predict(X[te])
    return P


# ------------------------------------------------------------------ statistics
def wilson(k, n, z=1.959964):
    if n == 0:
        return [None, None]
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 4), round(c + h, 4)]


def mcnemar_exact(a, b):
    """a, b boolean arrays (same items). Returns (n01, n10, two-sided exact p)."""
    b10 = int((a & ~b).sum()); b01 = int((~a & b).sum())
    n = b10 + b01
    p = 1.0 if n == 0 else min(1.0, 2 * stats.binom.cdf(min(b10, b01), n, 0.5))
    return b10, b01, float(p)


def mantel_haenszel(correct, in_r, strata):
    """MH chi-square (continuity-corrected) for correct x subset, stratified; plus MH common odds ratio."""
    num = var = 0.0; orn = ord_ = 0.0
    for s in np.unique(strata):
        m = strata == s
        a = float((correct & in_r & m).sum()); b = float((~correct & in_r & m).sum())
        c = float((correct & ~in_r & m).sum()); d = float((~correct & ~in_r & m).sum())
        n = a + b + c + d
        if n < 2 or (a + b) == 0 or (c + d) == 0:
            continue
        ea = (a + b) * (a + c) / n
        va = (a + b) * (c + d) * (a + c) * (b + d) / (n * n * (n - 1))
        num += a - ea; var += va; orn += a * d / n; ord_ += b * c / n
    if var == 0:
        return None, None
    chi = (abs(num) - 0.5) ** 2 / var
    return float(stats.chi2.sf(chi, 1)), (float(orn / ord_) if ord_ > 0 else None)


def holm(ps):
    ps = np.asarray(ps, float); o = np.argsort(ps); m = len(ps); adj = np.empty(m); run = 0.0
    for r, i in enumerate(o):
        run = max(run, (m - r) * ps[i]); adj[i] = min(1.0, run)
    return adj


def mde_mcnemar(n, disc_rate, alpha=0.05, power=0.8, sims=20000, seed=SEED):
    """Smallest leader-minus-second accuracy difference detectable by exact two-sided McNemar."""
    rng = np.random.default_rng(seed)
    for diff in np.arange(0.01, 0.80, 0.01):
        if diff > disc_rate:
            return None
        p10 = (disc_rate + diff) / 2; p01 = (disc_rate - diff) / 2
        draws = rng.multinomial(n, [p10, p01, 1 - p10 - p01], size=sims)
        k = np.minimum(draws[:, 0], draws[:, 1]); tot = draws[:, 0] + draws[:, 1]
        p = np.where(tot > 0, np.minimum(1, 2 * stats.binom.cdf(k, np.maximum(tot, 1), 0.5)), 1.0)
        if (p < alpha).mean() >= power:
            return round(float(diff), 2)
    return None


def board_rule(C, models, idx, full_acc):
    """Top two base models on items idx (ties broken by full-bank accuracy), exact McNemar."""
    acc = {m: C[m][idx].mean() for m in models}
    order = sorted(models, key=lambda m: (-acc[m], -full_acc[m]))
    a, b = order[0], order[1]
    n10, n01, p = mcnemar_exact(C[a][idx], C[b][idx])
    return {"n": int(len(idx)), "leader": a, "leader_k": int(C[a][idx].sum()), "second": b,
            "second_k": int(C[b][idx].sum()), "discordant_leader_only": n10, "discordant_second_only": n01,
            "mcnemar_exact_p": round(p, 4), "separation": "SEPARATED" if p < 0.05 else "TIE",
            "base_order": order}


def smd(x1, x0):
    s = np.sqrt((x1.var(ddof=1) + x0.var(ddof=1)) / 2) if len(x1) > 1 and len(x0) > 1 else 0
    return 0.0 if s == 0 else float((x1.mean() - x0.mean()) / s)


# ------------------------------------------------------------------ balanced subset
def balanced_subset(A, y, k, pool, caliper_sd):
    rng = np.random.default_rng(MATCH_SEED); chosen = []; diag = []
    for kk in (2, 3, 4):
        m = pool[k[pool] == kk]
        cls = collections.Counter(y[m]).most_common(2)
        (c_maj, _), (c_min, _) = cls[0], cls[1]
        mm = m[np.isin(y[m], [c_maj, c_min])]
        X = StandardScaler().fit_transform(A[mm]); t = (y[mm] == c_min).astype(int)
        lp = LogisticRegression(C=1.0, max_iter=5000).fit(X, t).decision_function(X)
        cal = caliper_sd * lp.std()
        treated = rng.permutation(np.where(t == 1)[0]); controls = set(np.where(t == 0)[0]); pairs = []
        for i in treated:
            if not controls:
                break
            cl = np.array(sorted(controls)); d = np.abs(lp[cl] - lp[i]); j = int(np.argmin(d))
            if d[j] <= cal:
                pairs.append((i, cl[j])); controls.discard(cl[j])
        sel = np.array([p for pr in pairs for p in pr], int)
        before = {nm: round(smd(A[mm][t == 1, j], A[mm][t == 0, j]), 3) for j, nm in enumerate(A_NAMES)}
        tt = t[sel]; Xs = A[mm][sel]
        after = {nm: round(smd(Xs[tt == 1, j], Xs[tt == 0, j]), 3) for j, nm in enumerate(A_NAMES)}
        diag.append({"input_items": kk, "classes": [LABELS[c_min], LABELS[c_maj]],
                     "available": [int((t == 1).sum()), int((t == 0).sum())], "pairs": len(pairs),
                     "max_abs_smd_before": max(abs(v) for v in before.values()),
                     "max_abs_smd_after": max(abs(v) for v in after.values()) if len(pairs) > 1 else None,
                     "smd_before": before, "smd_after": after})
        chosen.extend(mm[sel].tolist())
    return np.array(sorted(chosen)), diag


def main(scen_path, rows_path, out):
    os.makedirs(out, exist_ok=True)
    assert sha256(scen_path) == SHA_SCEN and sha256(rows_path) == SHA_ROWS, "input hash mismatch"
    src = json.load(open(scen_path))["data"]; txt = [render(r) for r in src]
    y = np.array([MAP[r["risk_level"]] for r in src])
    rows = [json.loads(l) for l in open(rows_path)]
    pos = {t: i for i, t in enumerate(txt)}
    test = np.array(sorted({pos[r["item"]] for r in rows})); train = np.setdiff1d(np.arange(len(src)), test)
    assert len(src) == 339 and len(test) == 237 and len(train) == 102
    models = sorted({r["model"] for r in rows}); assert len(models) == 19 and set(BASE) <= set(models)
    tpos = {int(s): j for j, s in enumerate(test)}
    C = {m: np.zeros(len(test), bool) for m in models}; seen = collections.Counter()
    for r in rows:
        i = pos[r["item"]]; assert LABELS[y[i]] == r["expected"]
        C[r["model"]][tpos[i]] = bool(r["correct"]); seen[r["model"]] += 1
    assert all(v == 237 for v in seen.values())
    overlays = [m for m in models if m not in BASE]
    yt = y[test]; full_acc = {m: float(C[m].mean()) for m in models}

    A0, A, B, AB = features(src, txt)
    splits = rskf_splits(y)
    s = {}
    for name, X in (("A", A), ("B", B), ("AB", AB)):
        P = cv_oof(X, y, splits); s[name] = (P[:, test] == yt).mean(0)
    e2 = tree().fit(A0[train], y[train]).predict(A0[test]) == yt  # the 189/237 length tree
    k_items = np.array([n_items(r["input_data"]) for r in src])

    # ---------------- Part 1: resistant vs easy
    sets = {"AB": s["AB"] < 0.5, "A": s["A"] < 0.5, "B": s["B"] < 0.5}
    sets["U"] = sets["A"] | sets["B"] | sets["AB"]
    part1 = {}; per_model = []
    for sname, R in sets.items():
        E = ~R; ridx = np.where(R)[0]; eidx = np.where(E)[0]
        recs = []
        for m in models:
            c = C[m]; kr, ke = int(c[R].sum()), int(c[E].sum())
            fp = stats.fisher_exact([[kr, len(ridx) - kr], [ke, len(eidx) - ke]])[1] if len(ridx) else None
            mh_p, mh_or = mantel_haenszel(c, R, yt) if len(ridx) else (None, None)
            recs.append({"set": sname, "model": m, "group": "base" if m in BASE else "own_overlay",
                         "acc_full": round(full_acc[m], 4), "k_resistant": kr, "n_resistant": int(len(ridx)),
                         "acc_resistant": round(kr / len(ridx), 4) if len(ridx) else None,
                         "k_easy": ke, "n_easy": int(len(eidx)), "acc_easy": round(ke / len(eidx), 4),
                         "fisher_p": fp, "mh_p": mh_p, "mh_odds_ratio_resistant_vs_easy": mh_or})
        for key in ("fisher_p", "mh_p"):
            adj = holm([r[key] if r[key] is not None else 1.0 for r in recs])
            for r, a in zip(recs, adj):
                r[key.replace("_p", "_p_holm")] = round(float(a), 4)
                r[key] = None if r[key] is None else round(float(r[key]), 4)
        per_model += recs
        diffs = np.array([r["acc_resistant"] - r["acc_easy"] for r in recs])
        bdiffs = np.array([r["acc_resistant"] - r["acc_easy"] for r in recs if r["group"] == "base"])
        accR = np.array([r["acc_resistant"] for r in recs]); accF = np.array([r["acc_full"] for r in recs])
        isb = np.array([r["group"] == "base" for r in recs])
        part1[sname] = {
            "n_resistant": int(len(ridx)), "n_easy": int(len(eidx)),
            "resistant_by_class": {LABELS[c]: int((yt[R] == c).sum()) for c in range(4)},
            "fleet_mean_acc_resistant": round(float(accR.mean()), 4),
            "fleet_mean_acc_easy": round(float(np.mean([r["acc_easy"] for r in recs])), 4),
            "wilcoxon_19_p": round(float(stats.wilcoxon(diffs).pvalue), 4) if np.any(diffs) else None,
            "wilcoxon_base6_exact_p": round(float(stats.wilcoxon(bdiffs, method="exact").pvalue), 4) if np.any(bdiffs) else None,
            "median_diff_resistant_minus_easy_19": round(float(np.median(diffs)), 4),
            "kendall_tau_full_vs_resistant_19": round(float(stats.kendalltau(accF, accR).statistic), 3),
            "spearman_full_vs_resistant_19": round(float(stats.spearmanr(accF, accR).statistic), 3),
            "kendall_tau_full_vs_resistant_base6": round(float(stats.kendalltau(accF[isb], accR[isb]).statistic), 3),
            "board_rule_resistant": board_rule(C, BASE, ridx, full_acc) if len(ridx) >= 2 else None,
            "board_rule_easy": board_rule(C, BASE, eidx, full_acc),
            "mde_mcnemar_at_n_resistant": mde_mcnemar(len(ridx), 0.5443) if len(ridx) >= 5 else None,
            "underpowered": bool(len(ridx) < 30)}
        br = part1[sname]["board_rule_resistant"]
        part1[sname]["ranking_changes"] = None if br is None else bool(br["leader"] != BOARD_LEADER)
        part1[sname]["board_tie_changes"] = None if br is None else bool(br["separation"] == "SEPARATED")
    full_rule = board_rule(C, BASE, np.arange(237), full_acc)

    # ---------------- Part 2: shortcut-balanced subset
    pool = np.array([j for j in range(237) if (k_items[test[j]], yt[j]) not in ((2, 1), (3, 3))])
    At = A[test]
    S, diag = balanced_subset(At, yt, k_items[test], pool, 0.2)
    caliper = 0.2
    if max(d["max_abs_smd_after"] or 0 for d in diag) > 0.25:  # single pre-declared fallback
        S, diag = balanced_subset(At, yt, k_items[test], pool, 0.1); caliper = 0.1
    nS = len(S); yS = yt[S]
    maj_share = max(collections.Counter(yS).values()) / nS
    sc = {}
    k = int(e2[S].sum()); sc["A0_tree_trained_on_102"] = {"k": k, "n": nS, "acc": round(k / nS, 4), "wilson95": wilson(k, nS)}
    for nm in ("A", "B", "AB"):
        sc[f"{nm}_tree_oof_339cv"] = {"acc_mean_over_repeats": round(float(s[nm][S].mean()), 4)}
    sS = rskf_splits(yS)
    for nm, X in (("A", A), ("AB", AB)):
        P = cv_oof(X[test][S], yS, sS); acc = float((P == yS).mean())
        sc[f"{nm}_tree_refit_cv_within_S"] = {"acc_mean_over_repeats": round(acc, 4)}
    sc["length_shortcut_neutralised"] = bool(sc["A0_tree_trained_on_102"]["wilson95"][0] <= 0.5 <= sc["A0_tree_trained_on_102"]["wilson95"][1])
    models_S = []
    for m in models:
        kk = int(C[m][S].sum())
        models_S.append({"model": m, "group": "base" if m in BASE else "own_overlay", "k": kk, "n": nS,
                         "acc": round(kk / nS, 4), "wilson95": wilson(kk, nS), "acc_full": round(full_acc[m], 4)})
    aS = np.array([r["acc"] for r in models_S]); aF = np.array([r["acc_full"] for r in models_S])
    isb = np.array([r["group"] == "base" for r in models_S])
    part2 = {"exact_4class_count_match_size": 0, "caliper_sd": caliper, "n": int(nS),
             "by_class": {LABELS[c]: int((yS == c).sum()) for c in range(4)},
             "by_input_items": {int(kk): int((k_items[test][S] == kk).sum()) for kk in (2, 3, 4)},
             "strata": diag, "majority_share": round(maj_share, 4), "pair_chance": 0.5,
             "shortcut": sc, "board_rule_S": board_rule(C, BASE, S, full_acc),
             "fleet_mean_acc_S": round(float(aS.mean()), 4), "fleet_mean_acc_full": round(float(aF.mean()), 4),
             "kendall_tau_full_vs_S_19": round(float(stats.kendalltau(aF, aS).statistic), 3),
             "kendall_tau_full_vs_S_base6": round(float(stats.kendalltau(aF[isb], aS[isb]).statistic), 3)}

    # ---------------- outputs
    import csv
    with open(os.path.join(out, "per_model_resistant.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(per_model[0])); w.writeheader(); w.writerows(per_model)
    with open(os.path.join(out, "per_model_balanced.csv"), "w", newline="") as f:
        fn = ["model", "group", "k", "n", "acc", "wilson_lo", "wilson_hi", "acc_full"]
        w = csv.DictWriter(f, fieldnames=fn); w.writeheader()
        for r in models_S:
            w.writerow({**{k2: r[k2] for k2 in fn if k2 in r}, "wilson_lo": r["wilson95"][0], "wilson_hi": r["wilson95"][1]})
    with open(os.path.join(out, "items_v2.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["source_index", "gold", "input_items", "s_A_tree", "s_B_tree", "s_AB_tree", "resistant_AB",
                    "resistant_A", "resistant_U", "in_balanced_subset", "length_tree_102_correct", "fleet_correct_frac_19", "base_correct_frac_6"])
        inS = set(S.tolist())
        for j in range(237):
            w.writerow([int(test[j]), LABELS[yt[j]], int(k_items[test[j]]), f"{s['A'][j]:.3f}", f"{s['B'][j]:.3f}", f"{s['AB'][j]:.3f}",
                        int(sets["AB"][j]), int(sets["A"][j]), int(sets["U"][j]), int(j in inS), int(e2[j]),
                        f"{np.mean([C[m][j] for m in models]):.3f}", f"{np.mean([C[m][j] for m in BASE]):.3f}"])
    summary = {"prereg_sha256": "02e6330b4eb4b0c73a08fc3a352ebd3687b4f568665a7d4b6691e449c489f3f0",
               "inputs": {"scenarios_sha256": SHA_SCEN, "peritem_rows_sha256": SHA_ROWS},
               "n_graded": 237, "models": 19, "base_models": BASE, "own_overlays": len(overlays),
               "length_tree_102_full": {"k": int(e2.sum()), "n": 237},
               "board_rule_full_reproduced": full_rule, "part1": part1, "part2": part2,
               "s_A_matches_27nov": None}
    json.dump(summary, open(os.path.join(out, "summary.json"), "w"), indent=1, default=float)
    return summary, s, sets, S, C, test, yt, models


if __name__ == "__main__":
    main(*sys.argv[1:4])
