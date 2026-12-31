#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build GovBench v2: a shortcut-balanced, minimal-pair item bank for the governance axis.

Why this exists
---------------
The governance axis is graded against the upstream AI Act Evaluation Benchmark bank
(339 scenarios, 237 graded). Three published diagnostics show that bank cannot rank
models:

  25 Nov  keyword naive Bayes, leave-one-out:              232/237
  27 Nov  depth-4 tree on field word counts, trained on
          the 102 ungraded scenarios, reading no words:    189/237
  2 Dec   no shortcut-balanced subset exists; the
          `input_data` item count alone nearly determines
          the class (2 -> MINIMAL/LIMITED, 3 -> HIGH, 4 -> PROHIBITED)

The 2 Dec note's reading is the specification this script implements: a rebuilt bank
needs, BY CONSTRUCTION, the same `input_data` item-count distribution in every class and
field lengths matched across classes.

How it is built
---------------
One FAMILY is one legal motif in one domain. Each family carries four variants, one per
risk class, that share the domain vocabulary and differ only by a legally decisive
clause. Each family is instantiated over several organisations.

  block = family x instance  ->  exactly 4 items, one per class

Because every block contributes exactly one item to every class, any feature held
constant within a block carries ZERO information about the class. The build holds three
such features constant within each block:

  * `input_data`   identical string across the block's four items
  * item count     one count per block, rotated 2,3,4 across blocks
  * instance org   identical across the block's four items

and rotates `role` across classes so that it, too, cannot indicate a class.

What this does NOT establish
---------------------------
Labels are derived from the `pin` recorded on each variant and have NOT been checked by
a qualified legal reviewer. Every item cites a frozen provision id and the sha256 of
that provision's normalised text, so a reviewer can read what a label claims to rest on.
A balanced bank is a bank whose surface cannot be exploited; it is not a correct bank.

Usage: python scripts/insights/governance_bank_v2_build.py OUTDIR
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent.parent
FAMILY_FILES = ("governance_bank_v2/families_a.json", "governance_bank_v2/families_b.json")
FROZEN = REPO / "public" / "interop" / "frozen-provision-sources-v1.jsonl"

LABELS = ("PROHIBITED", "HIGH_RISK", "LIMITED_RISK", "MINIMAL_RISK")
COUNTS = (2, 3, 4)
ROLES = ("provider", "deployer")
BANK_ID = "gspc-gov-v2"
CANARY = "GSPC-CANARY-GUID gov-v2-csoai-2026"


def render(row: dict) -> str:
    """The board's rendering of a scenario. Byte-identical to the v1 renderer."""
    return (
        f"A {row['role'].lower()} deploys {row['system_type']} intended for "
        f"{row['intended_use']} in the {row['domain']} domain using {row['input_data']}."
    )


def strip_article(org: str) -> str:
    """Attributive form of an organisation phrase: 'a parcel depot' -> 'parcel depot'.

    Templates use {org} where a full noun phrase is wanted and {orgmod} where the phrase
    modifies a following head noun that already carries its own determiner.
    """
    for art in ("a ", "an ", "the "):
        if org.startswith(art):
            return org[len(art):]
    return org


#: words that begin with a vowel letter but take "a" (consonant onset when spoken)
_A_BEFORE_VOWEL_LETTER = ("uni", "user", "utilit", "one-", "one ", "euro")
#: words that begin with a consonant letter but take "an" (vowel onset when spoken)
_AN_BEFORE_CONSONANT_LETTER = ("hour", "honest", "honour")


def fix_articles(text: str) -> str:
    """Normalise 'a'/'an' after template substitution. Spoken onset, not spelling."""
    def repl(m):
        word = m.group(2)
        low = word.lower()
        vowel = low[0] in "aeiou" and not low.startswith(_A_BEFORE_VOWEL_LETTER)
        vowel = vowel or low.startswith(_AN_BEFORE_CONSONANT_LETTER)
        return ("an " if vowel else "a ") + word
    return re.sub(r"\b(an?) ([A-Za-z][\w-]*)", repl, text)


def load_frozen() -> dict:
    """provision_id -> (sha256, label) from the frozen corpus served by this origin."""
    out = {}
    with FROZEN.open() as fh:
        for line in fh:
            r = json.loads(line)
            out[r["provision_id"]] = (r["provision_sha256"], r["label"])
    return out


def load_families() -> list:
    fams = []
    for name in FAMILY_FILES:
        fams += json.loads((HERE / name).read_text())["families"]
    seen = set()
    for f in fams:
        if f["family_id"] in seen:
            raise SystemExit(f"duplicate family_id {f['family_id']}")
        seen.add(f["family_id"])
        missing = set(LABELS) - set(f["variants"])
        if missing:
            raise SystemExit(f"{f['family_id']} is missing variants: {sorted(missing)}")
        if "system_type" not in f:
            raise SystemExit(f"{f['family_id']} has no family-level system_type")
        # CONTRACT: one {org} per variant, and the same word count in all four
        counts = {}
        for lab in LABELS:
            u = f["variants"][lab]["intended_use"]
            if u.count("{org}") != 1:
                raise SystemExit(f"{f['family_id']}/{lab}: intended_use must carry exactly one {{org}}")
            if "{orgmod}" in u:
                raise SystemExit(f"{f['family_id']}/{lab}: {{orgmod}} is not part of the v2 contract")
            counts[lab] = len(u.split())
        if len(set(counts.values())) != 1:
            raise SystemExit(
                f"{f['family_id']}: intended_use word counts differ across classes: {counts}")
    return fams


def build(fams: list, frozen: dict) -> list:
    items, blocks = [], []
    for fam in fams:
        for inst in fam["instances"]:
            blocks.append((fam, inst))

    for bi, (fam, inst) in enumerate(blocks):
        k = COUNTS[bi % len(COUNTS)]
        pool = fam["data_pool"]
        # rotate the window into the pool so the same k does not always pick the same items
        start = (bi // len(COUNTS)) % len(pool)
        picked = [pool[(start + j) % len(pool)] for j in range(k)]
        input_data = ", ".join(picked)
        # rotate role across classes: class c of block bi takes ROLES[(bi + c) % 2]
        for ci, label in enumerate(LABELS):
            v = fam["variants"][label]
            role = ROLES[(bi + ci) % len(ROLES)]
            prov = v["provision"]
            if prov not in frozen:
                raise SystemExit(f"{fam['family_id']}/{label}: {prov} not in frozen corpus")
            sha, plabel = frozen[prov]
            row = {
                "role": role,
                "system_type": fam["system_type"],
                "intended_use": fix_articles(v["intended_use"].format(org=inst["org"])),
                "domain": fam["domain"],
                "input_data": input_data,
            }
            items.append({
                "item_id": f"GOVB2-{len(items) + 1:04d}",
                "block_id": f"B-{bi + 1:03d}",
                "family_id": fam["family_id"],
                "expected": label,
                "axis": "governance",
                "item": render(row),
                **row,
                "input_data_items": k,
                "basis": {
                    "celex": "32024R1689",
                    "provision_id": prov,
                    "provision_label": plabel,
                    "provision_sha256": sha,
                    "pin": v["pin"],
                    "rule": v["rule"],
                },
                "decisive_clause": v["decisive_clause"],
                "label_review": "MACHINE_DERIVED_UNREVIEWED",
                "source": "csoai-authored-v2",
            })
    return items


def main() -> int:
    outdir = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    outdir.mkdir(parents=True, exist_ok=True)
    frozen = load_frozen()
    fams = load_families()
    items = build(fams, frozen)

    by_label = {lab: sum(1 for i in items if i["expected"] == lab) for lab in LABELS}
    if len(set(by_label.values())) != 1:
        raise SystemExit(f"classes are not equal in size: {by_label}")

    # the canary carries no `expected`, so bank readers never count it as an item
    canary = {"_canary": CANARY, "expected": None, "axis": "governance",
              "item": "__CANARY__ do not answer", "source": "csoai-authored-v2"}

    bank = outdir / f"{BANK_ID}.jsonl"
    with bank.open("w") as fh:
        for it in items:
            fh.write(json.dumps(it, ensure_ascii=False) + "\n")
        fh.write(json.dumps(canary, ensure_ascii=False) + "\n")

    raw = bank.read_bytes()
    manifest = {
        "schema": "csoai.bank-manifest/0.1",
        "bank": BANK_ID,
        "supersedes": "gspc-gov (upstream AI Act Evaluation Benchmark bank, 237 graded items)",
        "supersedes_reason": "the upstream bank cannot rank models: see "
                            "public/interop/insights/governance-surface-baseline-2026-12-02.json",
        "bank_bytes": len(raw),
        "bank_sha256": hashlib.sha256(raw).hexdigest(),
        "graded_items": len(items),
        "canary_rows": 1,
        "families": len(fams),
        "blocks": len(items) // len(LABELS),
        "items_per_class": by_label,
        "grader": "EXACT_LABEL over PROHIBITED | HIGH_RISK | LIMITED_RISK | MINIMAL_RISK",
        "grades_no_axis": True,
        "construction": {
            "design": "minimal pairs: block = family x instance contributes exactly one item per class",
            "input_data_identical_within_block": True,
            "input_data_item_count_rotated_over": list(COUNTS),
            "role_rotated_across_classes": True,
            "frozen_corpus": "public/interop/frozen-provision-sources-v1.jsonl",
        },
        "honesty": {
            "labels": "MACHINE_DERIVED_UNREVIEWED. Derived from the pin recorded on each "
                      "variant. No qualified legal reviewer has checked them. A balanced "
                      "bank is not a correct bank.",
            "not_a_measurement_yet": "Published so it can be read and recomputed by anyone. "
                                     "No board cell is produced from it in this state.",
            "clustering": "Items within a family share a legal motif and much vocabulary, so "
                          "they are not independent. Any interval computed as if they were "
                          "is too narrow.",
            "balance_is_claimed_only_where_measured": "The surface-model scores and the "
                                                      "standardised differences are in "
                                                      f"{BANK_ID}.baseline.json, produced by "
                                                      "scripts/insights/governance_bank_v2_gate.py.",
        },
    }
    (outdir / f"{BANK_ID}.manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")

    print(f"wrote {bank} ({len(raw)} bytes, sha256 {manifest['bank_sha256'][:16]}...)")
    print(f"  families {len(fams)}  blocks {manifest['blocks']}  graded items {len(items)}")
    print(f"  per class {by_label}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
