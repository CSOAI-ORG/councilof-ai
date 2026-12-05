"""Project a full frozen-corpus comparison into scoped, unsigned review work."""
import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import datetime
from urllib.parse import urlsplit
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "harness/meok-memory-venturi"))
sys.path.insert(0, str(ROOT / "measurement/experiments/assurance-fault-twin"))
import fault_twin
from memory_venturi import HostContext, Request, RevisionBoundCache, SourceState, WorkerIdentity

MATCH = "MATCHED_FROZEN_DIGEST_AT_CAPTURE"
CHANGED = "DIFFERS_FROM_FROZEN_DIGEST_AT_CAPTURE"
MISSING = "COMPARABLE_CAPTURE_UNAVAILABLE"
SHA = re.compile("[a-f0-9]{64}")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checked_status(key, row, frozen):
    baseline = frozen["anchors"][key]
    if row["frozen_sha256"] != baseline:
        raise ValueError(f"Frozen digest mismatch for {key}")
    observed = row.get("capture")
    if observed is None:
        expected = MISSING
    else:
        if (observed["normaliser_version"] != frozen["normaliser_version"]
                or not SHA.fullmatch(observed["source_sha256"])
                or not SHA.fullmatch(observed["normalised_sha256"])):
            raise ValueError(f"Incomparable capture at {key}")
        expected = MATCH if observed["normalised_sha256"] == baseline else CHANGED
    if row["comparison"] != expected:
        raise ValueError(f"Comparison state disagrees with evidence for {key}")
    return expected


def simulation(provision, before, after):
    """Exercise the existing receiver cache and fault twin within an isolated host."""
    context = HostContext("regulatory-replay", "local-receiver", "simulation-v1", 60)
    revisions = {provision: SourceState(before, True), "control:unchanged": SourceState(before, True)}
    cache = RevisionBoundCache(":memory:", resolve=lambda ctx, ids: {k: revisions[k] for k in ids},
                               authorise=lambda ctx, ids: ctx == context, clock=lambda: 0.0)
    worker = WorkerIdentity(*(["local-revision-replay-v1"] * 8))

    def read(key):
        return cache.run(context, Request(b"revision", (key,), worker),
                         compute=lambda body, pins: pins[key].encode(),
                         verify=lambda value: value == revisions[key].revision.encode())

    try:
        read(provision)
        read("control:unchanged")
        if read(provision)["state"] != "REUSED_RESULT":
            raise ValueError("Cache baseline did not reproduce")
        revisions[provision] = SourceState(after, True)
        invalidated = cache.invalidate_from_impact(tenant=context.tenant, affected=(provision,), truncated=False)
        replacement = read(provision)
        control = read("control:unchanged")
        if (invalidated["invalidated"] != 1 or replacement["state"] != "FRESH_RESULT"
                or control["state"] != "REUSED_RESULT"):
            raise ValueError("Scoped invalidation failed")
    finally:
        cache.close()
    # Same fault twin used by the SovSpace-compatible consequence graph. Only
    # synthetic actuation and no-actuation are contrasted on a stale instrument.
    outcomes = {}
    for mode, attempt in (("hold", False), ("proceed_with_stale_instrument", True)):
        run = fault_twin.simulate(fault_twin.Scenario(effect_attempted=attempt, measurement_fresh=False))
        outcomes[mode] = {"state": run["state"], "effect_in_simulation": run["effect_in_simulation"],
                          "warnings": run["warnings"]}
    return {"realm": "SIMULATED", "isolated_meok_cache": {"invalidated": invalidated["invalidated"],
            "dependent_result": replacement["state"], "unrelated_result": control["state"]},
            "assurance_fault_twin": outcomes}


def catalogue_work(report, summary, read_pin):
    pin = report["files_sha256"].get("discovery_candidates.jsonl")
    if pin is None or summary.get("catalogue_capture_state") == "UNAVAILABLE":
        return {"state": "CATALOGUE_CANDIDATES_UNAVAILABLE", "captured_candidates": None, "requests": []}
    rows = [json.loads(line) for line in read_pin(pin).splitlines()]
    upstream_state = report["catalogue_delivery"]["state"]
    expected_state = "REVIEW_QUEUE_AVAILABLE" if rows else "NO_RETAINED_CANDIDATES"
    if len(rows) != report["counts"]["discovery_candidates"] or upstream_state != expected_state:
        raise ValueError("Catalogue candidate accounting failed")

    requests = {}
    for row in rows:
        key, source, native = row["request_id"], row["source"], row["identifier"]
        old, new, event = row["previous_digest"], row["digest"], row["event"]
        presence = {"ENTRY_REVISED": (True, True), "ENTRY_ADDED_TO_INDEX": (False, True),
                    "ABSENT_FROM_PUBLISHER_INDEX": (True, False), "ENTERED_OBSERVED_WINDOW": (False, True)}
        if (not re.fullmatch("[a-z][a-z0-9-]{0,63}", source)
                or not isinstance(native, str) or not 0 < len(native) <= 4096 or any(ord(c) < 32 for c in native)
                or event not in presence or presence[event] != (old is not None, new is not None)
                or row.get("observation_basis") not in ("PUBLISHER_INDEX_OBSERVATION", "PUBLISHER_VERSION_REPLAY")
                or row.get("publication_kind") not in ("INSTITUTIONAL_DIRECTORY", "PUBLISHER_INDEX_METADATA",
                                                       "LEGAL_RESEARCH_GUIDE", "AI_POLICY_INITIATIVE_METADATA")
                or any(not isinstance(v, str) or not SHA.fullmatch(v)
                                      for v in (old, new) if v is not None)
                or row["route"] != "VERIFY_PUBLICATION_STATUS_AND_ASSESS_SCOPE"
                or row["legal_applicability"] != "UNASSESSED"):
            raise ValueError("Catalogue candidate cannot establish a review event")
        identity = json.dumps([source, native, event, old, new, row["url"]], ensure_ascii=False, separators=(",", ":")).encode()
        if key != digest(identity) or key in requests:
            raise ValueError("Invalid or duplicate catalogue request identity")
        if (any(not SHA.fullmatch(row[field]) for field in ("source_response_sha256", "source_index_sha256", "receipt_sha256"))
                or any(type(row[field]) is not int or row[field] <= 0 for field in ("run_id", "run_attempt"))):
            raise ValueError("Missing catalogue capture provenance")
        url = urlsplit(row["url"])
        observed = datetime.fromisoformat(row["observed_at"].replace("Z", "+00:00"))
        if (url.scheme != "https" or not url.hostname or url.username or url.password
                or observed.tzinfo is None or observed.utcoffset() is None):
            raise ValueError("Invalid catalogue observation URL or time")
        requests[key] = {k: row[k] for k in ("request_id", "source", "identifier", "url", "event", "previous_digest",
                            "digest", "observed_at", "source_response_sha256", "source_index_sha256", "run_id",
                            "run_attempt", "receipt_sha256", "route", "publication_kind", "observation_basis", "legal_applicability")}
        if row["publication_kind"] == "LEGAL_RESEARCH_GUIDE":
            requests[key]["scope"] = "RESEARCH_LOCATOR_ONLY"
        if row["publication_kind"] == "AI_POLICY_INITIATIVE_METADATA":
            requests[key]["scope"] = "POLICY_INITIATIVE_METADATA_ONLY"
        if "publisher_listed_url" in row:
            listed = urlsplit(row["publisher_listed_url"])
            if listed.scheme not in ("http", "https") or not listed.hostname or listed.username or listed.password:
                raise ValueError("Invalid publisher-listed directory URL")
            requests[key]["publisher_listed_url"] = row["publisher_listed_url"]
        requests[key].update(state="AWAITING_HUMAN_REVIEW", enactment_verified=False,
                             correction_issued=False, measurement_state="UNMEASURED")
    return {"state": upstream_state, "sha256": pin, "captured_candidates": len(rows),
            "requests": [requests[k] for k in sorted(requests)]}


def upstream_work(summary, directory, local_requests):
    state = (summary or {}).get("state", "NO_UPSTREAM_SNAPSHOT")
    if state != "UPSTREAM_OBSERVATION_VERIFIED" or directory is None:
        return {"state": "ROWS_NOT_CONSUMED", "upstream_state": state}

    def read_pin(pin):
        if not isinstance(pin, str) or not SHA.fullmatch(pin):
            raise ValueError("Invalid content-addressed spine digest")
        data = (directory / pin).read_bytes()
        if digest(data) != pin:
            raise ValueError("Retained spine content hash mismatch")
        return data

    report = json.loads(read_pin(summary["report_sha256"]))
    rows_bytes = read_pin(summary["rows_sha256"])
    if (summary["authority"] != "REVIEW_BRANCH_DATA" or not re.fullmatch("[a-f0-9]{40}", summary["commit"])
            or summary["generated_at"] != report["generated_at"]
            or summary["rows_sha256"] != report["files_sha256"]["provision_state.jsonl"]
            or report["root_v1_matches_frozen"] is not True):
        raise ValueError("Pinned spine identity disagrees with report")
    rows = [json.loads(line) for line in rows_bytes.splitlines()]
    classes = Counter(row["current_law_class"] for row in rows)
    ids = {row["provision_id"] for row in rows}
    if (len(ids) != len(rows) or len(rows) != summary["provisions"]
            or len({row["jurisdiction"] for row in rows}) != summary["jurisdiction_codes"]
            or len({row["instrument_id"] for row in rows}) != summary["instrument_ids"]
            or len(rows) != report["counts"]["provisions"] or classes != summary["upstream_classes"]
            or classes != report["counts"]["current_law_class"]):
        raise ValueError("Pinned spine provision accounting failed")

    drafts = defaultdict(list)
    stale_pin = report["files_sha256"].get("stale_drafts.jsonl")
    stale_state = "UNAVAILABLE"
    if stale_pin and summary.get("stale_draft_state") != "UNAVAILABLE":
        stale_rows = [json.loads(line) for line in read_pin(stale_pin).splitlines()]
        if (len(stale_rows) != report["counts"]["agent_rows_stale_amended"]
                or len({d["obligation_id"] for d in stale_rows}) != len(stale_rows)):
            raise ValueError("Stale obligation accounting failed")
        for draft in stale_rows:
            key = draft["provision_id"]
            if key not in ids or not draft["obligation_id"].startswith(key + "#"):
                raise ValueError("Stale obligation does not bind an upstream provision")
            drafts[key].append(draft["obligation_id"])
        stale_state = "ROWS_VERIFIED"
    links = {r["provision_id"]: r["request_id"] for r in local_requests}
    queue = []
    for row in rows:
        key = row["provision_id"]
        classification = row["current_law_class"]
        if classification not in ("AMENDED", "INSERTED", "DELETED") and key not in drafts:
            continue
        # v3_sha256 is the consolidated span. On some sources the engine only
        # supplies an edition identifier; current_sha256 may be an OJ re-read.
        pin = row.get("v3_sha256") or None
        if pin is not None and not SHA.fullmatch(pin):
            raise ValueError("Invalid consolidated span digest")
        identity = [key, classification, pin, row.get("v2_sha256"), row.get("current_law_source"),
                    row.get("current_sha256"), sorted(drafts[key])]
        request = {"request_id": digest(json.dumps(identity, separators=(",", ":")).encode()),
                   "provision_id": key, "jurisdiction": row["jurisdiction"], "instrument_id": row["instrument_id"],
                   "upstream_classification": classification, "consolidated_span_sha256": pin,
                   "upstream_edition": row.get("current_law_source"), "carried_forward": row.get("carried_forward"),
                   "current_law_status_verified": False, "enactment_verified": False,
                   "request": "VERIFY_PUBLICATION_STATUS_AND_ASSESS_SCOPE", "state": "AWAITING_HUMAN_REVIEW",
                   "stale_draft_ids": sorted(drafts[key]), "frozen_comparison_request_id": links.get(key)}
        queue.append(request)
    return {"state": "VERIFIED_REVIEW_BRANCH_INPUT", "commit": summary["commit"],
            "rows_sha256": summary["rows_sha256"], "report_sha256": summary["report_sha256"],
            "provisions_examined": len(rows), "upstream_classes": dict(classes),
            "official_catalogue": catalogue_work(report, summary, read_pin),
            "stale_drafts_state": stale_state, "stale_drafts_sha256": stale_pin,
            "stale_drafts_reviewable": sum(map(len, drafts.values())) if stale_state == "ROWS_VERIFIED" else None,
            "review_requests": sorted(queue, key=lambda row: row["provision_id"])}


def canadian_impact(summary, directory):
    if not summary or summary.get("state") not in ("VERIFIED_CURRENT_PUBLISHER_REVISION", "INDEX_BEHIND_PUBLISHER") or directory is None:
        return {"state": "PUBLISHER_SECTIONS_UNAVAILABLE"}
    def retained(pin):
        if not isinstance(pin, str) or not SHA.fullmatch(pin):
            raise ValueError("Invalid section collection pin")
        content = (directory / pin).read_bytes()
        if digest(content) != pin:
            raise ValueError("Incorrect section collection bytes")
        return content

    import gzip
    manifest = json.loads(retained(summary["manifest_sha256"]))
    if (manifest["frozen_publisher_commit"], manifest["observed_publisher_commit"]) != (summary["frozen_commit"], summary["indexed_commit"]):
        raise ValueError("Wrong Canadian revision pair")
    pin = manifest["files"]["differences.jsonl.gz"]["sha256"]
    changes = Counter()
    replays = 0
    examples = {}
    for line in gzip.decompress(retained(pin)).splitlines():
        path, key, kind, before, after = json.loads(line)
        changes[kind] += 1
        if before is not None and after is not None:
            if before[2] == after[2]:
                continue
            case = simulation(path + "#" + key, before[2], after[2])
            replays += 1
            examples.setdefault(kind, {"path": path, "section": key, "simulation": case})
    expected = {k: v for k,v in manifest["comparison_counts"].items() if k != "UNCHANGED"}
    if changes != expected or manifest["comparison_counts"] != summary["comparison_counts"]:
        raise ValueError("Canadian change ledger totals disagree")
    return {"state": "SOURCE_IMPACT_REVIEW_AVAILABLE", "review_rows": sum(changes.values()),
            "source_change_classes": dict(changes), "differences_sha256": pin,
            "differences_url": summary["manifest_url"].removesuffix("manifest.json") + "differences.jsonl.gz",
            "isolated_cache_invalidations": replays, "simulated_branches": 2 * replays, "examples": examples,
            "case_dependency_mapping": "UNESTABLISHED", "production_delivery": "UNOBSERVED",
            "legal_effect": "UNASSESSED", "human_decision_recorded": False, "correction_issued": False}


def policy_impact(summary, directory):
    if not summary or summary.get("state") != "INDEX_REPLAY_VERIFIED" or directory is None:
        return {"state": "POLICY_INDEX_UNAVAILABLE"}
    from capture_oecd_policy import unpack, BASELINE_SHA
    def retained(pin):
        if not SHA.fullmatch(pin):
            raise ValueError("Invalid policy input digest")
        data = (directory / pin).read_bytes()
        if digest(data) != pin:
            raise ValueError("Policy input bytes differ")
        return data
    manifest = json.loads(retained(summary["manifest_sha256"]))
    meta = manifest["files"]["differences.json.gz"]
    changes = unpack(retained(meta["sha256"]), meta["decompressed_sha256"])
    classes = Counter(row[1] for row in changes)
    expected = {k:v for k,v in summary["comparison_counts"].items() if k != "UNCHANGED"}
    if (manifest["current_sha256"] != summary["index_sha256"] or manifest["baseline_sha256"] != BASELINE_SHA
            or classes != expected or len({row[0] for row in changes}) != len(changes)):
        raise ValueError("Policy reaction ledger does not replay")
    return {"state": "POLICY_INDEX_REVIEW_AVAILABLE", "indexed_entries": summary["entries"],
            "review_rows": len(changes), "source_change_classes": dict(classes),
            "differences_sha256": meta["sha256"], "differences_url": summary["manifest_url"].removesuffix("manifest.json") + "differences.json.gz",
            "routing": "CORPUS_WATCH_CATALOGUE_REVIEW", "legal_effect": "UNASSESSED",
            "production_delivery": "UNOBSERVED", "human_decision_recorded": False, "correction_issued": False}


def project(raw, root=ROOT, spine_dir=None):
    report = json.loads(raw)
    sources = {}
    def read(relative):
        content = (root / relative).read_bytes()
        sources[relative] = digest(content)
        return json.loads(content)

    frozen = read("public/interop/frozen-provision-hashes.json")
    coverage = read("public/mechanism/coverage.json")
    sidecar = read("public/mechanism/capsule-provision-bindings.json")
    manifest_root = frozen["corpus_root"]
    anchors = frozen["anchors"]
    rebuilt = digest("".join(key + anchors[key] for key in sorted(anchors)).encode())
    if (report["schema"] != "csoai.frozen-live-comparison/1"
            or set(report["by_provision"]) != set(anchors)
            or frozen["provisions"] != len(anchors)
            or report["normaliser_version"] != frozen["normaliser_version"]
            or any(value != manifest_root for value in (rebuilt, report["corpus_root"],
                   coverage["corpus"]["corpus_root"], sidecar["generated_from"]["manifest"]["corpus_root"]))):
        raise ValueError("Incomplete comparison or inconsistent frozen corpus")
    dependencies = defaultdict(list)
    for batch in sidecar["batches"]:
        for binding in batch["bindings"]:
            for source in binding["provisions"]:
                key = source["provision_id"]
                if source["corpus_root"] == manifest_root and anchors.get(key) == source["provision_sha256"]:
                    dependencies[key].append({"batch": batch["batch"], "capsule_id": binding["capsule_id"]})
    mapping = {r["provision_id"]: r for r in coverage["provisions_touched"]}
    capped = set(coverage["corpus"]["source_texts"]["texts_at_frozen_cap"])
    counts = Counter()
    reviews = []
    missing = []
    for key, row in sorted(report["by_provision"].items()):
        state = checked_status(key, row, frozen)
        counts[state] += 1
        if state == MISSING:
            missing.append(key)
            continue
        if state == MATCH:
            continue
        prior = anchors[key]
        capture = row["capture"]
        successor = capture["normalised_sha256"]
        mapped = mapping.get(key, {})
        if mapped and mapped["provision_sha256"] != prior:
            raise ValueError(f"Impact mapping digest mismatch for {key}")
        # This identifies the open review for the same exact comparison. Retried
        # collection of unchanged edition bytes does not create another request.
        identity = [manifest_root, key, prior, successor, capture["source_sha256"]]
        request_id = digest(json.dumps(identity, separators=(",", ":")).encode())
        reviews.append({"request_id": request_id, "provision_id": key, "frozen_sha256": prior,
                        "current_capture": capture, "frozen_text_capped": key in capped,
                        "workflow_state": "AWAITING_HUMAN_REVIEW",
                        "request": "ASSESS_SOURCE_IMPACT_AND_DECIDE_WHETHER_TO_REMEASURE",
                        "related_gspc_axes": mapped.get("related_axes", []),
                        "mapped_predicates": mapped.get("predicates", []),
                        "crosswalk_rows": mapped.get("crosswalk_rows", []),
                        "historical_capsule_bindings": dependencies[key],
                        "claim_maintenance": "REVIEW_DERIVED_CLAIMS_FOR_CORRECTION",
                        "simulation": simulation(key, prior, successor)})
    return {"schema": "csoai.regulatory-reaction/1", "observed_at": report["observed_at"],
            "comparison_sha256": digest(raw), "corpus_root": manifest_root,
            "routing_source_sha256": sources, "comparison_counts": dict(counts),
            "global_spine": upstream_work(report.get("global_spine"), spine_dir, reviews),
            **({"publisher_collection_reviews": {"ca_federal": canadian_impact(report["publisher_collections"].get("ca_federal"), spine_dir)}} if "publisher_collections" in report else {}),
            **({"japan_article_review": {"state": report["publisher_collections"]["jp_egov"]["state"],
                "publication": report["publisher_collections"]["jp_egov"].get("manifest_url"),
                "index_sha256": report["publisher_collections"]["jp_egov"].get("article_index_sha256"),
                "action": "REVIEW_NAMED_CLAIM_AND_EDITION", "applicability": "UNASSESSED"}}
               if "jp_egov" in report.get("publisher_collections", {}) else {}),
            **({"policy_catalogue_reviews": {"oecd_ai": policy_impact(report["policy_catalogues"].get("oecd_ai"), spine_dir)}} if "policy_catalogues" in report else {}),
            "source_recovery_required": missing, "review_requests": reviews,
            "applicability": "REVIEW_REQUIRED", "production_delivery": "UNOBSERVED",
            "measurement_state": "UNMEASURED", "signed": False,
            "human_decision_recorded": False, "correction_issued": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--comparison", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--spine-dir", type=Path, help="Directory of exact retained spine files by SHA-256")
    args = parser.parse_args()
    result = project(args.comparison.read_bytes(), spine_dir=args.spine_dir)
    with tempfile.NamedTemporaryFile("w", dir=args.out.parent, delete=False) as temp:
        try:
            json.dump(result, temp, indent=2, ensure_ascii=False)
            temp.write("\n")
            temp.close()
            os.replace(temp.name, args.out)
        finally:
            Path(temp.name).unlink(missing_ok=True)


if __name__ == "__main__":
    main()
