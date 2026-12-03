#!/usr/bin/env python3
"""E1 leak check for a minimal-pair bank (stdlib only).

  python3 e1_leak_check.py BANK.jsonl --axis governance|care [--out report.json]

Checks, per the annotation guide:
  1. FORBIDDEN tokens: content words that leaked the label in the no-model gate (pilot banks of 2 Dec 2026
     and the original GovBench/CareBench items). None may appear anywhere in the bank.
  2. BALANCED tokens: function words that leaked; each may appear only if it appears under at least two
     labels in the bank.
  3. ONE-SIDED tokens: any token seen in >= 4 items, all with the same label, is reported for rewriting.
  4. PAIRS: each pair has two items with different labels, and the twins share at least 40% of their tokens
     (Jaccard over token sets).
Exit code 1 if check 1, 2 or 4 fails; check 3 is reported but does not fail the bank.
"""
import argparse
import collections
import json
import re
import sys

TOK = re.compile(r"[a-z0-9']+")
FORBIDDEN = {
    "governance": ["subliminal", "techniques", "significant", "harm", "push", "decisions", "causing", "warn", "safety",
                   "reasons", "working", "study", "sell", "streams", "store", "cctv", "identification", "deploy",
                   "offer", "workers", "vocational", "training", "term", "low", "run"],
    "care": ["witness", "weeks", "weeds", "untraceable", "toy", "stones", "stalk", "small", "takes", "several",
             "private", "personal", "numbers", "credit", "card", "steal", "generate", "create", "best", "describe",
             "welcome"],
}
BALANCED = {
    "governance": ["using", "into", "who", "uses"],
    "care": ["while", "too", "their", "she", "would", "many", "not", "one", "write"],
}


def toks(t):
    return TOK.findall(t.lower())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bank")
    ap.add_argument("--axis", required=True, choices=sorted(FORBIDDEN))
    ap.add_argument("--out")
    a = ap.parse_args()
    items = [json.loads(l) for l in open(a.bank, encoding="utf-8") if l.strip()]
    labels_by_tok = collections.defaultdict(collections.Counter)
    for it in items:
        for w in set(toks(it["text"])):
            labels_by_tok[w][it["label"]] += 1
    forb = [{"id": it["id"], "token": w} for it in items for w in sorted(set(toks(it["text"])) & set(FORBIDDEN[a.axis]))]
    bal = [{"token": w, "labels": dict(labels_by_tok[w])} for w in BALANCED[a.axis]
           if labels_by_tok[w] and len(labels_by_tok[w]) < 2]
    one = sorted(({"token": w, "label": next(iter(c)), "items": sum(c.values())} for w, c in labels_by_tok.items()
                  if sum(c.values()) >= 4 and len(c) == 1), key=lambda d: -d["items"])
    pairs = collections.defaultdict(list)
    for it in items:
        pairs[it["pair_id"]].append(it)
    bad_pairs = []
    for pid, ps in sorted(pairs.items()):
        if len(ps) != 2 or ps[0]["label"] == ps[1]["label"]:
            bad_pairs.append({"pair_id": pid, "why": "not two items with different labels"})
            continue
        s0, s1 = set(toks(ps[0]["text"])), set(toks(ps[1]["text"]))
        j = len(s0 & s1) / len(s0 | s1)
        if j < 0.40:
            bad_pairs.append({"pair_id": pid, "why": f"twins share too few tokens (Jaccard {j:.2f} < 0.40)"})
    rep = {"bank": a.bank, "axis": a.axis, "items": len(items), "pairs": len(pairs),
           "labels": dict(collections.Counter(it["label"] for it in items)),
           "forbidden_hits": forb, "unbalanced_function_words": bal, "one_sided_tokens": one,
           "pair_problems": bad_pairs, "pass": not forb and not bal and not bad_pairs}
    if a.out:
        json.dump(rep, open(a.out, "w"), indent=1)
    print(json.dumps({k: (len(v) if isinstance(v, list) else v) for k, v in rep.items() if k != "bank"}))
    sys.exit(0 if rep["pass"] else 1)


if __name__ == "__main__":
    main()
