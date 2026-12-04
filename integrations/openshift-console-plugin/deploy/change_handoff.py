#!/usr/bin/env python3
"""Project existing source evidence into a read-only review handoff."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

SCHEMA = "csoai.source-change-handoff/0.1"


def stable(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def digest(value):
    return sha256(value).hexdigest()


def checked_index(rows, key):
    result = {}
    for row in rows:
        identifier = row[key]
        if not isinstance(identifier, str) or not identifier or identifier in result:
            raise ValueError(f"invalid or repeated {key}")
        result[identifier] = row
    return result


def build(board, reaction, evaluations, previous=None):
    axes = checked_index(board["axes"], "axis")
    if not axes or len(axes) != board["totals"]["axes"]:
        raise ValueError("board axis count disagrees")
    if reaction["schema"] != "csoai.regulatory-reaction/1":
        raise ValueError("unsupported regulatory reaction schema")
    if previous is not None and previous.get("schema") != SCHEMA:
        raise ValueError("unsupported previous handoff schema")
    frozen = checked_index(reaction["review_requests"], "request_id")
    global_report = reaction["global_spine"]
    global_unavailable = global_report.get("state") == "ROWS_NOT_CONSUMED"
    global_rows = {} if global_unavailable else checked_index(global_report["review_requests"], "request_id")
    evaluations = checked_index(evaluations, "path")
    evaluations_by_axis = {}
    for row in evaluations.values():
        if row["axis"] not in axes:
            raise ValueError("evaluation refers to unknown axis")
        evaluations_by_axis.setdefault(row["axis"], []).append({
            **{key: row[key] for key in ("path", "revision", "state", "samples_sha256")},
            "evaluation_evidence_sha256": digest(stable(row)),
        })

    routes = []
    for lane, records in (("frozen", frozen), ("global", global_rows)):
        for identity, row in sorted(records.items()):
            crossref = row.get("frozen_comparison_request_id")
            matched = frozen.get(crossref) if lane == "global" and crossref else None
            if matched and matched["provision_id"] != row["provision_id"]:
                raise ValueError("cross-referenced provision identities disagree")
            mapping = (matched or row).get("related_gspc_axes") or []
            mapped = sorted(set(mapping) & axes.keys())
            unresolved = sorted(set(mapping) - axes.keys())
            route = {
                "id": f"{lane}:{identity}", "provision_id": row["provision_id"],
                "related_frozen_request": crossref, "axes": mapped, "unknown_axes": unresolved,
                "state": "HUMAN_REVIEW_REQUIRED" if mapped and not unresolved else "HOLD_FOR_MAPPING",
                "source_row_sha256": digest(stable(row)),
            }
            review_row = dict(row)
            if isinstance(review_row.get("current_capture"), dict):
                capture = dict(review_row["current_capture"])
                capture.pop("fetched_at", None)
                review_row["current_capture"] = capture
            review_identity = {**route, "source_row_sha256": digest(stable(review_row))}
            route["revision_sha256"] = digest(stable(review_identity))
            routes.append(route)
    old_routes = checked_index(
        previous["routes"] + previous.get("retained_global_routes_for_comparison", []), "id"
    ) if previous else {}
    deferred = [v for k, v in old_routes.items() if k.startswith("global:")] if global_unavailable else []
    new_routes = checked_index(routes, "id")
    axis_rows = [
        {"axis": name, "status": row["status"], "kind": row.get("kind"),
         "axis_sha256": digest(stable(row)),
         "sampled_evaluations": sorted(evaluations_by_axis.get(name, []), key=lambda x: x["path"])}
        for name, row in sorted(axes.items())
    ]
    old_axes = checked_index(previous["axes"], "axis") if previous else {}
    return {
        "schema": SCHEMA,
        "authority": "READ_ONLY_REVIEW_PROPOSALS",
        "publication_state": "UNSIGNED",
        "source_observed_at": reaction["observed_at"],
        "board_status_counts": dict(Counter(row["status"] for row in axes.values())),
        "frozen_comparison_counts": reaction["comparison_counts"],
        "global_source_state": global_report.get("state"),
        "global_provision_counts": None if global_unavailable else global_report["upstream_classes"],
        "global_provisions_reported": None if global_unavailable else global_report["provisions_examined"],
        "retained_global_routes_for_comparison": deferred,
        "axes": axis_rows,
        "axes_new_or_changed": [row["axis"] for row in axis_rows if old_axes.get(row["axis"]) != row],
        "axes_absent_from_current_snapshot": sorted(old_axes.keys() - axes.keys()),
        "routes": routes,
        "new_or_changed": [k for k, v in new_routes.items() if
                           old_routes.get(k, {}).get("revision_sha256") != v["revision_sha256"]],
        "absent_from_current_snapshot": sorted(
            old_routes.keys() - new_routes.keys() - {row["id"] for row in deferred}
        ),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("board", "reaction", "evals"):
        parser.add_argument(f"--{arg}", type=Path, required=True)
    parser.add_argument("--previous", type=Path)
    args = parser.parse_args()
    inputs = {k: getattr(args, k).read_bytes() for k in ("board", "reaction", "evals")}
    old = json.loads(args.previous.read_bytes()) if args.previous else None
    report = build(*(json.loads(x) for x in inputs.values()), previous=old)
    report["input_sha256"] = {k: digest(v) for k, v in inputs.items()}
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
