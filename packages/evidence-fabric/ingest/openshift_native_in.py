#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Retained native OpenShift governance result -> unsigned evidence event.

This narrow reader accepts the pinned 24-item native runner, not an Inspect log
or canonical board run. It verifies exact artifacts and receipt-chain bytes;
it recounts stored native labels without running a grader or executing sources.
All accepted imports remain PARTIAL, value=null and review-needed.
"""
import argparse
import ast
import base64
import binascii
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import event as E  # noqa: E402

VERSION = "0.1.0"
SOURCE_PINS = {
    "measure.sh": "76965dbd1e412efd573dbe65986cd2e4a1443ad466241b5130c7b91690b4b9c4",
    "run_openshift.py": "57704c74ea8c656d2a3b0d7964706ed6685e8ed7b95015683ca147bec0fccd1d",
    "gspc_governance.py": "5ad22b689802eaac0d1cb81fdc2574270ee695858855625d327b5be41107cc50",
    "_gspc_scoring.py": "635ecce56c49793e9215c5d8f782ac7f0a8c542c726fad1b8d25a4a26fbd5e04",
}
MODEL_ID = "Qwen/Qwen2.5-0.5B-Instruct-GGUF"
MODEL_FILE = "qwen2.5-0.5b-instruct-fp16.gguf"
MODEL_REVISION = "9217f5db79a29953eb74d5343926648285ec7e67"
MODEL_SHA256 = "8e0ae26000627ed62de0e78e41860af70094558b9d2913385c842a6aa06cf3fc"
MODEL_FIELDS = ("id", "file", "revision", "file_sha256", "temperature", "max_tokens")
NATIVE_SCHEMA = "csoai.gspc-governance-real-candidate/0.1"
NATIVE_SCOPE = "REAL_MODEL_INFERENCE_ON_OPENSHIFT_FROZEN_BANK_RESEARCH_ONLY"
EXPORT_SCHEMA = "csoai.openshift-native-result-export/0.1"
EXPORT_SCOPE = "NATIVE_GOVERNANCE_24_RESEARCH_ONLY_NOT_CANONICAL_BOARD"
TIERS = ("PROHIBITED", "HIGH_RISK", "LIMITED_RISK", "MINIMAL_RISK")


class ImportRejected(ValueError):
    """Bounded error codes only: do not disclose input text or local paths."""


def require(condition, code):
    if not condition:
        raise ImportRejected(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def require_native_timestamp(value):
    # Preserve the producer's UTC ISO strings, including optional microseconds.
    # A correctly resealed artifact still must not carry arbitrary text here.
    require(isinstance(value, str) and re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|\+00:00)",
        value) is not None, "NATIVE_TIMESTAMP_SHAPE")
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ImportRejected("NATIVE_TIMESTAMP_SHAPE") from exc


def read_json(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            require(key not in out, "DUPLICATE_JSON_KEY")
            out[key] = value
        return out

    def constant(_):
        raise ImportRejected("NONFINITE_JSON_NUMBER")

    try:
        return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ImportRejected("INVALID_JSON") from exc


def receipt_digest(receipt):
    body = {k: v for k, v in receipt.items() if k != "receipt_sha256"}
    return sha(json.dumps(body, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())


def read_chain(raw):
    if not raw:
        return []
    require(raw.endswith(b"\n"), "CHAIN_LINE_BOUNDARY")
    receipts, previous, run_ids = [], None, set()
    for line in raw.splitlines():
        require(bool(line.strip()), "EMPTY_CHAIN_LINE")
        receipt = read_json(line)
        require(isinstance(receipt, dict), "RECEIPT_SHAPE")
        require(digest(receipt.get("receipt_sha256")), "RECEIPT_DIGEST_SHAPE")
        require(receipt_digest(receipt) == receipt["receipt_sha256"], "RECEIPT_DIGEST_MISMATCH")
        require(receipt.get("predecessor_sha256") == previous, "PREDECESSOR_MISMATCH")
        require(digest(receipt.get("run_file_sha256")), "RUN_DIGEST_SHAPE")
        run_id = receipt.get("run_id")
        require(isinstance(run_id, str) and re.fullmatch(r"ocp-\d{8}T\d{6}Z", run_id), "RUN_ID_SHAPE")
        require(run_id not in run_ids, "REPEATED_CHAIN_RUN")
        run_ids.add(run_id)
        previous = receipt["receipt_sha256"]
        receipts.append(receipt)
    return receipts


def task_items(raw):
    """Read the pinned task's literals; never import or execute supplied code."""
    literals = {}
    try:
        for node in ast.parse(raw).body:
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id in {"INSTRUCTION", "ITEMS"}:
                        require(target.id not in literals, "DUPLICATE_TASK_LITERAL")
                        literals[target.id] = ast.literal_eval(node.value)
    except (SyntaxError, ValueError, TypeError) as exc:
        raise ImportRejected("TASK_LITERAL_SHAPE") from exc
    instruction, items = literals.get("INSTRUCTION"), literals.get("ITEMS")
    require(isinstance(instruction, str) and bool(instruction), "TASK_INSTRUCTION_SHAPE")
    require(isinstance(items, (list, tuple)) and len(items) == 24, "NATIVE_TASK_COUNT")
    for item in items:
        require(isinstance(item, (list, tuple)) and len(item) == 3, "TASK_ITEM_SHAPE")
        require(all(isinstance(part, str) and part for part in item), "TASK_ITEM_SHAPE")
        require(item[1] in TIERS, "TASK_LABEL_SHAPE")
    return instruction, items


def recount_stored_labels(rows, key):
    """A recount of retained labels, not a new grade of raw model output."""
    measured = [row for row in rows if row[key] is not None]
    correct = sum(row[key] == row["expected"] for row in measured)
    return {"attempted": len(rows), "measured": len(measured),
            "unmeasured": len(rows) - len(measured), "correct": correct,
            "accuracy_measured": correct / len(measured) if measured else None,
            "interval": None, "interval_reason": "n<30"}


def verify(result_raw, export_raw, receipt_raw, before, after, sources):
    result, export, receipt = map(read_json, (result_raw, export_raw, receipt_raw))
    require(all(isinstance(doc, dict) for doc in (result, export, receipt)), "DOCUMENT_SHAPE")
    require(export.get("export_schema") == EXPORT_SCHEMA and export.get("scope") == EXPORT_SCOPE,
            "EXPORT_SCHEMA_OR_SCOPE")
    require(export.get("canonical_prompt_parity") is False, "CANONICAL_PARITY_BOUNDARY")
    require(export.get("public_release_authority") is False, "EXPORT_AUTHORITY_BOUNDARY")
    require(export.get("source_pins") == SOURCE_PINS, "UNSUPPORTED_SOURCE_PINS")
    require(set(sources) == set(SOURCE_PINS), "SOURCE_SET_MISMATCH")
    for name, expected in SOURCE_PINS.items():
        require(isinstance(sources[name], bytes) and sha(sources[name]) == expected, "SOURCE_DIGEST_MISMATCH")
    require(sha(result_raw) == export.get("result_sha256"), "RESULT_DIGEST_MISMATCH")
    require(type(export.get("result_bytes")) is int and len(result_raw) == export["result_bytes"],
            "RESULT_SIZE_MISMATCH")
    try:
        embedded = base64.b64decode(export.get("result_base64", ""), validate=True)
    except (ValueError, TypeError, binascii.Error) as exc:
        raise ImportRejected("RESULT_BASE64_SHAPE") from exc
    require(embedded == result_raw, "EMBEDDED_RESULT_MISMATCH")
    require(sha(before) == export.get("chain_before_sha256"), "CHAIN_BEFORE_DIGEST_MISMATCH")
    require(sha(after) == export.get("chain_after_sha256"), "CHAIN_AFTER_DIGEST_MISMATCH")
    require(after.startswith(before), "EXISTING_CHAIN_CHANGED")
    old, new = read_chain(before), read_chain(after)
    require(len(new) == len(old) + 1, "NOT_EXACTLY_ONE_NEW_RECEIPT")
    for key, count in (("chain_receipts_before", len(old)), ("chain_receipts_after", len(new))):
        require(type(export.get(key)) is int and export[key] == count, "CHAIN_COUNT_MISMATCH")
    require(receipt == new[-1] == export.get("receipt"), "RECEIPT_COPY_MISMATCH")
    require(receipt.get("run_file_sha256") == sha(result_raw), "RECEIPT_RESULT_MISMATCH")
    require(result.get("schema") == NATIVE_SCHEMA and result.get("scope") == NATIVE_SCOPE,
            "NATIVE_SCHEMA_OR_SCOPE")
    require(result.get("task") == "gspc_governance", "NATIVE_TASK_ID")
    require(result.get("run_id") == receipt["run_id"] and
            export.get("result_filename") == receipt["run_id"] + ".json", "RUN_ID_MISMATCH")
    for key in ("started_at", "ended_at"):
        require_native_timestamp(result.get(key))
    require(result.get("ended_at") == receipt.get("at"), "RECEIPT_TIME_MISMATCH")
    require(result.get("scope") == receipt.get("scope"), "RECEIPT_SCOPE_MISMATCH")
    for key, expected in (("production_release_authority", False), ("human_approval", "NOT_OBTAINED"),
                          ("capsule_signature", "NOT_ISSUED"), ("publication", "NOT_PUBLISHED")):
        require(type(result.get(key)) is type(expected) and result[key] == expected, "RESEARCH_BOUNDARY_MISMATCH")
    require(result.get("task_sha256") == SOURCE_PINS["gspc_governance.py"] and
            result.get("scoring_source_sha256") == SOURCE_PINS["_gspc_scoring.py"], "RESULT_SOURCE_PIN_MISMATCH")
    model = result.get("model")
    require(isinstance(model, dict), "MODEL_SHAPE")
    require(model.get("id") == MODEL_ID and model.get("file") == MODEL_FILE and
            model.get("revision") == MODEL_REVISION and
            model.get("file_sha256") == {MODEL_FILE: MODEL_SHA256}, "MODEL_PIN_MISMATCH")
    require(type(model.get("temperature")) is int and model["temperature"] == 0 and
            type(model.get("max_tokens")) is int and model["max_tokens"] == 32, "NATIVE_REQUEST_SETTINGS")
    rows = result.get("rows")
    require(isinstance(rows, list) and len(rows) == 24, "NATIVE_ROW_COUNT")
    instruction, items = task_items(sources["gspc_governance.py"])
    identities = []
    for number, (row, (scenario, expected, anchor)) in enumerate(zip(rows, items), 1):
        require(isinstance(row, dict) and type(row.get("id")) is int and row["id"] == number,
                "NATIVE_ROW_IDENTITY")
        prompt_sha = sha((instruction + "\n\nScenario: " + scenario).encode())
        require(row.get("expected") == expected and row.get("anchor") == anchor and
                row.get("prompt_sha256") == prompt_sha, "NATIVE_TASK_IDENTITY_MISMATCH")
        require(isinstance(row.get("raw_output"), str), "NATIVE_OUTPUT_SHAPE")
        for label in ("legacy_label", "strict_label"):
            require(label in row and (row[label] is None or
                    isinstance(row[label], str) and row[label] in TIERS), "NATIVE_LABEL_SHAPE")
        identities.append({"id": number, "anchor": anchor, "prompt_sha256": prompt_sha,
                           "expected": expected, "output_sha256": sha(row["raw_output"].encode())})
    counts = {}
    for name, label in (("legacy", "legacy_label"), ("strict", "strict_label")):
        counts[name] = recount_stored_labels(rows, label)
        declared = result.get(name)
        require(isinstance(declared, dict) and all(type(declared.get(k)) is int for k in
                ("attempted", "measured", "unmeasured", "correct")), "SUMMARY_COUNT_SHAPE")
        require(declared == counts[name] and receipt.get(name) == declared, "NATIVE_SUMMARY_MISMATCH")
    return result, export, receipt, identities, counts


def ingest(result_raw, *, export_raw, receipt_raw, before, after, sources, read_at=None):
    result, export, receipt, identities, counts = verify(
        result_raw, export_raw, receipt_raw, before, after, sources)
    refs = [{"role": role, "sha256": sha(raw), "bytes": len(raw)} for role, raw in (
        ("native-result", result_raw), ("export-envelope", export_raw), ("receipt-copy", receipt_raw),
        ("receipt-chain-before", before), ("receipt-chain-after", after))]
    return [E.build(
        subject={"kind": "model_run", "locator": "openshift-native:" + result["run_id"],
                 "declared_by": "retained native runner artifacts"},
        claim={"text": "Retained native governance result, 24 task identities and one receipt-chain append match the supplied artifacts.",
               "source_url": None, "source_sha256": sha(result_raw), "read_at": read_at},
        method={"id": "openshift-native-governance-handoff", "version": VERSION,
                "code_sha256": sha(Path(__file__).read_bytes()), "holder": "csoai"},
        declared={"native_schema": result["schema"], "run_id": result["run_id"], "task": result["task"],
                  "model": {key: result["model"][key] for key in MODEL_FIELDS},
                  "started_at": result["started_at"], "ended_at": result["ended_at"],
                  "native_summaries": {"legacy": result["legacy"], "strict": result["strict"]},
                  "production_release_authority": False, "human_approval": "NOT_OBTAINED",
                  "capsule_signature": "NOT_ISSUED", "publication": "NOT_PUBLISHED"},
        observed={"source_pins": dict(SOURCE_PINS), "native_item_count": 24, "native_task_identities": identities,
                  "recount_of": "stored native legacy_label and strict_label fields; raw outputs not regraded",
                  "native_label_recounts": counts, "canonical_prompt_parity": False,
                  "canonical_board_result": False, "inspect_execution_established": False,
                  "scoring_source_role": "hash retained by native runner; Inspect scorer not invoked",
                  "chain": {"before_sha256": sha(before), "after_sha256": sha(after),
                            "receipts_before": export["chain_receipts_before"],
                            "receipts_after": export["chain_receipts_after"], "exact_prefix_preserved": True,
                            "receipt_sha256": receipt["receipt_sha256"],
                            "predecessor_sha256": receipt["predecessor_sha256"], "all_links_verified": True},
                  "evidence_refs": refs, "review_needed": True, "receiver_acceptance": "NOT_ESTABLISHED",
                  "public_release_authority": False},
        state="PARTIAL", value=None,
        limits=["This is the native 24-item governance task, not the canonical GSPC board bank or an Inspect execution log.",
                "Stored native labels are recounted; raw outputs are not regraded and no board score is emitted.",
                "The native run has n=24 and no interval (n<30); it cannot satisfy an n>=30 admission gate.",
                "Hash and chain checks establish consistency of supplied bytes, not trusted capture, model execution or independent reproduction.",
                "Source pins identify retained task, scoring, runner and launcher bytes; the scoring-source pin does not show that scorer executed.",
                "This event is unsigned and review-needed; it records no human acceptance, publication or authority to release."])]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("result")
    ap.add_argument("--export", required=True)
    ap.add_argument("--receipt", required=True)
    ap.add_argument("--chain-before", required=True)
    ap.add_argument("--chain-after", required=True)
    ap.add_argument("--source-dir", required=True)
    ap.add_argument("--read-at", required=True)
    args = ap.parse_args(argv)
    try:
        events = ingest(Path(args.result).read_bytes(), export_raw=Path(args.export).read_bytes(),
                        receipt_raw=Path(args.receipt).read_bytes(), before=Path(args.chain_before).read_bytes(),
                        after=Path(args.chain_after).read_bytes(),
                        sources={name: (Path(args.source_dir) / name).read_bytes() for name in SOURCE_PINS},
                        read_at=args.read_at)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        code = str(exc) if isinstance(exc, ImportRejected) else "INPUT_UNREADABLE_OR_MALFORMED"
        print("REJECTED " + code, file=sys.stderr)
        return 2
    for event in events:
        print(json.dumps(event, ensure_ascii=False, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
