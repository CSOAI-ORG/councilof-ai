#!/usr/bin/env python3
"""Replay two pinned records behind a published correction using local files."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

CORRECTION = "C-2026-1120-03"
SOURCES = {
    "original": ("claim-maintenance-wave-2026-10-28.json",
                 "a62b017a9081b817613c03887c3c6690597a2016ea175f9d95c211d593db0877"),
    "candidate": ("claim-maintenance-wave-2026-10-30.json",
                  "660315bedb8e2908b5928d682bdf310963fa7f474f1a41d6d0e705cd6f857097"),
}


def load_input(directory, role):
    name, expected = SOURCES[role]
    payload = (directory / name).read_bytes()
    if sha256(payload).hexdigest() != expected:
        raise ValueError(f"{role} SHA-256 mismatch")
    return json.loads(payload)


def stable_identity(row):
    return row["claim_id"], row["identifier"], row["source_url"], row["claim_verbatim_sha256"]


def compare(original, candidate):
    history = defaultdict(list)
    for row in original["rows"]:
        history[stable_identity(row)].append(row)
    latest = {}
    shared_capture_timestamps = 0
    for identity, rows in history.items():
        newest_time = max(row["captured_at"] for row in rows)
        newest = [row for row in rows if row["captured_at"] == newest_time]
        if len({row["outcome"] for row in newest}) != 1:
            raise ValueError("conflicting outcomes at the same capture time")
        shared_capture_timestamps += len(newest) > 1
        latest[identity] = newest[0]

    rows = candidate["rows"]
    replacements = {stable_identity(row): row for row in rows}
    if len(rows) != len(replacements) or replacements.keys() != latest.keys():
        raise ValueError("duplicate or changed claim identity in candidate")
    if candidate["axis_promotion_eligible"] is not False:
        raise ValueError("unexpected admission state")
    cells = Counter((old["outcome"], replacements[key]["outcome"]) for key, old in latest.items())
    changed_by_source = Counter(
        row["source_url"] for key, row in latest.items()
        if row["outcome"] != replacements[key]["outcome"]
    )
    changed_by_source_count = sorted(changed_by_source.values(), reverse=True)
    candidates = Counter(row["outcome"] for row in rows)
    return {
        "correction_id": CORRECTION,
        "original_row_count": len(original["rows"]),
        "same_time_same_outcome_keys": shared_capture_timestamps,
        "distinct_claim_subject_source_text_keys": len(latest),
        "distinct_source_urls": len({row["source_url"] for row in rows}),
        "latest_original_outcomes": dict(sorted(Counter(row["outcome"] for row in latest.values()).items())),
        "candidate_outcomes": dict(sorted(candidates.items())),
        "transition_counts": {f"{a} -> {b}": cells[a, b] for a, b in sorted(cells)},
        "different_outcomes": sum(value for (a, b), value in cells.items() if a != b),
        "source_urls_with_different_outcomes": len(changed_by_source),
        "different_outcomes_at_top_3_source_urls": sum(changed_by_source_count[:3]),
        "candidate_comparable_claims": sum(row["comparable"] is True for row in rows),
        "candidate_comparable_source_urls": len({row["source_url"] for row in rows if row["comparable"] is True}),
        "candidate_status": candidate["status"],
        "candidate_axis_promotion_eligible": candidate["axis_promotion_eligible"],
        "receiver_decision": "HOLD_RELIANCE_ON_ORIGINAL_FIGURE",
        "decision_kind": "RESEARCH_FIXTURE_RULE",
        "receiver_adoption": "UNMEASURED",
    }


def replay(directory):
    try:
        return compare(load_input(directory, "original"), load_input(directory, "candidate"))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        return {"correction_id": CORRECTION, "receiver_decision": "HOLD_UNCHECKABLE",
                "reason": str(exc)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path, help="folder with the two exact published JSON inputs")
    options = parser.parse_args()
    result = replay(options.inputs)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 2 if result["receiver_decision"] == "HOLD_UNCHECKABLE" else 0


if __name__ == "__main__":
    raise SystemExit(main())
