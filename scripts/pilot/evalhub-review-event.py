#!/usr/bin/env python3
"""Project the pinned GSPC EvalHub appraisal into the existing unsigned evidence event.

Reads only explicitly selected local files. Reuses gspc-harness PR24 instead of
copying its verifier. No model run, network request, signature, human decision,
receiver submission or production effect is performed.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("csoai_evaluation_event", ROOT / "packages/evidence-fabric/event.py")
EVENT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(EVENT)
RECEIVER_REVISION = "3d6a2519b172f36902aa9f0b64ce10796850f7cf"
RECEIVER_FILES = {
    "bin/appraise-evalhub.js": "19e9698e700ae6d39d6645ba4c192e8604e89a97c083c1dde5b355cf8ea6b0f8",
    "src/evalhub.js": "9b6cf5ceebc0293536cc1459fcc4b60f7c43bc347a10c8e653620f728a23062e",
    "src/verify.js": "b8ad82fe80a13f2ecb4a58b91a6ca19797253f7945acb44aff6785c36aa261c2",
    "package.json": "d3034ec59d59d187ace6d5681817a63aa6876eec15e22724476431d7cc74cf88",
}
MAX_BYTES = 4 * 1024 * 1024
DIVERGENT = {"WRONG_JOB", "INTEGRITY_MISMATCH", "CONTEXT_MISMATCH", "RESULT_MISMATCH", "INVALID_RECORD"}
STATES = DIVERGENT | {"MATCHED_EXPORT", "SELECTED_JOB_MISSING", "RUN_CLOSED_WITHOUT_RESULT", "RUN_NOT_FINAL", "EXPORT_FAILED", "EXPORT_NOT_CONFIRMED", "ARTIFACT_UNAVAILABLE"}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def normalized_time(value):
    if not isinstance(value, str):
        raise ValueError("Use an explicit observation timestamp")
    when = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if when.tzinfo is None:
        raise ValueError("Use an explicit observation timezone")
    return when.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def read_optional(path):
    try:
        with Path(path).open("rb") as source:
            raw = source.read(MAX_BYTES + 1)
    except FileNotFoundError:
        return None
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("Evidence input must be non-empty and no larger than 4 MiB")
    return raw


def checked_receiver(directory):
    directory = Path(directory).resolve()
    verified = {}
    for relative, expected in RECEIVER_FILES.items():
        raw = read_optional(directory / relative)
        if raw is None or sha(raw) != expected:
            raise ValueError("Pinned receiver source mismatch: " + relative)
        verified[relative] = raw
    return verified


def appraise(directory, selected_job_id, records):
    receiver_files = checked_receiver(directory)
    # Snapshot the exact hashed inputs so a file changing after selection cannot
    # cause the appraiser to read a different record from the one exported below.
    with tempfile.TemporaryDirectory(prefix="csoai-evalhub-review-") as temporary:
        directory = Path(temporary) / "receiver"
        for relative, raw in receiver_files.items():
            source = directory / relative
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_bytes(raw)
        inputs = []
        for name in ("job_status", "manifest", "card"):
            path = Path(temporary) / (name + ".json")
            if records[name] is not None:
                path.write_bytes(records[name])
            inputs.append(str(path))
        environment = {k: v for k, v in os.environ.items() if k not in ("NODE_OPTIONS", "NODE_PATH")}
        result = subprocess.run(["node", str(directory / "bin/appraise-evalhub.js"), selected_job_id, *inputs],
                                capture_output=True, timeout=20, check=False, env=environment)
    if result.returncode not in (0, 2) or len(result.stdout) > 65536:
        raise ValueError("Pinned receiver did not return a bounded appraisal")
    outcome = json.loads(result.stdout)
    if result.returncode != (2 if outcome.get("disposition") == "HOLD" else 0):
        raise ValueError("Receiver exit status and disposition disagree")
    return outcome


def build_event(selected_job_id, records, appraisal, observed_at, source_kind="SUPPLIED_FILE_UNAUTHENTICATED"):
    observed_at = normalized_time(observed_at)
    if not isinstance(selected_job_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,199}", selected_job_id):
        raise ValueError("Select a bounded job ID from the submission record")
    if source_kind not in ("SUPPLIED_FILE_UNAUTHENTICATED", "SYNTHETIC_CONTRACT_FIXTURE"):
        raise ValueError("Unsupported source kind")
    if set(records) != {"job_status", "manifest", "card"}:
        raise ValueError("Supply the three native EvalHub record slots")
    for raw in records.values():
        if raw is not None and (not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_BYTES):
            raise ValueError("Invalid retained source bytes")
    if (not isinstance(appraisal, dict) or appraisal.get("schema") != "csoai.evalhub-oci-appraisal/0.1"
            or appraisal.get("jobId") != selected_job_id or appraisal.get("evidenceState") not in STATES):
        raise ValueError("Unsupported or incorrectly bound appraisal")
    matched = appraisal["evidenceState"] == "MATCHED_EXPORT"
    if (appraisal.get("disposition") != ("REVIEW_ONLY" if matched else "HOLD")
            or appraisal.get("releaseAuthority") != "NOT_ESTABLISHED"
            or appraisal.get("runtimeAttestation") != "NOT_EVALUATED"):
        raise ValueError("Appraisal cannot establish release authority or runtime attestation")
    for key, name in (("manifestDigest", "manifest"), ("cardDigest", "card")):
        if appraisal.get(key) is not None and (records[name] is None or appraisal[key] != "sha256:" + sha(records[name])):
            raise ValueError("Appraisal artifact digest conflicts with retained source bytes")
    if matched and (appraisal.get("reportedRunState") not in ("completed", "partially_failed")
                    or appraisal.get("reportedExportState") != "completed"
                    or any(raw is None for raw in records.values())
                    or appraisal.get("manifestDigest") != "sha256:" + sha(records["manifest"])
                    or appraisal.get("cardDigest") != "sha256:" + sha(records["card"])):
        raise ValueError("Matched export is incomplete or has changed bytes")
    model_name = None
    try:
        job = json.loads(records["job_status"])
        name = job.get("model", {}).get("name")
        if isinstance(name, str) and 0 < len(name) <= 200:
            model_name = name
    except (TypeError, ValueError, AttributeError):
        pass
    fields = ("schema", "jobId", "reportedRunState", "reportedExportState", "evidenceState",
              "manifestDigest", "cardDigest", "disposition", "releaseAuthority", "runtimeAttestation")
    outcome = {key: appraisal.get(key) for key in fields}
    state = "PARTIAL" if matched else "DIVERGENT" if appraisal["evidenceState"] in DIVERGENT else "UNCHECKABLE"
    return EVENT.build(
        subject={"kind": "model_run", "locator": "evalhub-job:" + selected_job_id, "declared_by": source_kind},
        claim={"text": "Local appraisal of supplied EvalHub job and OCI export records.", "source_url": None,
               "source_sha256": sha(records["job_status"]) if records["job_status"] is not None else None,
               "read_at": observed_at},
        method={"id": "gspc-evalhub-oci-review", "version": "0.1", "holder": "csoai", "code_sha256": sha(Path(__file__).read_bytes())},
        declared={"selected_job_id": selected_job_id, "source_kind": source_kind,
                  "files": {name: {"sha256": sha(raw), "bytes": len(raw)} if raw is not None else None for name, raw in records.items()}},
        observed={"appraisal": outcome, "reported_model_name": model_name,
                  "receiver_revision": RECEIVER_REVISION, "receiver_source_sha256": RECEIVER_FILES,
                  "human_review": "NOT_ESTABLISHED", "receiver_acceptance": "NOT_ESTABLISHED", "execution_allowed": False},
        state=state, value=None,
        limits=["Supplied local records are unauthenticated; a matching digest does not establish a genuine model execution or source identity.",
                "Run state, OCI export state, measurement quality, human authority and receiver acceptance remain separate.",
                "The exporter reuses the pinned GSPC appraisal; it makes no model-quality score, signature, human decision, network submission or execution grant.",
                "The native panel imports this unsigned event as an unverified review candidate. No canonical authority-to-effect record is created."],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receiver-dir", required=True, help="Pinned gspc-harness/edge-receiver checkout at " + RECEIVER_REVISION)
    parser.add_argument("--job-id", required=True, help="Expected ID retained from job submission")
    parser.add_argument("--job-status", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--card", required=True)
    parser.add_argument("--observed-at", required=True, help="Time the retained bytes were appraised; not a new execution time")
    parser.add_argument("--source-kind", choices=["SUPPLIED_FILE_UNAUTHENTICATED", "SYNTHETIC_CONTRACT_FIXTURE"], default="SUPPLIED_FILE_UNAUTHENTICATED")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    records = {"job_status": read_optional(args.job_status), "manifest": read_optional(args.manifest), "card": read_optional(args.card)}
    outcome = appraise(args.receiver_dir, args.job_id, records)
    event = build_event(args.job_id, records, outcome, args.observed_at, args.source_kind)
    with Path(args.out).open("xb") as target:
        target.write(EVENT.jcs(event) + b"\n")
    print(json.dumps({"event_id": event["event_id"], "state": event["state"], "evidence_state": outcome["evidenceState"],
                      "disposition": "HOLD_FOR_HUMAN_REVIEW", "execution_allowed": False}))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        raise SystemExit("Evaluation review export failed: " + str(error))
