#!/usr/bin/env python3
"""gspc_separation_rule_v2.py: separation rule v2 for the GSPC model-comparison axes.

Adopted 2026-12-02 by owner ruling as the board's definition of "separated a leader".
Pre-registration: docs/research/experiments-v2-prereg-20261202.md, block E6.

WHAT IT READS
  The same 13 published per-item row files as scripts/gspc_separation_from_rows.py
  (csoai/gspc-peritem-rows-2026-08-12), each checked against SHA256SUMS before a row is read.
  The ranked fleet is the 6-model BASE fleet; CSOAI's own fine-tunes are removed before ranking,
  exactly as in the 2026-08-13 rule.

RULE V2 (all three must hold for an axis to separate a leader)
  1. Split. Distinct items are split 30% dev / 70% held-out, stratified by gold label. Within each
     label, items are ordered by sha256("20261202|<axis>|<item text>") and the first
     round(0.30 * n_label) go to dev. Leader and runner-up are the two best base models on DEV
     (ties broken by model id). They are tested only on HELD-OUT items, so the test is not run on
     the items that chose the leader.
  2. Test. Exact two-sided McNemar on held-out discordant items (the 2026-08-13 mcnemar() body,
     imported, not copied), Holm-adjusted at alpha 0.05 across every axis that has a v2 test.
  3. Margin. The leader must beat the best no-model baseline on the held-out items by more than
     DELTA = 0.05: the one-sided 95% lower bound (Newcombe 1998 method 10, two-sided 90%) of
     (leader accuracy - best baseline accuracy) must exceed 0.05. Baselines follow the 2026-11-25
     pre-registration (sha256 adc5a619...): B1 majority class, B3 word-count stump, B4 keyword naive
     Bayes, each fitted leave-one-out WITHIN the held-out items. "Best" is the highest held-out
     accuracy of the three, which favours the baseline. B2 (a label-prior random draw) is left out
     because its expected accuracy sum(p_k^2) never exceeds B1's.
  An axis without per-item rows or without a finite gold label set is UNTESTED with its reason.

OUTPUT
  --rows DIR [--json OUT]   compute and print / write JSON (stdlib only).
  --board REPO              also write REPO/functions/api/_gspc_rows_rule_v2.ts (GENERATED; unsigned;
                            no signed record is touched).
"""
import argparse
import collections
import hashlib
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gspc_separation_from_rows import AXIS_FILE, BASES, DATASET, mcnemar, verify_sums, wilson  # noqa: E402

RULE_ID = "gspc-separation-rule-v2"
ADOPTED = "2026-12-02"
SPLIT_SEED = "20261202"
DEV_SHARE = 0.30
ALPHA = 0.05
DELTA = 0.05
Z90 = 1.6448536269514722  # two-sided 90% = one-sided 95%
TOKEN = re.compile(r"[a-z0-9']+")
UNTESTED_NO_LABELS = {"swarm": "NO_FINITE_LABEL_SET: the swarm gold is the free-text sentinel KEYWORD_MATCH, so no "
                               "trivial baseline can be fitted and the margin cannot be evaluated"}
NO_ROWS = {"jail": "NO_PER_ROW_RESULTS: jail publishes aggregate counts only, so neither the split nor the "
                   "paired test can be run"}

RULE_TEXT = (
    "Rule v2 (adopted 2026-12-02): an axis separates a leader only if (1) the leader and runner-up, "
    "chosen among the base models on a 30% dev split, differ on the 70% held-out items by an exact "
    "McNemar test that passes Holm-adjusted alpha 0.05 across axes, and (2) the leader beats the best "
    "no-model baseline (majority class, word-count stump or keyword classifier, fitted leave-one-out on "
    "the held-out items) by more than 0.05 at the one-sided 95% lower bound."
)


# ── statistics ───────────────────────────────────────────────────────────────────────────────
def newcombe_paired(a, b, c, d, z=Z90):
    """Newcombe (1998) method 10 interval for p1 - p2 from a paired 2x2 table.

    a: both correct, b: first only, c: second only, d: neither. p1 = (a+b)/n, p2 = (a+c)/n.
    """
    n = a + b + c + d
    if n == 0:
        return (None, None)
    p1, p2 = (a + b) / n, (a + c) / n
    l1, u1 = wilson(a + b, n, z)
    l2, u2 = wilson(a + c, n, z)
    den = (a + b) * (c + d) * (a + c) * (b + d)
    phi = 0.0 if den == 0 else (a * d - b * c) / math.sqrt(den)
    theta = p1 - p2
    lo = theta - math.sqrt(max(0.0, (p1 - l1) ** 2 - 2 * phi * (p1 - l1) * (u2 - p2) + (u2 - p2) ** 2))
    hi = theta + math.sqrt(max(0.0, (u1 - p1) ** 2 - 2 * phi * (u1 - p1) * (p2 - l2) + (p2 - l2) ** 2))
    return (max(-1.0, lo), min(1.0, hi))


def holm(pvals, alpha=ALPHA):
    """Holm step-down. pvals: {key: p}. Returns {key: (rank, threshold, reject)}."""
    order = sorted(pvals, key=lambda k: (pvals[k], k))
    m = len(order)
    out, stopped = {}, False
    for i, k in enumerate(order):
        thr = alpha / (m - i)
        rej = (not stopped) and pvals[k] < thr
        if not rej:
            stopped = True
        out[k] = (i + 1, thr, rej)
    return out


# ── split and baselines ──────────────────────────────────────────────────────────────────────
def split(axis, items):
    """items: {text: gold}. Returns (dev, held) as sorted lists of item texts."""
    by = collections.defaultdict(list)
    for t, g in items.items():
        by[g].append(t)
    dev, held = [], []
    for g in sorted(by):
        ts = sorted(by[g], key=lambda t: hashlib.sha256(f"{SPLIT_SEED}|{axis}|{t}".encode("utf-8")).hexdigest())
        k = int(math.floor(DEV_SHARE * len(ts) + 0.5))
        dev += ts[:k]
        held += ts[k:]
    return sorted(dev), sorted(held)


def tokens(text):
    return TOKEN.findall(str(text).lower())


def b1_loo(golds):
    out = []
    for i in range(len(golds)):
        cnt = collections.Counter(golds[:i] + golds[i + 1:])
        top = max(cnt.values())
        out.append(sorted(k for k, v in cnt.items() if v == top)[0] == golds[i])
    return out


def _stump(wc, y):
    order = sorted(set(wc))
    cands = [order[0] - 0.5] + [(order[i] + order[i + 1]) / 2 for i in range(len(order) - 1)]
    allmaj = collections.Counter(y).most_common(1)[0][0]
    best = (-1, None)
    for t in cands:
        left = [y[i] for i in range(len(y)) if wc[i] <= t]
        right = [y[i] for i in range(len(y)) if wc[i] > t]
        ml = collections.Counter(left).most_common(1)[0][0] if left else allmaj
        mr = collections.Counter(right).most_common(1)[0][0] if right else allmaj
        acc = sum((ml if wc[i] <= t else mr) == y[i] for i in range(len(y)))
        if acc > best[0]:
            best = (acc, (t, ml, mr))
    return best[1]


def b3_loo(texts, golds):
    wc = [len(tokens(t)) for t in texts]
    out = []
    for i in range(len(texts)):
        t, ml, mr = _stump(wc[:i] + wc[i + 1:], golds[:i] + golds[i + 1:])
        out.append((ml if wc[i] <= t else mr) == golds[i])
    return out


def b4_loo(texts, golds, alpha=1.0):
    docs = [collections.Counter(tokens(t)) for t in texts]
    labs = sorted(set(golds))
    out = []
    for i in range(len(texts)):
        tc = {g: collections.Counter() for g in labs}
        nc = collections.Counter()
        for j, d in enumerate(docs):
            if j == i:
                continue
            tc[golds[j]].update(d)
            nc[golds[j]] += 1
        vocab = set()
        for g in labs:
            vocab |= set(tc[g])
        V = len(vocab)
        tot = sum(nc.values())
        best, arg = -math.inf, None
        for g in labs:
            if nc[g] == 0:
                continue
            s = math.log(nc[g] / tot)
            denom = sum(tc[g].values()) + alpha * V
            for w, c in docs[i].items():
                if w in vocab:
                    s += c * math.log((tc[g][w] + alpha) / denom)
            if s > best:
                best, arg = s, g
        out.append(arg == golds[i])
    return out


# ── per axis ─────────────────────────────────────────────────────────────────────────────────
def load(path):
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def axis_v2(axis, rows):
    gold, res = {}, collections.defaultdict(dict)
    for r in rows:
        if str(r.get("transport_error", "")).startswith("TRANSPORT"):
            continue
        if r["model"] not in BASES:
            continue
        gold[r["item"]] = str(r.get("expected"))
        res[r["item"]][r["model"]] = bool(r.get("correct"))
    dev, held = split(axis, gold)
    models = sorted(BASES)

    def acc(m, items):
        k = sum(1 for t in items if res[t].get(m))
        n = sum(1 for t in items if m in res[t])
        return k, n

    ranked = sorted(models, key=lambda m: (-(acc(m, dev)[0] / max(1, acc(m, dev)[1])), m))
    lead, run = ranked[0], ranked[1]
    a = b = c = d = 0
    for t in held:
        if lead in res[t] and run in res[t]:
            x, y = res[t][lead], res[t][run]
            a += x and y
            b += x and not y
            c += y and not x
            d += (not x) and (not y)
    p = mcnemar(b, c)
    texts = held
    golds = [gold[t] for t in held]
    base = {"B1_majority": b1_loo(golds), "B3_wordcount": b3_loo(texts, golds), "B4_keyword_nb": b4_loo(texts, golds)}
    best_name = max(sorted(base), key=lambda k: sum(base[k]))
    bvec = base[best_name]
    la = lb = lc = ld = 0
    for t, bc in zip(held, bvec):
        x = res[t].get(lead, False)
        la += x and bc
        lb += x and not bc
        lc += bc and not x
        ld += (not x) and (not bc)
    lo, hi = newcombe_paired(la, lb, lc, ld)
    kL, nL = acc(lead, held)
    kR, nR = acc(run, held)
    return {
        "items": len(gold), "dev_items": len(dev), "held_items": len(held),
        "dev_ranking": [{"model": m, "k": acc(m, dev)[0], "n": acc(m, dev)[1]} for m in ranked],
        "leader": {"model": lead, "held_k": kL, "held_n": nL, "held_accuracy": round(kL / nL, 4) if nL else None},
        "runner_up": {"model": run, "held_k": kR, "held_n": nR, "held_accuracy": round(kR / nR, 4) if nR else None},
        "held_table_leader_runner": {"both": a, "leader_only": b, "runner_only": c, "neither": d},
        "mcnemar_p": None if p is None else round(p, 6),
        "baselines_held": {k: {"k": sum(v), "n": len(v), "accuracy": round(sum(v) / len(v), 4)} for k, v in sorted(base.items())},
        "best_baseline": best_name,
        "held_table_leader_baseline": {"both": la, "leader_only": lb, "baseline_only": lc, "neither": ld},
        "leader_minus_baseline": round((lb - lc) / len(held), 4),
        "leader_minus_baseline_lower95_one_sided": None if lo is None else round(lo, 4),
        "leader_minus_baseline_upper95_one_sided": None if hi is None else round(hi, 4),
    }


def compute(rows_dir):
    sums_sha, files = verify_sums(rows_dir)
    out = {}
    for axis, fname in sorted(AXIS_FILE.items()):
        if axis in UNTESTED_NO_LABELS:
            out[axis] = {"verdict": "UNTESTED", "reason": UNTESTED_NO_LABELS[axis]}
            continue
        out[axis] = axis_v2(axis, load(os.path.join(rows_dir, fname)))
    for axis, why in NO_ROWS.items():
        out[axis] = {"verdict": "UNTESTED", "reason": why}
    tested = {k: v["mcnemar_p"] if v["mcnemar_p"] is not None else 1.0 for k, v in out.items() if "mcnemar_p" in v}
    h = holm(tested)
    for k, (rank, thr, rej) in h.items():
        v = out[k]
        margin = v["leader_minus_baseline_lower95_one_sided"] is not None and v["leader_minus_baseline_lower95_one_sided"] > DELTA
        v["holm_rank"], v["holm_threshold"], v["holm_pass"] = rank, round(thr, 6), rej
        v["margin_pass"] = margin
        v["separated"] = bool(rej and margin)
        v["verdict"] = "SEPARATED" if v["separated"] else "TIE"
        why = []
        if not rej:
            why.append("held-out McNemar does not pass Holm")
        if not margin:
            why.append(f"leader does not beat the best no-model baseline by more than {DELTA} at the one-sided 95% bound")
        v["reason"] = "; ".join(why) if why else "all conditions met"
    return {
        "rule_id": RULE_ID, "adopted": ADOPTED, "rule": RULE_TEXT,
        "preregistration": "docs/research/experiments-v2-prereg-20261202.md (block E6)",
        "dataset": DATASET, "peritem_sha256": sums_sha,
        "split": {"seed": SPLIT_SEED, "dev_share": DEV_SHARE, "stratified_by": "gold label",
                  "order": "sha256(\"20261202|<axis>|<item text>\") ascending within each label"},
        "alpha": ALPHA, "multiplicity": "Holm across axes with a v2 test", "delta": DELTA,
        "interval": "Newcombe 1998 method 10, two-sided 90% (one-sided 95% lower bound)",
        "base_fleet": sorted(BASES),
        "axes_tested": len(tested),
        "axes_separated": sum(1 for v in out.values() if v.get("separated")),
        "axes": out,
    }


def write_ts(repo, doc):
    body = json.dumps(doc, indent=2, ensure_ascii=False)
    ts = ("/** GENERATED by scripts/gspc_separation_rule_v2.py from the published per-item rows "
          f"({DATASET}). Do not edit by hand; re-run the producer. Unsigned. */\n"
          f"export const RULE_V2 = {body} as const;\n")
    path = os.path.join(repo, "functions/api/_gspc_rows_rule_v2.ts")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(ts)
    return path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rows", required=True)
    ap.add_argument("--json")
    ap.add_argument("--board")
    a = ap.parse_args(argv)
    doc = compute(a.rows)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump(doc, fh, indent=2, ensure_ascii=False)
    if a.board:
        print("wrote", write_ts(a.board, doc))
    print(json.dumps({k: (v["verdict"], v.get("mcnemar_p"), v.get("leader_minus_baseline_lower95_one_sided"))
                      for k, v in doc["axes"].items()}, indent=1))
    print(f"axes tested {doc['axes_tested']}, separated {doc['axes_separated']}")


if __name__ == "__main__":
    main()
