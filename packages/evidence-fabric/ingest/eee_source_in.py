#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validated local EEE manifest pairs -> existing partial evidence and bounded impact advice.

No source retrieval, source authentication, model inference, score recomputation,
claim-feed write, signing or admission. Exact path pairing identifies only the
existing adapter's arithmetic-review candidates, not an external dependency graph.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import zlib

FABRIC = Path(__file__).resolve().parents[1]
REPO = FABRIC.parents[1]
CAPSULES = REPO / "packages/venturi-capsule"
for directory in (FABRIC, CAPSULES):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))
import event as E  # noqa: E402
import eee_checkpoint as C  # noqa: E402
from adapters import eee_record as A  # noqa: E402

DEFAULT_DETAILS, MAX_DETAILS = 100, 500
SOURCE_URL = "https://huggingface.co/datasets/evaleval/EEE_datastore"
INSPECTED_ADAPTER_SHA256 = "95ead9626ff2671a962bff70e64ff4cc5bdb431d27d95a9cd20ca08510a4c148"
ACTIONS = ("ARITHMETIC_REVIEW_REQUIRED", "REMOVAL_REVIEW_REQUIRED", "MAPPING_HOLD")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def path_ref(path):
    return "sha256:" + sha(path.encode("utf-8"))


def category(path):
    if A.is_record(path):
        return "records"
    if path.endswith("_samples.jsonl"):
        return "sidecars"
    return "other_files"


def pin_counts(left, right):
    """Full validated pin comparison, distinct from the legacy OID-only delta."""
    counts = {kind: dict.fromkeys(("n_t1", "n_t2", "added", "removed", "changed", "unchanged"), 0)
              for kind in ("records", "sidecars", "other_files", "all_files")}
    for path in left.keys() | right.keys():
        a, b = left.get(path), right.get(path)
        change = "added" if a is None else "removed" if b is None else "unchanged" if a == b else "changed"
        for kind in (category(path), "all_files"):
            counts[kind]["n_t1"] += a is not None
            counts[kind]["n_t2"] += b is not None
            counts[kind][change] += 1
    return counts


def _owner(sidecar):
    # Exact inverse of the existing adapter's sidecar_path, with membership checked
    # below. No fuzzy model, task, UUID or external claim match is attempted.
    return sidecar[:-len("_samples.jsonl")] + ".json"


def inventory(rows):
    records = {path for path in rows if A.is_record(path)}
    sidecars = {path for path in rows if category(path) == "sidecars"}
    paired = sum(_owner(path) in records for path in sidecars)
    return {"record_paths": len(records), "sidecar_paths": len(sidecars),
            "paired_record_paths": paired, "orphan_sidecar_paths": len(sidecars) - paired,
            "other_file_paths": len(rows) - len(records) - len(sidecars)}


def _change(a, b):
    return "ABSENT" if a is None and b is None else "ADDED" if a is None else "REMOVED" if b is None else "UNCHANGED" if a == b else "CHANGED"


def _side(path, left, right):
    a, b = left.get(path), right.get(path)
    return {"path_ref": path_ref(path), "before_pin": a, "after_pin": b,
            "pin_change": _change(a, b),
            "content_id_changed": (a or {}).get("oid") != (b or {}).get("oid")}


def impact(left, right, detail_limit):
    """Stream a complete metadata digest while retaining a bounded detail prefix."""
    record_targets, holds = set(), {}
    for path in left.keys() | right.keys():
        if left.get(path) == right.get(path):
            continue
        kind = category(path)
        if kind == "records":
            record_targets.add(path)
            # A removed owner can leave an unchanged sidecar orphaned. Preserve
            # that newly missing mapping, even though the sidecar bytes stayed.
            sidecar = A.sidecar_path(path)
            if path not in right and sidecar in right:
                holds[sidecar] = "OWNER_RECORD_ABSENT_FROM_CANDIDATE"
        elif kind == "sidecars":
            owner = _owner(path)
            if owner in right and A.is_record(owner):
                record_targets.add(owner)
            elif owner in left and A.is_record(owner):
                record_targets.add(owner)
                if path in right:
                    holds[path] = "OWNER_RECORD_ABSENT_FROM_CANDIDATE"
            else:
                holds[path] = "NO_EXACT_RECORD_OWNER"
        else:
            holds[path] = "NO_REVIEW_MAPPING_FOR_FILE_KIND"

    # Order by the hashed reference that is actually emitted. No raw path is
    # copied into evidence, reports, errors or a second case store.
    ordered = sorted([(path_ref(path), path, "record") for path in record_targets]
                     + [(path_ref(path), path, "hold") for path in holds])
    action_counts = dict.fromkeys(ACTIONS, 0)
    digest = hashlib.sha256()
    details = []
    for ref, path, kind in ordered:
        if kind == "record":
            sidecar = A.sidecar_path(path)
            row = {"target_ref": ref, "target_kind": "existing_record_path",
                   "action": "ARITHMETIC_REVIEW_REQUIRED" if path in right else "REMOVAL_REVIEW_REQUIRED",
                   "record": _side(path, left, right), "sidecar": _side(sidecar, left, right)}
        else:
            row = {"target_ref": ref, "target_kind": category(path),
                   "action": "MAPPING_HOLD", "reason": holds[path],
                   "source": _side(path, left, right)}
            if category(path) == "sidecars":
                row["record_owner"] = _side(_owner(path), left, right)
        action_counts[row["action"]] += 1
        digest.update(E.jcs(row) + b"\n")
        if len(details) < detail_limit:
            details.append(row)
    total = sum(action_counts.values())
    return {"basis": "Existing eee_record exact record/sidecar path convention only",
            "external_claim_dependency_registry": "NOT_ESTABLISHED",
            "review_recipient": "NOT_ESTABLISHED", "execution_authority": "NONE",
            "counts": action_counts, "total": total, "detail_limit": detail_limit,
            "details_retained": len(details), "details_omitted": total - len(details),
            "details_truncated": total > len(details),
            "all_affected_metadata_sha256": digest.hexdigest(),
            "digest_encoding": "JCS objects sorted by target_ref; each object followed by one LF",
            "path_reference_encoding": "sha256 of the exact UTF-8 manifest path; no salt or anonymity claim",
            "details": details}


def observe(before, after, *, detail_limit=DEFAULT_DETAILS):
    """Return the existing event plus legacy delta after one validated pair load."""
    if type(detail_limit) is not int or not 0 <= detail_limit <= MAX_DETAILS:
        raise ValueError("EEE detail limit is outside the allowed range")
    comparison = C.manifest_comparison(before, after)
    delta, left, right = comparison["delta"], comparison["before_rows"], comparison["after_rows"]
    t1, t2 = delta["t1"], delta["t2"]
    # Canonical UTC timestamps were parsed by the manifest validator, so their
    # lexicographic order equals chronological order.
    if t2["observed_at"] < t1["observed_at"]:
        raise ValueError("EEE source observation time is reversed")
    if t1["source_commit"] == t2["source_commit"] and left != right:
        raise ValueError("EEE immutable revision has contradictory file pins")
    counts = pin_counts(left, right)
    affected = impact(left, right, detail_limit)
    adapter_sha = sha(Path(A.__file__).read_bytes())
    source_pair_sha = sha(E.jcs({"t1": t1, "t2": t2}))
    event = E.build(
        subject={"kind": "dataset", "locator": SOURCE_URL,
                 "declared_by": "Supplied local EEE manifest metadata; producer identity is not authenticated"},
        claim={"text": "The supplied EEE manifest pair records source-file pin differences and bounded arithmetic-review candidates.",
               "source_url": SOURCE_URL, "source_sha256": source_pair_sha,
               "read_at": t2["observed_at"]},
        method={"id": "eee-source-manifest-impact", "version": "0.1", "holder": "csoai",
                "code_sha256": sha(Path(__file__).read_bytes())},
        declared={"source": t1, "source_authentication": "NOT_ESTABLISHED",
                  "human_source_approval": "NOT_ESTABLISHED",
                  "checkpoint_validator_sha256": sha(Path(C.__file__).read_bytes()),
                  "path_classifier_sha256": adapter_sha},
        observed={"source": t2, "read_at": t2["observed_at"],
                  "clock_basis": "Recorded candidate source observation; local import does not renew its date",
                  "local_manifest_integrity": "VALIDATED",
                  "producer_authentication": "NOT_ESTABLISHED",
                  "source_change_state": "SOURCE_PIN_DIFFERENCES" if any(
                      counts["all_files"][key] for key in ("added", "removed", "changed")) else "NO_SOURCE_PIN_DIFFERENCES",
                  "content_id_delta": delta,
                  "file_pin_delta": counts,
                  "inventory": {"t1": inventory(left), "t2": inventory(right)},
                  "impact_advice": affected,
                  "model_execution": "NOT_REQUESTED", "score_recomputation": "NOT_PERFORMED",
                  "claim_validity": "NOT_RENEWED", "gspc_admission": "NOT_REQUESTED",
                  "capsule_producer": {
                      "source_sha256": adapter_sha, "changed_by_this_observation": False,
                      "sidecar_only_capsule_state": ("NOT_EMITTED_BY_INSPECTED_ADAPTER"
                                                    if adapter_sha == INSPECTED_ADAPTER_SHA256 else "NOT_REASSESSED"),
                      "existing_correction": "https://github.com/CSOAI-ORG/councilof-ai/pull/5268"}},
        state="PARTIAL", value=None,
        limits=[
            "Local manifest integrity and a declared revision do not independently authenticate the source producer or complete upstream inventory.",
            "File counts, evaluation-record paths, sidecars and review candidates are separate units; none counts new model executions.",
            "Exact path pairing identifies an existing arithmetic check only; external claim dependencies and a review recipient are not established.",
            "Source disappearance is an observation, not deletion intent; a changed pin is not model failure, false reporting or hostile content.",
            "No score was recomputed, claim validity renewed, source permission established, human decision recorded, model dispatched, signed feed changed or result admitted.",
            "The existing capsule producer is unchanged; its separately identified sidecar-only capsule gap is not repaired by this observation.",
            "Hashed path references minimize displayed source text but are not anonymization; retained original manifests remain the replay inputs.",
        ],
    )
    return event, delta


def summary(event):
    E.check_renderable(event)
    obs = event["observed"]
    advice = obs["impact_advice"]
    rows = ["# EEE source observation", "",
            "PARTIAL · unsigned · review advice only", "",
            f"Recorded source observation: {event['claim']['read_at']}",
            f"Event: {event['event_id']}", "",
            "## Source-file pin comparison", "",
            "| Unit | Before | After | Added | Removed | Changed pins | Unchanged |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for key in ("records", "sidecars", "other_files", "all_files"):
        c = obs["file_pin_delta"][key]
        rows.append("| " + key + " | " + " | ".join(str(c[k]) for k in (
            "n_t1", "n_t2", "added", "removed", "changed", "unchanged")) + " |")
    rows += ["", "Changed pins compare OID, declared byte size and LFS status. The retained legacy delta separately compares content IDs only.",
             "", "## Bounded review advice", ""]
    for action in ACTIONS:
        rows.append(f"- {action}: {advice['counts'][action]}")
    rows += [f"- Detail rows retained: {advice['details_retained']} of {advice['total']}; omitted: {advice['details_omitted']}.",
             f"- Complete affected-metadata digest: {advice['all_affected_metadata_sha256']}.",
             "", "No source content or raw path is copied into this summary. Original pinned manifests retain the full replay inputs.",
             "", "## Boundaries", ""]
    rows += ["- " + limit for limit in event["limits"]]
    return "\n".join(rows) + "\n"


def check_otel(document):
    """Check this carrier against the already-vendored Development semantic registry.

    This checks required names and emitted GenAI wire types, not collector uptake,
    a complete OTLP protobuf schema or the truth of the source observation.
    """
    import yaml
    try:
        events = yaml.safe_load((FABRIC / "vendor/otel-genai-events.yaml").read_text())
        registry = yaml.safe_load((FABRIC / "vendor/otel-genai-registry.yaml").read_text())
        spec = next(row for row in events["events"] if row.get("name") == "gen_ai.evaluation.result")
        required = {row["ref"] for row in spec["attributes"] if row.get("requirement_level") == "required"}
        types = {row["key"]: row.get("type") for row in registry["attributes"] if "key" in row}
        records = [row for resource in document["resourceLogs"] for scope in resource["scopeLogs"]
                   for row in scope["logRecords"]]
        if len(records) != 1 or records[0]["eventName"] != spec["name"]:
            raise ValueError("EEE OTel event cardinality or name is invalid")
        attributes = {row["key"]: row["value"] for row in records[0]["attributes"]}
        if len(attributes) != len(records[0]["attributes"]) or not required <= attributes.keys():
            raise ValueError("EEE OTel attributes are missing or duplicated")
        if "gen_ai.evaluation.score.value" in attributes:
            raise ValueError("EEE source observation must not carry a measured score")
        for key, value in attributes.items():
            if key.startswith("gen_ai."):
                wire_type = {"string": "stringValue", "double": "doubleValue"}.get(types.get(key))
                if wire_type is None or set(value) != {wire_type} or type(value[wire_type]) is not {"stringValue": str, "doubleValue": float}[wire_type]:
                    raise ValueError("EEE OTel GenAI attribute type is invalid")
            elif not key.startswith("csoai."):
                raise ValueError("EEE OTel attribute namespace is invalid")
    except (yaml.YAMLError, StopIteration, KeyError, TypeError) as exc:
        raise ValueError("EEE OTel semantic-registry check failed") from exc


def packet(event):
    """Validate current event/OCSF schemas and use the existing OTel/OCSF renderers."""
    import jsonschema
    from render import ocsf, otel
    E.check_renderable(event)
    schema = json.loads((FABRIC / "schema/evidence-event-0.1.schema.json").read_text())
    try:
        jsonschema.validate(event, schema)
        otel_doc, ocsf_doc = otel.render_batch([event]), ocsf.render(event)
        ocsf_schema = json.loads((FABRIC / "vendor/ocsf-1.9.0-detection_finding.schema.json").read_text())
        jsonschema.validate(ocsf_doc, ocsf_schema)
        check_otel(otel_doc)
    except (jsonschema.ValidationError, jsonschema.SchemaError) as exc:
        raise ValueError("EEE event or carrier schema check failed") from exc
    documents = {"events.jsonl": json.dumps(event, sort_keys=True, ensure_ascii=False) + "\n",
                 "summary.md": summary(event),
                 "otel.json": json.dumps(otel_doc, sort_keys=True, ensure_ascii=False, indent=2) + "\n",
                 "ocsf.json": json.dumps(ocsf_doc, sort_keys=True, ensure_ascii=False, indent=2) + "\n"}
    acceptance = {"event_id": event["event_id"], "event_doctrine": "VALIDATED",
                  "event_json_schema": "VALIDATED", "ocsf_json_schema": "VALIDATED",
                  "otel_semantic_registry_subset": "VALIDATED", "live_receiver_acceptance": "NOT_ESTABLISHED",
                  "source_authentication": "NOT_ESTABLISHED",
                  "files": {name: {"bytes": len(value.encode("utf-8")), "sha256": sha(value.encode("utf-8"))}
                            for name, value in documents.items()}}
    documents["validation.json"] = json.dumps(acceptance, sort_keys=True, indent=2) + "\n"
    return documents


class BoundedParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "INVALID_ARGUMENTS: expected local EEE manifest pair, new output directory and bounded detail limit\n")


def main(argv=None):
    parser = BoundedParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--after", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="new local directory; existing evidence is never overwritten")
    parser.add_argument("--delta-receipt", type=Path, help="retain the unchanged legacy content-ID delta format")
    parser.add_argument("--detail-limit", type=int, default=DEFAULT_DETAILS)
    args = parser.parse_args(argv)
    try:
        event, delta = observe(args.before, args.after, detail_limit=args.detail_limit)
        documents = packet(event)
    except (ValueError, TypeError, KeyError, OSError, EOFError, ImportError, RecursionError, zlib.error):
        print("UNMEASURED: invalid or unavailable EEE source comparison; no event emitted", file=sys.stderr)
        return 2
    try:
        if args.delta_receipt and args.delta_receipt.exists():
            raise FileExistsError("existing delta receipt")
        args.out.mkdir(parents=True, exist_ok=False)
        for name, value in documents.items():
            with (args.out / name).open("x", encoding="utf-8") as stream:
                stream.write(value)
        if args.delta_receipt:
            with args.delta_receipt.open("x", encoding="utf-8") as stream:
                stream.write(json.dumps(delta, indent=2, sort_keys=True) + "\n")
    except OSError:
        print("RETENTION_FAILED: preserve any partial local artifacts; no publication or execution requested", file=sys.stderr)
        return 3
    print(json.dumps({"state": "RETAINED_PARTIAL_SOURCE_OBSERVATION", "event_id": event["event_id"],
                      "impact_candidates": event["observed"]["impact_advice"]["total"],
                      "execution_requested": False}, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
