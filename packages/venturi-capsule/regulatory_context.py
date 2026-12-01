"""Live-to-frozen comparison observations carried by the batch record.

A capture is supplied by the producer. Its hashes identify the source document
and the extracted, normalised provision. The batch verifies the comparison and
its association with each capsule. Source identity, current edition and
applicability need separate trusted review.
"""
import datetime as dt
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

SCHEMA = "csoai.regulatory-comparison-context/0.1"
UNMAPPED = "PROVISION_MAPPING_UNESTABLISHED"
UNOBSERVED = "COMPARABLE_CAPTURE_UNAVAILABLE"
HEX = re.compile(r"[0-9a-f]{64}")
CAPTURE_KEYS = {"source_url", "source_version", "source_sha256", "fetched_at",
                "normaliser_version", "normalised_sha256"}


def utc_time(value):
    parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() != dt.timedelta(0):
        raise ValueError("A UTC observation timestamp is required")
    return parsed


def load_captures(path):
    if path is None:
        return {}
    captured = json.loads(Path(path).read_bytes())
    if not isinstance(captured, dict) or captured.get("schema") != "csoai.regulatory-captures/0.1":
        raise ValueError("Unexpected regulatory capture schema")
    rows = captured.get("by_provision")
    if not isinstance(rows, dict):
        raise ValueError("Missing provision observations")
    return rows


def count_bindings(seen, capsule):
    provisions = capsule.get("provisions", [])
    for row in provisions:
        key = row["provision_id"]
        anchor = {"corpus_root": row["corpus_root"], "frozen_sha256": row["provision_sha256"]}
        if key in seen and seen[key] != anchor:
            raise ValueError("Conflicting frozen provision bindings in batch")
        seen[key] = anchor
    return bool(provisions)


def context_for(seen, unbound, bound, captures, normaliser):
    observations = {}
    for key, anchor in sorted(seen.items()):
        capture = captures.get(key)
        comparison = UNOBSERVED
        if capture is not None:
            if not isinstance(capture, dict) or set(capture) != CAPTURE_KEYS:
                raise ValueError("Malformed regulatory source capture")
            if any(not isinstance(v, str) or not v for v in capture.values()):
                raise ValueError("Capture fields must be nonempty strings")
            source = urlsplit(capture["source_url"])
            if source.scheme != "https" or not source.hostname or source.username or source.password:
                raise ValueError("Capture source must be an HTTPS document")
            utc_time(capture["fetched_at"])
            if not all(HEX.fullmatch(capture[field]) for field in ("source_sha256", "normalised_sha256")):
                raise ValueError("Invalid capture digest")
            if not normaliser or capture["normaliser_version"] != normaliser:
                comparison = "UNCOMPARABLE_NORMALISER"
            elif capture["normalised_sha256"] == anchor["frozen_sha256"]:
                comparison = "MATCHED_FROZEN_DIGEST_AT_CAPTURE"
            else:
                comparison = "DIFFERS_FROM_FROZEN_DIGEST_AT_CAPTURE"
        observations[key] = {**anchor, "jurisdiction": "EU", "comparison": comparison, "capture": capture}
    return {"schema": SCHEMA, "frozen_normaliser_version": normaliser,
            "mapped_capsules": bound, "unmapped_capsules": unbound,
            "unmapped_state": UNMAPPED, "by_provision": observations,
            "current_law_claim_state": "REVIEW_REQUIRED"}


def verify_context(given, seen, unbound, bound, normaliser):
    if not isinstance(given, dict):
        raise ValueError("Invalid regulatory context")
    observations = given.get("by_provision")
    if not isinstance(observations, dict) or set(observations) != set(seen):
        raise ValueError("Regulatory context must cover the exact referenced provisions")
    if any(not isinstance(row, dict) for row in observations.values()):
        raise ValueError("Malformed regulatory comparison row")
    captures = {key: row.get("capture") for key, row in observations.items()}
    expected = context_for(seen, unbound, bound, captures, normaliser)
    if given != expected:
        raise ValueError("Regulatory context differs from capsule bindings or observations")
