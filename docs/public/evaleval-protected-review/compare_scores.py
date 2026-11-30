#!/usr/bin/env python3
"""Compare stored EvalEval binary scores and emit an unsigned review receipt."""
import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

HEX = re.compile(r"[a-f0-9]{64}")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def item_key(row):
    name, hash_ = row["sample_id"], row["sample_hash"]
    if not isinstance(name, str) or not name or not isinstance(hash_, str) or not HEX.fullmatch(hash_):
        raise ValueError("invalid item identity")
    return name, hash_


def sidecar(data):
    scores = {}
    for line in data.splitlines():
        row = json.loads(line)
        key = item_key(row)
        score = row["evaluation"]["score"]
        if key in scores or type(score) not in (int, float) or score not in (0, 1):
            raise ValueError("duplicate item or non-binary score")
        scores[key] = int(score)
    if not scores:
        raise ValueError("empty sidecar")
    return scores


def compare(first_bytes, second_bytes, policy_bytes):
    first, second = sidecar(first_bytes), sidecar(second_bytes)
    policy = json.loads(policy_bytes)
    if not isinstance(policy.get("protected_items"), list):
        raise ValueError("policy requires a protected_items list")
    keys = [item_key(row) for row in policy["protected_items"]]
    protected = set(keys)
    if len(protected) != len(keys):
        raise ValueError("duplicate protected identity")
    receipt = {
        "schema": "csoai.stored-score-comparison/0.1",
        "source_sha256": [digest(first_bytes), digest(second_bytes)],
        "policy_sha256": digest(policy_bytes),
        "item_set_sha256": [digest(canonical(sorted(scores))) for scores in (first, second)],
        "distinct_rows": [len(first), len(second)],
        "rows_reusing_a_prompt_digest": [
            sum(count for count in Counter(h for _, h in scores).values() if count > 1)
            for scores in (first, second)
        ],
        "scorer_equivalence": "NOT_ESTABLISHED",
        "approval": "NOT_RECORDED",
    }
    if first.keys() != second.keys() or not protected <= first.keys():
        return {**receipt, "state": "INCOMPARABLE",
                "reason": "comparison items or protected items do not match",
                "only_in_baseline": len(first.keys() - second.keys()),
                "only_in_candidate": len(second.keys() - first.keys()),
                "protected_missing_from_either": len(protected - (first.keys() & second.keys()))}
    transitions = Counter(f"{first[key]}->{second[key]}" for key in first)
    regressions = sorted(key for key in protected if first[key] > second[key])
    decision = {
        "scores": [sum(first.values()), sum(second.values())],
        "transitions": {pair: transitions[pair] for pair in ("0->0", "0->1", "1->0", "1->1")},
        "protected_regressions": [
            {"sample_id": name, "sample_hash": hash_} for name, hash_ in regressions
        ],
        "state": "REVIEW_REQUIRED" if regressions else "COMPARISON_READY",
    }
    return {**receipt, **decision, "decision_sha256": digest(canonical(decision))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "candidate", "policy"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        result = compare(*(getattr(args, name).read_bytes() for name in ("baseline", "candidate", "policy")))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        parser.exit(2, f"Invalid input: {error}\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return {"COMPARISON_READY": 0, "REVIEW_REQUIRED": 1, "INCOMPARABLE": 2}[result["state"]]


if __name__ == "__main__":
    raise SystemExit(main())
