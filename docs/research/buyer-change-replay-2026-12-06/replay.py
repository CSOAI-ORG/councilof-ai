#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Offline 20-case source-change rehearsal; two actual local OTLP receivers.

No customer action, remote request, model invocation or legal finding is made.
Run: python3 replay.py --output rerun
"""
import argparse
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
REQUEST = "b24609f40a7a1ac8d658b02dff5464ded8235896b73ccbe640a1cb62efc72921"
ROUTE = "frozen:" + REQUEST
EVENT_SOURCE = ROOT / "vendor/evidence-fabric"
sys.path.insert(0, str(EVENT_SOURCE))
import event as E
from render import otel


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


handoff = module("pinned_handoff", ROOT / "vendor/review-handoff/change_handoff.py")


def sha(raw):
    return sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode()


def save(path, value):
    path.write_bytes(encoded(value))


def verify_sources():
    lock = json.loads((ROOT / "manifest.json").read_text())
    for item in lock["files"]:
        raw = (ROOT / item["file"]).read_bytes()
        if sha(raw) != item["sha256"] or len(raw) != item["bytes"]:
            raise ValueError("Pinned file differs: " + item["file"])
    return lock


def observe(case, board, reaction, evaluations, baseline, changed_report):
    b, r, es = deepcopy(board), deepcopy(reaction), deepcopy(evaluations)
    target = next(x for x in r["review_requests"] if x["request_id"] == REQUEST)
    selected_eval = next(x for x in es if x["axis"] == "safety")
    mutation = case["mutation"]
    previous = baseline
    if mutation == "capture_time_only":
        target["current_capture"]["fetched_at"] = "2099-01-01T00:00:00Z"
    elif mutation == "request_order_only":
        r["review_requests"].reverse()
        r["global_spine"]["review_requests"].reverse()
        es.reverse()
    elif mutation in ("source_bytes_changed", "changed_missing_receiver"):
        target["current_capture"]["source_sha256"] = "0" * 64
    elif mutation == "normalised_bytes_changed":
        target["current_capture"]["normalised_sha256"] = "1" * 64
    elif mutation == "source_edition_changed":
        target["current_capture"]["source_version"] = "synthetic-edition-change"
    elif mutation == "source_locator_changed":
        target["current_capture"]["source_url"] = "https://example.invalid/synthetic-source"
    elif mutation == "normalised_digest_missing":
        target["current_capture"].pop("normalised_sha256")
    elif mutation == "unknown_axis_mapping":
        target["related_gspc_axes"].append("synthetic-unknown-axis")
    elif mutation == "empty_axis_mapping":
        target["related_gspc_axes"] = []
    elif mutation == "evaluation_sidecar_changed":
        selected_eval["samples_sha256"] = "2" * 64
    elif mutation == "evaluation_revision_changed":
        selected_eval["revision"] = "3" * 40
    elif mutation == "evaluation_result_changed":
        selected_eval["results"][0]["state"] = "SYNTHETIC_DIFFERENCE"
    elif mutation == "axis_status_changed":
        next(x for x in b["axes"] if x["axis"] == "safety")["status"] = "UNMEASURED"
    elif mutation == "global_source_unavailable":
        r["global_spine"]["state"] = "ROWS_NOT_CONSUMED"
        r["global_spine"]["review_requests"] = []
    elif mutation == "cross_reference_identity_mismatch":
        next(x for x in r["global_spine"]["review_requests"]
             if x.get("frozen_comparison_request_id"))["provision_id"] = "synthetic:wrong-provision"
    elif mutation == "duplicate_request_identity":
        r["review_requests"].append(deepcopy(target))
    elif mutation == "correction_of_C04":
        previous = changed_report
    elif mutation not in ("unchanged", "unchanged_missing_receiver"):
        raise ValueError("Unknown fixture mutation")
    try:
        report = handoff.build(b, r, es, previous=previous)
    except ValueError as error:
        return {"outcome": "REJECTED", "error": str(error), "review_input_sha256": None}, None
    route = next(x for x in report["routes"] if x["id"] == ROUTE)
    if report["global_source_state"] == "ROWS_NOT_CONSUMED":
        old_global = {x["id"] for x in baseline["routes"] if x["id"].startswith("global:")}
        retained = {x["id"] for x in report["retained_global_routes_for_comparison"]}
        if retained != old_global or report["global_provisions_reported"] is not None:
            raise ValueError("Unavailable source was confused with zero or deletion")
        if old_global & set(report["absent_from_current_snapshot"]):
            raise ValueError("Unavailable rows were declared absent")
        outcome = "UNAVAILABLE_WITH_PRIOR_RETAINED"
    elif route["state"] == "HOLD_FOR_MAPPING":
        outcome = "HOLD_FOR_MAPPING"
    elif ROUTE in report["review_reopened_for_axis_evidence"]:
        outcome = "REOPENED_FOR_AXIS_EVIDENCE"
    elif ROUTE in report["new_or_changed"]:
        outcome = "CORRECTION_RETURNS_TO_REVIEW" if mutation == "correction_of_C04" else "REVIEW_TARGET_CHANGED"
    else:
        outcome = "UNCHANGED"
    return {"outcome": outcome, "route_state": route["state"],
            "review_input_sha256": route["review_input_sha256"],
            "changed_route_count": len(report["new_or_changed"]),
            "reopened_route_count": len(report["review_reopened_for_axis_evidence"]),
            "retained_global_routes": len(report["retained_global_routes_for_comparison"]),
            "global_provisions_reported": report["global_provisions_reported"],
            "absent_route_count": len(report["absent_from_current_snapshot"])}, report


def verify_eee():
    aggregate = json.loads((ROOT / "inputs/eee-aggregate.json").read_text())
    rows = [json.loads(line) for line in (ROOT / "inputs/eee-samples.jsonl").read_text().splitlines()]
    result = aggregate["evaluation_results"][0]
    if len({x["sample_id"] for x in rows}) != len(rows):
        raise ValueError("Duplicate EEE sample identity")
    if any(x["evaluation_result_id"] != result["evaluation_result_id"] for x in rows):
        raise ValueError("EEE result and row identities differ")
    if any(type(x["evaluation"]["is_correct"]) is not bool or
           x["evaluation"]["score"] != int(x["evaluation"]["is_correct"]) for x in rows):
        raise ValueError("Expected strict binary EEE rows")
    correct = sum(x["evaluation"]["is_correct"] for x in rows)
    unparsed = sum(x["metadata"]["unparsed"] for x in rows)
    if any(x["evaluation"]["is_correct"] for x in rows if x["metadata"]["unparsed"]):
        raise ValueError("Unparsed item contributed a correct answer")
    score = correct / len(rows)
    if abs(score - result["score_details"]["score"]) > 1e-12:
        raise ValueError("Published EEE score differs from rows")
    return {"state": "MATCH", "rows": len(rows), "correct": correct,
            "unparsed": unparsed, "denominator": "ALL_ITEMS", "score": score,
            "graded_only_score": correct / (len(rows) - unparsed),
            "evaluation_timestamp": aggregate["evaluation_timestamp"],
            "scope": "One retained evaluation aggregate and sidecar. Recompute published labels; no new model run or independent regrading."}


def otlp_readback(payload, events):
    from google.protobuf import json_format
    from opentelemetry.proto.collector.logs.v1.logs_service_pb2 import ExportLogsServiceRequest
    message = ExportLogsServiceRequest()
    json_format.Parse(payload.decode(), message, ignore_unknown_fields=False)
    decoded = ExportLogsServiceRequest.FromString(message.SerializeToString(deterministic=True))
    logs = [log for resource in decoded.resource_logs for scope in resource.scope_logs for log in scope.log_records]
    if len(logs) != len(events):
        raise ValueError("OTLP record count differs")
    correction_links = []
    for log, ev in zip(logs, events):
        attrs = {x.key: x.value.string_value for x in log.attributes}
        expected = {"csoai.event_id": ev["event_id"], "gen_ai.evaluation.score.label": ev["state"],
                    "csoai.subject.locator": ev["subject"]["locator"],
                    "csoai.declared_sha256": E.side_sha256(ev["declared"]),
                    "csoai.observed_sha256": E.side_sha256(ev["observed"]),
                    "csoai.sig.kid": "UNSIGNED"}
        predecessor = ev.get("supersedes")
        if predecessor is not None:
            if not isinstance(predecessor, dict) or "event_id" not in predecessor:
                raise ValueError("Correction must use the canonical predecessor object")
            expected["csoai.supersedes.event_id"] = predecessor["event_id"]
            correction_links.append({"event_id": attrs.get("csoai.event_id"),
                                     "supersedes_event_id": attrs.get("csoai.supersedes.event_id")})
        elif "csoai.supersedes.event_id" in attrs:
            raise ValueError("OTLP invented a predecessor on a non-correction event")
        if any(attrs.get(k) != v for k, v in expected.items()):
            raise ValueError("OTLP identity, state, side hash or signature label changed")
        if json.loads(attrs["csoai.limits"]) != ev["limits"]:
            raise ValueError("OTLP limitations changed")
        if "gen_ai.evaluation.score.value" in attrs:
            raise ValueError("Unmeasured fixture received a numeric score")
    return {"events_checked": len(logs), "identities_states_subjects_side_hashes_limits_preserved": True,
            "unsigned_preserved": True, "invented_numeric_scores": 0,
            "correction_links_from_wire": correction_links,
            "scope": "Independent protobuf readback of the exact bytes whose SHA256 the HTTP receiver acknowledges."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "rerun")
    args = parser.parse_args()
    lock = verify_sources()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    now = datetime.now(timezone.utc).isoformat()
    board, reaction, evaluations = [json.loads((ROOT / "inputs" / f).read_text())
                                   for f in ("board.json", "reaction.json", "eee-replay.json")]
    cases = json.loads((ROOT / "cases.json").read_text())
    if len(cases) != 20 or len({c["id"] for c in cases}) != 20:
        raise ValueError("Expected 20 distinct preregistered cases")
    baseline = handoff.build(board, reaction, evaluations)
    save(output / "handoff-baseline.json", baseline)
    changed_report = None
    observations, events, by_case = [], [], {}
    for case in cases:
        observed, report = observe(case, board, reaction, evaluations, baseline, changed_report)
        if observed["outcome"] != case["expected"]:
            raise ValueError(f"{case['id']}: expected {case['expected']}, got {observed['outcome']}")
        if case["id"] == "C04":
            changed_report = report
            save(output / "handoff-source-changed.json", report)
        observed.update({"human_acknowledgement": "UNOBSERVED", "customer_decision": "UNOBSERVED"})
        state = "UNCHECKABLE" if observed["outcome"] in ("REJECTED", "UNAVAILABLE_WITH_PRIOR_RETAINED", "HOLD_FOR_MAPPING") or not case["recipient_b"] else "PARTIAL"
        ev = E.build(subject={"kind": "route", "locator": "synthetic-enquiry:" + case["id"]},
                     claim={"text": "Observe a synthetic change against a pinned review target.", "read_at": now},
                     method={"id": "buyer-change-replay", "version": "2026-12-06", "holder": "csoai"},
                     declared={"case": case, "review_route": ROUTE}, observed=observed, state=state,
                     limits=["Synthetic enquiry; two operator-controlled local receivers.",
                             "No customer action, human acknowledgement, legal conclusion or model rerun.",
                             "Pinned draft handoff and review helpers; no production release-authority claim.",
                             "Source capture 2 December and evaluation 12 August are not refreshed by replay."],
                     supersedes={"event_id": by_case["C04"]["event_id"]} if case["id"] == "C18" else None)
        events.append(ev)
        by_case[case["id"]] = ev
        observations.append({"case_id": case["id"], "mutation": case["mutation"], "expected": case["expected"],
                             **observed, "event_id": ev["event_id"], "event_state": state,
                             "recipient_b_expected": case["recipient_b"]})
    # A modified observation with the old identifier must not be renderable.
    tampered = deepcopy(events[0])
    tampered["observed"]["outcome"] = "SYNTHETIC_TAMPER"
    if not any("event_id" in error for error in E.validate(tampered)):
        raise ValueError("Event tamper control did not discriminate")
    eee = verify_eee()
    authority_dir = output / "authority"
    command = ["node", str(ROOT / "authority/tests/department-fixture.mjs"),
               str(output / "handoff-baseline.json"), str(output / "handoff-source-changed.json"), str(authority_dir), ROUTE]
    subprocess.run(command, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    authority = json.loads((authority_dir / "outcomes.json").read_text())
    os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"
    receipts = {}
    from importlib.metadata import version
    if version("protobuf") != "6.33.6" or version("opentelemetry-proto") != "1.42.1":
        raise ValueError("Install the exact versions pinned in requirements.txt")
    receiver = module("pinned_receiver", ROOT / "vendor/receiver/receive_otlp.py")
    for name in ("A", "B"):
        selected = events if name == "A" else [ev for c, ev in zip(cases, events) if c["recipient_b"]]
        events_path = output / f"receiver-{name}.events.jsonl"
        E.write_jsonl(events_path, selected)
        payload = encoded(otel.render_batch(selected))
        payload_path = output / f"receiver-{name}.otlp.json"
        payload_path.write_bytes(payload)
        receipt = receiver.receive(payload_path, events_path)
        receipt["readback"] = otlp_readback(payload, selected)
        receipt["received_at"] = datetime.now(timezone.utc).isoformat()
        receipts[name] = receipt
        save(output / f"receiver-{name}.receipt.json", receipt)
    missing = [c["id"] for c, ev in zip(cases, events) if ev["event_id"] not in receipts["B"]["received_ids"]]
    if missing != ["C19", "C20"] or receipts["A"]["events_received"] != 20 or receipts["B"]["events_received"] != 18:
        raise ValueError("Receiver-loss controls differed")
    correction = by_case["C18"]
    if correction["supersedes"] != {"event_id": by_case["C04"]["event_id"]}:
        raise ValueError("Correction lost predecessor")
    for receipt in receipts.values():
        if not {correction["event_id"], correction["supersedes"]["event_id"]} <= set(receipt["received_ids"]):
            raise ValueError("Receiver cannot resolve correction and original")
        expected_link = {"event_id": correction["event_id"], "supersedes_event_id": correction["supersedes"]["event_id"]}
        if receipt["readback"]["correction_links_from_wire"] != [expected_link]:
            raise ValueError("Receiver did not preserve exactly one typed correction link")
    authority_summary = {name: {"state": authority[name]["state"], "reason": authority[name].get("reason")}
                         for name in ("valid", "evidence_changed", "reviewer_withdrawn", "cross_case", "missing_decision", "expired")}
    result = {"schema": "csoai.buyer-change-replay-result/1", "observed_at": now,
              "scope": "Synthetic source-change and receiver rehearsal; no independent customer or human acknowledgement.",
              "case_count": len(cases), "expectations_met": len(observations), "case_results": observations,
              "source_observed_at": reaction["observed_at"], "baseline_routes": len(baseline["routes"]),
              "baseline_axes": len(baseline["axes"]), "coverage_assertion": "No worldwide completeness or refreshed-axis claim.",
              "canonical_event_states": dict(Counter(e["state"] for e in events)),
              "all_events_unsigned": all(e["signature"] is None for e in events),
              "tampered_event_rejected": True, "eee_record_replay": eee,
              "receiver_A_count": receipts["A"]["events_received"], "receiver_B_count": receipts["B"]["events_received"],
              "missing_receiver_B_cases": missing, "human_acknowledgements_observed": 0,
              "correction": {"case": "C18", "event_id": correction["event_id"], "supersedes": correction["supersedes"],
                             "both_ids_received_at_both_receivers": True,
                             "relationship_transport": "Both exact HTTP request payloads decode to the typed csoai.supersedes.event_id linking C18 to C04. Canonical records retain the original supersedes object.",
                             "both_receivers_preserved_typed_predecessor": True},
              "authority_fixture": {"scope": authority["boundary"], "source_helper": authority["source_helper"], "controls": authority_summary},
              "manifest_sha256": sha((ROOT / "manifest.json").read_bytes()),
              "limitations": ["A green fixture means its stated expectation was met; it does not approve an enquiry.",
                              "Missing source digests change review input; the pinned handoff does not validate legal sufficiency.",
                              "The authority test uses an ephemeral test key and test policy; no real human enrolment is proved.",
                              "HTTP 200 and protobuf readback do not establish external acceptance, durable storage or a response deadline.",
                              "Both local wire readbacks carry the predecessor identifier; no outside acknowledgement or downstream business decision was observed."]}
    save(output / "result.json", result)
    saved = [{"file": str(p.relative_to(output)), "bytes": p.stat().st_size, "sha256": sha(p.read_bytes())}
             for p in sorted(output.rglob("*")) if p.is_file()]
    save(output / "receipt.json", {"observed_at": datetime.now(timezone.utc).isoformat(), "files": saved,
                                  "reproduction": "python3 replay.py --output rerun", "expected_case_count": 20})
    print(json.dumps({"expectations_met": len(observations), "receiver_counts": [20, 18],
                      "missing_receiver_B_cases": missing, "authority_controls": authority_summary,
                      "result_sha256": sha((output / "result.json").read_bytes())}, indent=2))


if __name__ == "__main__":
    main()
