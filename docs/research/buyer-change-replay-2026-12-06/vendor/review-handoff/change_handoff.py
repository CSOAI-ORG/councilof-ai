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


def review_input_digest(route, axis_rows):
    return digest(stable({
        "route_revision": route["revision_sha256"],
        "axis_evidence": {name: axis_rows[name] for name in route["axes"]},
    }))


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
    axis_rows = [
        {"axis": name, "status": row["status"], "kind": row.get("kind"),
         "axis_sha256": digest(stable(row)),
         "sampled_evaluations": sorted(evaluations_by_axis.get(name, []), key=lambda x: x["path"])}
        for name, row in sorted(axes.items())
    ]
    current_axes = checked_index(axis_rows, "axis")
    old_axes = checked_index(previous["axes"], "axis") if previous else {}
    old_routes = checked_index(
        previous["routes"] + previous.get("retained_global_routes_for_comparison", []), "id"
    ) if previous else {}
    legacy_retained = {
        row["id"] for row in previous.get("retained_global_routes_for_comparison", [])
    } if previous else set()
    for row in old_routes.values():
        if "review_input_sha256" not in row:
            # A legacy outage may have kept routes without their original axis rows.
            # When a binding cannot be recovered, return that route to review.
            legacy_deferred = row["id"] in legacy_retained
            old_binding = None if legacy_deferred else review_input_digest(row, old_axes)
            old_routes[row["id"]] = {**row, "review_input_sha256": old_binding}
    deferred = [v for k, v in old_routes.items() if k.startswith("global:")] if global_unavailable else []
    new_routes = checked_index(routes, "id")
    reopened = []
    changed = []
    for key, route in new_routes.items():
        previous_route = old_routes.get(key, {})
        route["review_input_sha256"] = review_input_digest(route, current_axes)
        if previous_route.get("review_input_sha256") != route["review_input_sha256"]:
            changed.append(key)
            if previous_route.get("revision_sha256") == route["revision_sha256"]:
                reopened.append(key)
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
        "new_or_changed": changed,
        "review_reopened_for_axis_evidence": reopened,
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
    previous_bytes = args.previous.read_bytes() if args.previous else None
    old = json.loads(previous_bytes) if previous_bytes is not None else None
    report = build(*(json.loads(x) for x in inputs.values()), previous=old)
    report["input_sha256"] = {k: digest(v) for k, v in inputs.items()}
    if old is not None:
        report["input_sha256"]["previous"] = digest(previous_bytes)
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

