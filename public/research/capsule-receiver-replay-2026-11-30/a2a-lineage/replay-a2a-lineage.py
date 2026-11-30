#!/usr/bin/env python3
"""Check exact A2A correction lineage from the public archive and three source files."""
import argparse
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path

INPUTS = {
    "capsules.jsonl.gz": "ba413e8160120205d8b9ec87fec95fa9e0f3ac2e6c858d4e6e807851882cd661",
    "original-census.json": "b290b53d05912d8b3a5913c7e73e693f40cc71be8e0432c4626643c6d662176c",
    "record.v0.1.1.json": "4a2b46bb42aa727363ca04d8a2cc21ed76b50a4c6937a62f80d6fcfda191af91",
    "correction.v0.1.1.evidence.json": "7a59a331f8313f004a7f7e0f2499834ca1d7f32d13362ab14fd400d2efcd6605",
}


def read(directory, name):
    value = (directory / name).read_bytes()
    if sha256(value).hexdigest() != INPUTS[name]:
        raise ValueError(f"{name} SHA-256 mismatch")
    return value


def unique_by(rows, key):
    indexed = {key(row): row for row in rows}
    if len(indexed) != len(rows):
        raise ValueError("duplicate record identity")
    return indexed


def compare(capsules, correction, predecessor, successor):
    if predecessor["schema"] != "csoai.a2a-card-census/0.1":
        raise ValueError("unexpected predecessor schema")
    if (successor["record_version"] != "0.1.1"
            or successor["supersedes"]["sha256"] != INPUTS["original-census.json"]):
        raise ValueError("supersession does not bind predecessor")
    support = unique_by(correction["rechecked"], lambda row: row["card_sha256"])
    archive = unique_by(capsules, lambda row: row["sources"]["card_sha256"])
    if not support.keys() <= archive.keys():
        raise ValueError("unmatched correction evidence")
    transitions = Counter()
    n_changed = 0
    for card_digest, row in archive.items():
        if row["sources"]["correction_evidence_sha256"] != INPUTS["correction.v0.1.1.evidence.json"]:
            raise ValueError("capsule does not bind correction evidence")
        delta = row["differential"]
        old, new = delta["sig_state_0_1"], delta["sig_state_0_1_1"]
        if row["measurement_state"] != new or delta["changed_in_0_1_1"] is not (old != new):
            raise ValueError("inconsistent capsule state")
        detail = support.get(card_digest)
        if detail and (old, new) != (detail["sig_state_0_1"], detail["sig_state_0_1_1"]):
            raise ValueError("correction evidence differs from capsule state")
        pointer = row["correction_pointer"]
        if old != new:
            if not detail or not pointer or (
                pointer["record_sha256"], pointer["supersedes_record_sha256"], pointer["from"], pointer["to"]
            ) != (INPUTS["record.v0.1.1.json"], INPUTS["original-census.json"], old, new):
                raise ValueError("changed verdict lacks exact supporting evidence")
            n_changed += 1
        elif pointer is not None:
            raise ValueError("unchanged verdict contains a change pointer")
        transitions[(old, new)] += 1
    return {
        "scope": "HISTORICAL_CORRECTION_LINEAGE_REPLAY",
        "capsules": len(archive),
        "detailed_recheck_joins": len(support),
        "capsules_without_detailed_recheck_rows_in_this_file": len(archive) - len(support),
        "changed_with_exact_pointer_and_recheck_row": n_changed,
        "transition_counts": {f"{old} -> {new}": count for (old, new), count in sorted(transitions.items())},
        "effect_references_present": sum(row["effect_reference"] is not None for row in capsules),
        "current_endpoint_signatures": "UNMEASURED",
        "receiver_adoption": "UNMEASURED",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    directory = parser.parse_args().inputs
    try:
        capsules = [json.loads(line) for line in gzip.decompress(read(directory, "capsules.jsonl.gz")).splitlines()]
        correction = json.loads(read(directory, "correction.v0.1.1.evidence.json"))
        predecessor = json.loads(read(directory, "original-census.json"))
        successor = json.loads(read(directory, "record.v0.1.1.json"))
        result = compare(capsules, correction, predecessor, successor)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(json.dumps({"scope": "UNCHECKABLE", "reason": str(exc)}))
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
