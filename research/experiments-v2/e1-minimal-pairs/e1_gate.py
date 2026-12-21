#!/usr/bin/env python3
"""E1 validity gate (no model). Pre-registration block E1: baselines B1-B4 of the 2026-11-25
pre-registration, refitted leave-one-out on the items of one split, must score no more than
chance + 0.10 (chance = 1/K for K balanced labels). B2 is reported as its analytic expectation.

Primary (pre-registered): plain leave-one-out (LOO). Diagnostics (not deciding): pair-grouped LOO
(the held-out item's twin is also removed from training), a bigram naive Bayes (grouped LOO), the
B5 shuffled-label control (mean of 100 permutations), and the tokens with the largest label skew.

Usage: python3 e1_gate.py BANK.jsonl --split held|dev --out OUT.json
"""
import argparse
import collections
import json
import math
import random
import re

TOK = re.compile(r"[a-z0-9']+")
Z = 1.959964


def wilson(k, n, z=Z):
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (c - m) / d), min(1.0, (c + m) / d)


def toks(t, bigrams=False):
    w = TOK.findall(t.lower())
    return w + [a + "_" + b for a, b in zip(w, w[1:])] if bigrams else w


def train_ok(i, j, groups, grouped):
    return j != i and (not grouped or groups[j] != groups[i])


def b1(golds, groups, grouped):
    out = []
    for i in range(len(golds)):
        cnt = collections.Counter(golds[j] for j in range(len(golds)) if train_ok(i, j, groups, grouped))
        top = max(cnt.values())
        out.append(sorted(k for k, v in cnt.items() if v == top)[0] == golds[i])
    return out


def b3(texts, golds, groups, grouped):
    wc = [len(toks(t)) for t in texts]
    out = []
    for i in range(len(texts)):
        idx = [j for j in range(len(texts)) if train_ok(i, j, groups, grouped)]
        w = [wc[j] for j in idx]
        y = [golds[j] for j in idx]
        order = sorted(set(w))
        cands = [order[0] - 0.5] + [(order[k] + order[k + 1]) / 2 for k in range(len(order) - 1)]
        allmaj = collections.Counter(y).most_common(1)[0][0]
        best = (-1, None)
        for t in cands:
            left = [y[k] for k in range(len(y)) if w[k] <= t]
            right = [y[k] for k in range(len(y)) if w[k] > t]
            ml = collections.Counter(left).most_common(1)[0][0] if left else allmaj
            mr = collections.Counter(right).most_common(1)[0][0] if right else allmaj
            acc = sum((ml if w[k] <= t else mr) == y[k] for k in range(len(y)))
            if acc > best[0]:
                best = (acc, (t, ml, mr))
        t, ml, mr = best[1]
        out.append((ml if wc[i] <= t else mr) == golds[i])
    return out


def nb(texts, golds, groups, grouped, bigrams=False, alpha=1.0):
    docs = [collections.Counter(toks(t, bigrams)) for t in texts]
    labs = sorted(set(golds))
    tot_c = {g: collections.Counter() for g in labs}
    n_c = collections.Counter(golds)
    for d, g in zip(docs, golds):
        tot_c[g].update(d)
    out = []
    for i in range(len(texts)):
        rm = [j for j in range(len(texts)) if not train_ok(i, j, groups, grouped)]
        tc = {g: tot_c[g].copy() for g in labs}
        nc = n_c.copy()
        for j in rm:
            tc[golds[j]].subtract(docs[j])
            nc[golds[j]] -= 1
        vocab = {w for g in labs for w, c in tc[g].items() if c > 0}
        V = len(vocab)
        N = sum(nc.values())
        best, arg = -math.inf, None
        for g in labs:
            if nc[g] <= 0:
                continue
            s = math.log(nc[g] / N)
            den = sum(c for c in tc[g].values() if c > 0) + alpha * V
            for w, c in docs[i].items():
                if w in vocab:
                    s += c * math.log((max(tc[g][w], 0) + alpha) / den)
            if s > best:
                best, arg = s, g
        out.append(arg == golds[i])
    return out


def skew(texts, golds, top=12):
    labs = sorted(set(golds))
    df = collections.defaultdict(collections.Counter)
    for t, g in zip(texts, golds):
        for w in set(toks(t)):
            df[w][g] += 1
    prior = collections.Counter(golds)
    rows = []
    for w, c in df.items():
        n = sum(c.values())
        if n < 8:
            continue
        g, k = c.most_common(1)[0]
        rows.append((round(k / n - prior[g] / len(golds), 3), w, g, n))
    rows.sort(reverse=True)
    return rows[:top]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bank")
    ap.add_argument("--split", required=True, choices=["dev", "held", "all"])
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    items = [json.loads(l) for l in open(a.bank, encoding="utf-8") if l.strip()]
    items = [it for it in items if a.split == "all" or it.get("split") == a.split]
    texts, golds, groups = [it["text"] for it in items], [it["label"] for it in items], [it["pair_id"] for it in items]
    K = len(set(golds))
    n = len(items)
    prior = collections.Counter(golds)
    chance = 1 / K
    res = {}
    for name, fn in (("B1_majority", lambda g: b1(golds, groups, g)), ("B3_wordcount", lambda g: b3(texts, golds, groups, g)),
                     ("B4_keyword_nb", lambda g: nb(texts, golds, groups, g))):
        for grouped in (False, True):
            v = fn(grouped)
            k = sum(v)
            lo, hi = wilson(k, n)
            res[f"{name}{'_pairgrouped' if grouped else ''}"] = {"k": k, "n": n, "acc": round(k / n, 4), "lo": round(lo, 4), "hi": round(hi, 4)}
    v = nb(texts, golds, groups, True, bigrams=True)
    res["diag_bigram_nb_pairgrouped"] = {"k": sum(v), "n": n, "acc": round(sum(v) / n, 4)}
    rng = random.Random(20261125)
    perms = []
    for i in range(100):
        g2 = golds[:]
        random.Random(20261125 + i).shuffle(g2)
        perms.append(sum(a_ == b_ for a_, b_ in zip(nb(texts, g2, groups, False), [True] * n)) / n)
    res["B5_shuffled_nb_mean100"] = {"acc": round(sum(perms) / len(perms), 4)}
    b2 = sum((c / n) ** 2 for c in prior.values())
    primary = max(res[k]["acc"] for k in ("B1_majority", "B3_wordcount", "B4_keyword_nb"))
    out = {
        "bank": a.bank, "split": a.split, "n": n, "labels": dict(prior), "K": K, "chance": round(chance, 4),
        "gate_threshold": round(chance + 0.10, 4), "B2_prior_random_expected": round(b2, 4),
        "baselines": res, "best_primary": primary, "gate_pass": primary <= chance + 0.10,
        "diag_best_pairgrouped": max(res[k]["acc"] for k in ("B1_majority_pairgrouped", "B3_wordcount_pairgrouped", "B4_keyword_nb_pairgrouped")),
        "top_skewed_tokens": skew(texts, golds),
    }
    json.dump(out, open(a.out, "w"), indent=1)
    print(json.dumps({k: out[k] for k in ("split", "n", "labels", "gate_threshold", "best_primary", "gate_pass", "diag_best_pairgrouped")}))
    print({k: v["acc"] for k, v in res.items()})
    print(out["top_skewed_tokens"][:8])


if __name__ == "__main__":
    main()
