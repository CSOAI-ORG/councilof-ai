#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Check that every clause quoted in rule_table.csv is a verbatim substring (whitespace-normalised) of the cited
provision in the frozen corpus (public/interop/corpus-v3/provisions/EU.jsonl) and that the recorded
provision_sha256 matches the corpus row.  Standard library only.

  python3 verify_quotes.py [path/to/EU.jsonl]
"""
import csv, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT = os.path.join(HERE, "..", "..", "..", "..", "public", "interop", "corpus-v3", "provisions", "EU.jsonl")
norm = lambda s: re.sub(r"\s+", " ", s).strip()


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT
    prov = {}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if '"32024R1689:' in line:
                p = json.loads(line); prov[p["provision_id"]] = p
    bad = 0; n = 0
    with open(os.path.join(HERE, "rule_table.csv"), newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            ids = r["corpus_provision_ids"].split("; "); shas = r["provision_sha256"].split("; "); quotes = r["quote"].split(" || ")
            assert len(ids) == len(shas) == len(quotes), r["rule_id"]
            for pid, sha, q in zip(ids, shas, quotes):
                n += 1
                p = prov.get(pid)
                ok = p is not None and p["provision_sha256"] == sha and norm(q) in norm(p["text"])
                if not ok:
                    bad += 1; print("FAIL", r["rule_id"], pid)
    print(f"{n} quoted clauses checked, {bad} failed")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
