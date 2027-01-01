#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Deterministic generator for the governance bank v2.1 CANDIDATE (research; not an admitted bank).

Reads rule_table.csv and families.csv next to this file, writes items.jsonl.
Same inputs + same seed -> byte-identical output.  Labels follow the rule table, which has had
NO qualified legal review.  Standard library only.

Difference from v2 (PREREGISTRATION_AMENDMENT_1.md): the operational modifiers are drawn once per
family-context and shared by its four items, so the four items differ only in the rule row's text.

  python3 generate.py            # write items.jsonl
  python3 generate.py --check    # regenerate in memory and compare with items.jsonl
"""
import csv, hashlib, itertools, json, os, random, re, sys

SEED = 20261204
HERE = os.path.dirname(os.path.abspath(__file__))
N_CONTEXTS = 6
ROLES = ["Provider", "Deployer"]
LETTER = {"prohibited": "P", "high-risk": "H", "limited": "L", "minimal": "M"}
FORBIDDEN = re.compile(r"[^a-z ]")           # intended_use: lower-case ASCII letters and spaces only
PADS = [
    ("time", "daily"), ("time", "weekly"), ("time", "nightly"), ("time", "routinely"), ("time", "continuously"),
    ("time", "all year"), ("time", "each weekday"), ("time", "every month"), ("time", "most evenings"),
    ("time", "at weekends"), ("time", "without interruption"), ("time", "all year round"),
    ("time", "on weekday mornings"), ("time", "from next quarter"), ("time", "on a rolling basis"),
    ("time", "during the busiest months"), ("time", "from the first day"),
    ("terms", "as standard"), ("terms", "by default"), ("terms", "as a subscription"), ("terms", "under annual licence"),
    ("terms", "for a fee"), ("terms", "as a managed service"), ("terms", "under a fixed fee"), ("terms", "at no extra cost"),
    ("tech", "on premises"), ("tech", "in house"), ("tech", "on existing hardware"), ("tech", "with weekly updates"),
    ("tech", "in two languages"), ("tech", "on servers it owns"),
    ("place", "on site"), ("place", "across all sites"), ("place", "at every site"), ("place", "at the main site"),
]


def rng_for(*parts):
    h = hashlib.sha256(("|".join(str(p) for p in (SEED,) + parts)).encode()).digest()
    return random.Random(int.from_bytes(h[:8], "big"))


def pad_options(n_words):
    out = []
    for k in (1, 2, 3):
        for combo in itertools.combinations(range(len(PADS)), k):
            if len({PADS[i][0] for i in combo}) < k:
                continue
            if sum(len(PADS[i][1].split()) for i in combo) == n_words:
                out.append(combo)
    return out


def load(here=HERE):
    with open(os.path.join(here, "rule_table.csv"), newline="", encoding="utf-8") as fh:
        rules = list(csv.DictReader(fh))
    with open(os.path.join(here, "families.csv"), newline="", encoding="utf-8") as fh:
        fams = list(csv.DictReader(fh))
    return rules, fams


def build(rules=None, fams=None):
    if rules is None:
        rules, fams = load()
    by_fam = {}
    for r in rules:
        by_fam.setdefault(r["family_id"], []).append(r)
    items = []
    for f in fams:
        fid = f["family_id"]
        rr = by_fam[fid]
        assert sorted(LETTER[r["risk_level"]] for r in rr) == ["H", "L", "M", "P"], fid
        settings = f["settings"].split("|"); stypes = f["system_types"].split("|"); pool = f["data_pool"].split("|")
        assert len(settings) == N_CONTEXTS
        g = rng_for(fid, "plan")
        ks = [2, 2, 3, 3, 4, 4]; g.shuffle(ks)                    # input-item counts, shared by the four items
        roles = ROLES * 3; g.shuffle(roles)
        sts = stypes * 2; g.shuffle(sts)
        ds = [2, 2, 3, 3, 4, 4]; g.shuffle(ds)                    # modifier words, shared by the four items
        for c in range(N_CONTEXTS):
            gc = rng_for(fid, c)
            data = gc.sample(pool, ks[c])
            input_data = ", ".join(data); input_data = input_data[0].upper() + input_data[1:]
            combo = list(gc.choice(pad_options(ds[c]))); gc.shuffle(combo)
            pads = [PADS[i][1] for i in combo]                    # one draw, shared by the four items
            base = [r["intended_use_template"].replace("{S}", settings[c]) for r in rr]
            assert len({len(b.split()) for b in base}) == 1, (fid, "word counts differ")
            for r, b in zip(rr, base):
                intended = b + " " + " ".join(pads)
                assert not FORBIDDEN.search(intended), (fid, intended)
                role = roles[c]
                item = {
                    "item_id": f"GB21C-{fid}-c{c}-{LETTER[r['risk_level']]}",
                    "family_id": fid, "context_id": f"{fid}-c{c}",
                    "pair_id": f"{fid}-{r['pair_slot']}-c{c}", "pair_type": r["pair_type"],
                    "rule_id": r["rule_id"], "risk_level": r["risk_level"],
                    "provision": r["provision"], "decisive_fact": r["decisive_fact"],
                    "role": role, "system_type": sts[c], "intended_use": intended,
                    "domain": f["domain"], "input_data": input_data,
                    "modifier_words": ds[c], "modifiers": "; ".join(pads),
                }
                item["scenario"] = (f"A {role.lower()} deploys {item['system_type']} intended for {intended} "
                                    f"in the {item['domain']} domain using {input_data}.")
                items.append(item)
    return items


def serialise(items):
    return "".join(json.dumps(it, ensure_ascii=False, sort_keys=True) + "\n" for it in items)


def main():
    items = build()
    jl = serialise(items)
    assert serialise(build()) == jl, "generator is not deterministic"
    pj = os.path.join(HERE, "items.jsonl")
    if "--check" in sys.argv:
        ok = open(pj, encoding="utf-8").read() == jl
        print("items.jsonl reproduces:", ok, hashlib.sha256(jl.encode()).hexdigest()); sys.exit(0 if ok else 1)
    with open(pj, "w", encoding="utf-8") as fh:
        fh.write(jl)
    print(len(items), "items", hashlib.sha256(jl.encode()).hexdigest())


if __name__ == "__main__":
    main()
