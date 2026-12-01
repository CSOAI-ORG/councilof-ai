#!/usr/bin/env python3
"""CSOAI research-only federated evidence-quest receiver (stdlib, Python >=3.9).

One public source -> exact-byte replay -> scope/authority gates -> separate
human-review referral. Does NOT verify an Ed25519 signature, issue a canonical
GSPC capsule, establish legal applicability, enrol a human or approve effects.
"""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

SCHEMA = "csoai.academic-evidence-quest/0.1"
RECEIPT_SCHEMA = "csoai.academic-evidence-return/0.1"
MAX_BYTES = 2_000_000
ALLOWED_SOURCE_HOSTS = {"councilof.ai", "www.legislation.gov.uk"}

def sha256(b):
    return hashlib.sha256(b).hexdigest()

def canonical(obj):
    """Stable demo JSON, NOT RFC8785/JCS or a signing preimage."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()

def pin_source(url):
    u = urlparse(url)
    if u.scheme != "https" or u.hostname not in ALLOWED_SOURCE_HOSTS or u.username or u.password:
        raise ValueError("UNAPPROVED_PUBLIC_SOURCE_HOST")
    req = Request(url, headers={"User-Agent": "CSOAI-academic-quest-readonly/0.1"})
    with urlopen(req, timeout=15) as f:
        if f.geturl().split("/")[2] not in ALLOWED_SOURCE_HOSTS:
            raise ValueError("REDIRECT_OUTSIDE_ALLOWLIST")
        data = f.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("SOURCE_TOO_LARGE")
    return data

def test_hex64(s):
    return isinstance(s, str) and len(s) == 64 and all(c in "0123456789abcdef" for c in s)

def result(state, task=None, source=None, detail=""):
    return {
        "schema": RECEIPT_SCHEMA,
        "state": state,
        "detail": detail,
        "task_id": task.get("task_id") if isinstance(task, dict) else None,
        "subject_id": task.get("subject_id") if isinstance(task, dict) else None,
        "source_sha256_observed": sha256(source) if isinstance(source, bytes) else None,
        "measurement_admission": False,
        "authenticated_human": False,
        "operational_authority": False,
        "legal_applicability_established": False,
        "compliance_certified": False,
        "institution_accepted": False,
        "council_signed": False,
        "public_correction_applied": False
    }

def evaluate(task, source, submission):
    """Fail closed. A matched source is evidence reproduction, not an action permit."""
    if not isinstance(task, dict) or task.get("schema") != SCHEMA:
        return result("REJECT_INVALID_TASK", task, source)
    ts = task.get("source", {})
    if not isinstance(ts, dict) or not test_hex64(ts.get("sha256")):
        return result("REJECT_INVALID_SOURCE_PIN", task, source)
    if task.get("method") != "SHA256_EXACT_SOURCE_READBACK":
        return result("HOLD_UNQUALIFIED_METHOD", task, source)
    u = urlparse(ts.get("url", ""))
    if u.scheme != "https" or u.hostname not in ALLOWED_SOURCE_HOSTS:
        return result("REJECT_UNAPPROVED_SOURCE_HOST", task, source)
    if task.get("gspc_axis") not in ("continuity", "provenance", "claim-maintenance", "regulatory-framework", "interop-conformance"):
        return result("HOLD_AXIS_APPLICABILITY", task, source)
    if task.get("rights_scope") != "PUBLIC_RESEARCH_NO_REDISTRIBUTION":
        return result("HOLD_SOURCE_RIGHTS", task, source)
    if not isinstance(source, bytes):
        return result("HOLD_SOURCE_UNAVAILABLE", task, source)
    if len(source) > MAX_BYTES:
        return result("HOLD_SOURCE_TOO_LARGE", task, source)
    if sha256(source) != ts["sha256"]:
        return result("HOLD_CHANGED_SOURCE_CORRECTION_NEEDED", task, source,
                      "Original pinned source remains historically distinct; prepare successor review")
    if not isinstance(submission, dict) or submission.get("task_sha256") != sha256(canonical(task)):
        return result("REJECT_WRONG_TASK_BINDING", task, source)
    if submission.get("observed_sha256") != sha256(source):
        return result("REJECT_WRONG_OBSERVATION", task, source)
    if submission.get("claims_execution_approval") is not False:
        return result("REJECT_UNSUPPORTED_AUTHORITY_CLAIM", task, source)
    if submission.get("claims_accredited_certification") is not False:
        return result("REJECT_UNSUPPORTED_CERTIFICATION_CLAIM", task, source)
    if submission.get("provenance_kind") != "REPRODUCED_SOURCE_BYTES":
        return result("HOLD_UNQUALIFIED_PROVENANCE", task, source)
    if not submission.get("environment") or not isinstance(submission["environment"], str):
        return result("HOLD_REPLAY_ENVIRONMENT_MISSING", task, source)
    if task.get("subject_scope") in ("TOKEN_OWNERSHIP", "FINANCIAL_SETTLEMENT", "LIVE_AGENT_EFFECT"):
        return result("HOLD_INSTITUTIONAL_AUTHORITY", task, source,
                      "Public research evidence cannot establish ownership, settlement, or approval")
    regulation = task.get("regulatory_context", {})
    if not isinstance(regulation, dict):
        return result("REJECT_INVALID_REGULATORY_CONTEXT", task, source)
    if regulation.get("mode") == "AS_OF_REVIEW_REQUIRED":
        fields = ("jurisdiction", "instrument_id", "provision_id", "claimed_effective_at", "edition_sha256")
        if any(not regulation.get(k) for k in fields) or not test_hex64(regulation.get("edition_sha256")):
            return result("HOLD_REGULATORY_VERSION_UNQUALIFIED", task, source)
        return result("HOLD_QUALIFIED_LEGAL_REVIEW", task, source,
                      "Official edition bytes alone do not establish legal applicability")
    if regulation.get("mode") != "NO_LEGAL_CLAIM":
        return result("HOLD_UNSUPPORTED_REGULATORY_MODE", task, source)
    return result("REPRODUCED_SOURCE_ONLY", task, source,
                  "Eligible for external reviewer comparison; no university review, signature or operational approval")

def submission_for(task, source):
    return {
        "task_sha256": sha256(canonical(task)),
        "observed_sha256": sha256(source),
        "provenance_kind": "REPRODUCED_SOURCE_BYTES",
        "environment": "Python stdlib local research runner",
        "claims_execution_approval": False,
        "claims_accredited_certification": False
    }

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("task", type=Path)
    p.add_argument("--source-file", type=Path, help="Exact bytes; no network call")
    p.add_argument("--out", type=Path, help="Private local evidence receipt")
    args = p.parse_args()
    task = json.loads(args.task.read_text("utf8"))
    raw = args.source_file.read_bytes() if args.source_file else pin_source(task["source"]["url"])
    receipt = evaluate(task, raw, submission_for(task, raw))
    print(json.dumps(receipt, sort_keys=True, indent=2))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n", "utf8")
    if receipt["state"] not in ("REPRODUCED_SOURCE_ONLY", "HOLD_QUALIFIED_LEGAL_REVIEW"):
        raise SystemExit(1)

if __name__ == "__main__":
    main()
