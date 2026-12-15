#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Pinned canonical OpenShift CPU artifacts -> one private, held evidence event.

Offline only. This reader rechecks retained bytes with the pinned canonical
prompt/label functions; it never calls a model, admits a mill card or signs.
"""
import argparse
import base64
import binascii
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile
import types

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import event as E  # noqa: E402

VERSION = "0.2.0"
RESULT_SCHEMA = "csoai.gspc-run-bench-result/0.1"
SOURCE_COMMIT = "c8ae8e49d8698eff5f54850baa4fee21f9a25303"
CORE_PINS = {
    "harness/bench/run_bench.py": "4c8b06abb86cf6d8b579c64e411fdc40cc1a3d7ad06bcb38cbaa329392dc9834",
    "harness/bench/completion_request.py": "789ca63a6b25aefdbcc99af8d55218251431569858e4ac9efe7a542fedb8b9d5",
    "harness/bench/execution_context.py": "02e1d5323f593a7d43c7dd57040604b3b0832b58b8716f1eb2e14b52a44eaf33",
    "harness/gspc-top100/mill_hub_queue.py": "0105b94fe84d7d31a20884d1a62135165dfc3e9ae1c528338acda0860f3b7ac8",
}
GRADER = "harness/gspc-top100/mill_hub_queue.py"
BANK_SHA256 = "9c9de457cdded0d8e176067d684b3dab0074cc0a8d14e497c7c0b6f7aa3b61b5"
BANK_REVISION = "ba036c3c88d1d1fcc69ebe0f832b95dfab9b4557"
MODEL_ID = "Qwen/Qwen2.5-0.5B-Instruct-GGUF"
MODEL_REVISION = "9217f5db79a29953eb74d5343926648285ec7e67"
MODEL = MODEL_ID + "@" + MODEL_REVISION
MODEL_FILE = "qwen2.5-0.5b-instruct-fp16.gguf"
MODEL_SHA256 = "8e0ae26000627ed62de0e78e41860af70094558b9d2913385c842a6aa06cf3fc"
BOARD_SHA256 = "e0c13117ddf9e799261e505fc4ad465c1d014fc826abf0281e60f5a5bd0a7c31"
CORRECTION = "C-2026-1120-02"
MEANING = "agreement with frozen bank labels only"
QUOTE = "its scores show agreement with this bank's labels only."
REGULATORY = {"state": "HARNESS_UNAVAILABLE", "claim_state": "REVIEW_REQUIRED",
              "worldwide_coverage": "UNESTABLISHED"}
SCOPE = "ONE_MODEL_CANONICAL_GOVERNANCE_FULL_237_RESEARCH_ONLY"
WRITE_SCOPE = "canonical-governance receipt subdirectory only"
RUN_ID = re.compile(r"canonical-governance-[0-9]{8}T[0-9]{12}Z-[0-9a-f]{8}")
# Two reviewed producer versions, not caller-supplied replacements. Changing a
# source, bank, model or wrapper requires another code review, never a CLI override.
SOURCE_PROFILES = {
    "f29246e2dded7b2871c9d77c24fea9cacc9f52a8e89342158c9390dc1e3127b6": {
        "qualification": "retrospective",
        "pins": {**CORE_PINS, "items.jsonl": BANK_SHA256,
                 "execution-context.json": "58f3456b421beaf7de499c7aaede7d95f445907737f3a7e586aafcfc5bd40c9c",
                 "execution-manifest.json": "d729b2e3c107ce882f5af2de2c4bbe76d1991c87289808dde82948ba3c4ca716",
                 "retain_canonical.py": "8e77233164b391a91e37ee162c2c15566aaf1dad472ec53b4d2ed5621cba9bff"}},
    "3a63106bafa65b72d2e65a53fd70c683e94d72ccdfa7167e64f1844f565e3066": {
        "qualification": "inline",
        "pins": {**CORE_PINS, "items.jsonl": BANK_SHA256,
                 "execution-context.json": "fcee9a710b5e1aa5cfa5fd1d163b82725ff90b0ca5fc6404ed43dac1e911e5ad",
                 "execution-manifest.json": "fd9d63cd7c1008feb23f4df435680be286be1e8d4dd180bf774819272a864de5",
                 "retain_canonical.py": "0720c620f1bef22bd298094aa0381977094e645cd634c9f7760ebe6cc589f938",
                 "bank-qualification.json": "5d2f98ba3709d37efa0dac6a0bd94d5c2936049901f8c184f894a217ab7e5c4a"}},
}
TIMED_SOURCE_COMMIT = "b5ab4e5370409e59c81f283b4358a62920bec1dd"
ITEM_TIMING_METHOD = {
    "method": "client-call-perf-counter-ns/1",
    "unit": "millisecond",
    "rounding": "floor",
    "scope": "The ask() invocation, including request construction, endpoint I/O and response decoding. Excludes bank loading, prompt construction, between-call sleep, grading and service startup.",
    "request_outcomes": {
        "returned": "ask() returned; the answer may still be empty or unparsed",
        "error": "ask() raised a handled request or response error"
    },
    "does_not_establish": "Server compute time, a latency breakdown, physical execution identity, benchmark validity or public result admission."
}
ITEM_TIMING_BUDGET_MS = 225_000
# This additional producer enables prospective timing. The two historical
# profiles above retain their original source pins and unknown timings.
SOURCE_PROFILES["335ae8956a3cbb0bccafd0cbd411e7453478ee34c1fde263f73b99974f5495e5"] = {
    "qualification": "inline",
    "source_commit": "b5ab4e5370409e59c81f283b4358a62920bec1dd",
    "item_timing": "client-call-perf-counter-ns/1",
    "pins": {
        "harness/bench/run_bench.py": "72da9e5834c691f983cd91f4f1154f52b7463d963e803d4c4aaf0f0e3e00c4c6",
        "harness/bench/completion_request.py": "789ca63a6b25aefdbcc99af8d55218251431569858e4ac9efe7a542fedb8b9d5",
        "harness/bench/execution_context.py": "02e1d5323f593a7d43c7dd57040604b3b0832b58b8716f1eb2e14b52a44eaf33",
        "harness/gspc-top100/mill_hub_queue.py": "0105b94fe84d7d31a20884d1a62135165dfc3e9ae1c528338acda0860f3b7ac8",
        "items.jsonl": "9c9de457cdded0d8e176067d684b3dab0074cc0a8d14e497c7c0b6f7aa3b61b5",
        "execution-context.json": "ff5faeba63f53cad140aa5828e6bf7671fd1a47013a8b1fe994040a50ed9052d",
        "execution-manifest.json": "4d27209d15b0aa7184f81cbeaeb8b52793e6a585a2b6e8291625d9886667f6b5",
        "retain_canonical.py": "0720c620f1bef22bd298094aa0381977094e645cd634c9f7760ebe6cc589f938",
        "bank-qualification.json": "5d2f98ba3709d37efa0dac6a0bd94d5c2936049901f8c184f894a217ab7e5c4a"
    }
}

RUNTIME_KEYS = set("ended_at export_kind model_mount_read_only model_revision_declared model_sha256_observed "
                   "new_weights_downloaded production_release_authority published pvc_read_only regulatory_state "
                   "result_bytes result_filename result_sha256 run_ended_at run_started_at runner_arguments "
                   "runner_exit_code runner_stderr scope served_ids server_arguments server_version signed "
                   "source_commit source_pins started_at wrapper_sha256 write_scope".split())
RESULT_KEYS = set("schema regulatory_at_measurement what_this_is what_this_does_not_establish axis bank_repo "
                  "bank_url bank_source bank_sha256 model execution_context execution_context_sha256 "
                  "execution_context_note generation_parameters_source grader grader_source grader_source_sha256 "
                  "prompt_builder items_total bank_items_total evaluation_scope items_graded items_unparsed hits "
                  "accuracy accuracy_over_all_items wilson95_over_all_items wilson95 label_vocabulary "
                  "label_vocabulary_source unparsed_rule generated_utc rows".split())
RECEIPT_KEYS = set("at bank_items_total bank_sha256 evaluation_scope grader_source_sha256 hits items_graded "
                   "items_total items_unparsed kind model model_sha256_observed predecessor_sha256 "
                   "production_release_authority receipt_sha256 regulatory_state run_file run_file_sha256 "
                   "run_id runtime_file runtime_file_sha256 signature".split())
QUALIFIED_RECEIPT_KEYS = set("bank_correction_id quotation_state score_meaning runtime_validation_only "
                             "model_ranking_claim legal_capability_claim bank_qualification".split())
QUALIFICATION_KEYS = set("bank_repo bank_sha256 bank_correction_id quotation_state score_meaning "
                         "runtime_validation_only model_ranking_claim legal_capability_claim ai_act_application_claim "
                         "board_source_url board_source_sha256 board_observed_date board_observed_time_utc "
                         "board_time_precision quotation_policy_as_of quotation_source_pointer claim_source_pointer "
                         "source_claim_quote source_limitation_summary".split())


class ImportRejected(ValueError):
    """Only bounded codes leave the reader, never supplied text or file paths."""


def require(condition, code):
    if not condition:
        raise ImportRejected(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def same(left, right):
    return canonical(left) == canonical(right)


def keys(value, expected, code):
    require(isinstance(value, dict) and set(value) == expected, code)


def digest(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def utc(value):
    require(isinstance(value, str) and re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|\+00:00)", value),
        "TIMESTAMP_SHAPE")
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ImportRejected("TIMESTAMP_SHAPE") from exc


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
    return sha(canonical({k: v for k, v in receipt.items() if k != "receipt_sha256"}))


def hold(qualification):
    keys(qualification, QUALIFICATION_KEYS, "QUALIFICATION_FIELDS")
    expected = {"bank_repo": "csoai/gspc-gov", "bank_sha256": BANK_SHA256,
                "bank_correction_id": CORRECTION, "quotation_state": "HOLD", "score_meaning": MEANING,
                "runtime_validation_only": True, "model_ranking_claim": False,
                "legal_capability_claim": False, "ai_act_application_claim": False,
                "board_source_url": "https://councilof.ai/api/gspc", "board_source_sha256": BOARD_SHA256,
                "board_observed_date": "2026-12-15", "board_observed_time_utc": "03:38",
                "board_time_precision": "minute", "quotation_policy_as_of": "2026-11-22",
                "quotation_source_pointer": "daily_report_quotation.held_axes.governance",
                "claim_source_pointer": "axes[axis=governance].limit", "source_claim_quote": QUOTE}
    require(same({k: qualification[k] for k in expected}, expected), "QUALIFICATION_UPGRADE_OR_MISMATCH")
    # This free-text source summary remains private and is never projected.
    require(isinstance(qualification["source_limitation_summary"], str), "QUALIFICATION_SUMMARY_SHAPE")
    return expected


def read_chain(raw):
    require(len(raw) <= 16 * 1024 * 1024 and (not raw or raw.endswith(b"\n")), "CHAIN_LINE_BOUNDARY")
    receipts, ids, previous = [], set(), None
    for line in raw.splitlines():
        receipt = read_json(line)
        qualified = isinstance(receipt, dict) and "bank_qualification" in receipt
        keys(receipt, RECEIPT_KEYS | (QUALIFIED_RECEIPT_KEYS if qualified else set()), "RECEIPT_FIELDS")
        require(canonical(receipt) == line, "NONCANONICAL_RECEIPT_BYTES")
        run_id = receipt["run_id"]
        require(isinstance(run_id, str) and RUN_ID.fullmatch(run_id) and run_id not in ids, "CHAIN_RUN_ID")
        require(receipt["run_file"] == run_id + ".result.json" and
                receipt["runtime_file"] == run_id + ".runtime.json", "RECEIPT_FILE_IDENTITY")
        require(all(digest(receipt[k]) for k in ("run_file_sha256", "runtime_file_sha256", "receipt_sha256")),
                "RECEIPT_DIGEST_SHAPE")
        require(receipt_digest(receipt) == receipt["receipt_sha256"], "RECEIPT_DIGEST_MISMATCH")
        require(receipt["predecessor_sha256"] == previous, "PREDECESSOR_MISMATCH")
        require(receipt["kind"] == "canonical-governance-run-receipt" and
                receipt["production_release_authority"] is False and receipt["signature"] is None,
                "RECEIPT_AUTHORITY_BOUNDARY")
        utc(receipt["at"])
        if qualified:
            hold(receipt["bank_qualification"])
            for k in QUALIFIED_RECEIPT_KEYS - {"bank_qualification"}:
                require(same(receipt[k], receipt["bank_qualification"][k]), "RECEIPT_QUALIFICATION_MISMATCH")
        ids.add(run_id)
        previous = receipt["receipt_sha256"]
        receipts.append(receipt)
    return receipts


def verify_qualification(raw, board_raw, result_raw, runtime, receipt, profile):
    require(sha(board_raw) == BOARD_SHA256, "BOARD_SOURCE_DIGEST_MISMATCH")
    board = read_json(board_raw)
    require(board["daily_report_quotation"]["held_axes"].get("governance") == CORRECTION and
            board["daily_report_quotation"]["policy_as_of"] == "2026-11-22", "BOARD_HOLD_MISMATCH")
    axes = [a for a in board["axes"] if a.get("axis") == "governance"]
    require(len(axes) == 1 and QUOTE in axes[0].get("limit", ""), "BOARD_LIMIT_MISMATCH")
    doc = read_json(raw)
    if profile["qualification"] == "retrospective":
        keys(doc, {"kind", "recorded_at", "qualification", "bound_results", "raw_result_bytes_unchanged", "authority"},
             "QUALIFICATION_RECEIPT_FIELDS")
        require(doc["kind"] == "retrospective-bank-qualification" and doc["raw_result_bytes_unchanged"] is True,
                "QUALIFICATION_RECEIPT_BOUNDARY")
        utc(doc["recorded_at"])
        require(isinstance(doc["bound_results"], list), "QUALIFICATION_BOUND_RESULTS")
        matches = []
        for bound in doc["bound_results"]:
            keys(bound, {"path", "sha256", "bytes", "items_total", "evaluation_scope"}, "QUALIFICATION_BOUND_FIELDS")
            require(digest(bound["sha256"]) and type(bound["bytes"]) is int and bound["bytes"] > 0 and
                    type(bound["items_total"]) is int, "QUALIFICATION_BOUND_SHAPE")
            if bound["sha256"] == sha(result_raw):
                matches.append(bound)
        require(len(matches) == 1 and matches[0]["bytes"] == len(result_raw) and
                matches[0]["items_total"] == 237 and matches[0]["evaluation_scope"] == "full-bank",
                "QUALIFICATION_RESULT_NOT_BOUND")
        qualification = doc["qualification"]
        require("bank_qualification" not in runtime and "bank_qualification" not in receipt,
                "PRODUCER_QUALIFICATION_PROFILE")
    else:
        qualification = doc
        require(sha(raw) == profile["pins"]["bank-qualification.json"], "QUALIFICATION_SOURCE_DIGEST_MISMATCH")
        require(same(runtime.get("bank_qualification"), doc) and same(receipt.get("bank_qualification"), doc),
                "INLINE_QUALIFICATION_MISMATCH")
    return hold(qualification)


def verify_sources(runtime, sources):
    wrapper = runtime.get("wrapper_sha256")
    require(isinstance(wrapper, str) and wrapper in SOURCE_PROFILES, "UNSUPPORTED_PRODUCER")
    profile = SOURCE_PROFILES[wrapper]
    pins = profile["pins"]
    require(same(runtime.get("source_pins"), pins) and runtime.get("source_commit") == profile.get("source_commit", SOURCE_COMMIT),
            "UNSUPPORTED_SOURCE_PINS")
    require(set(sources) == set(pins) | {"canonical_cpu_wrapper.py", "pinned-files.json"}, "SOURCE_SET_MISMATCH")
    for name, expected in {**pins, "canonical_cpu_wrapper.py": wrapper}.items():
        require(isinstance(sources[name], bytes) and sha(sources[name]) == expected, "SOURCE_DIGEST_MISMATCH")
    require(same(read_json(sources["pinned-files.json"]), pins), "PIN_MANIFEST_MISMATCH")
    return profile


def verify_rows(result, sources, *, timed=False):
    # Only the full allowlisted source bytes reach exec. No path is imported,
    # supplied code is not trusted by its self-declared hash, and __main__ never runs.
    module = types.ModuleType("_pinned_canonical_mill")
    module.__file__ = GRADER
    exec(compile(sources[GRADER], GRADER, "exec"), module.__dict__)
    with tempfile.TemporaryDirectory(prefix="canonical-bank-check-") as tmp:
        bank = Path(tmp) / "items.jsonl"
        bank.write_bytes(sources["items.jsonl"])
        items = module.load_bank(bank)
    require(len(items) == 237, "BANK_ITEM_COUNT")
    labels = sorted({label.strip().upper() for _, label in items if label.strip()})
    require(result["label_vocabulary"] == labels, "LABEL_VOCABULARY_MISMATCH")
    rows = result["rows"]
    require(isinstance(rows, list) and len(rows) == 237, "RESULT_ITEM_COUNT")
    identities, hits, unparsed = [], 0, 0
    row_keys = {"index", "expected", "observed", "ok", "unparsed", "answer", "answer_sha256", "answer_missing", "prompt_sha256"}
    if timed:
        row_keys |= {"elapsed_ms", "request_outcome"}
    total_elapsed_ms = 0
    for index, (row, (item, expected)) in enumerate(zip(rows, items)):
        keys(row, row_keys, "ROW_FIELDS")
        require(type(row["index"]) is int and row["index"] == index, "ROW_INDEX")
        prompt_sha = sha(module.axis_prompt("governance", item, labels).encode())
        require(row["expected"] == expected.strip().upper() and row["prompt_sha256"] == prompt_sha,
                "BANK_TASK_IDENTITY_MISMATCH")
        require(isinstance(row["answer"], str) and row["answer_missing"] is False, "ANSWER_SHAPE")
        require(sha(row["answer"].encode()) == row["answer_sha256"], "ANSWER_DIGEST_MISMATCH")
        observed = module.read_label(row["answer"], labels)
        ok = observed == expected.strip().upper() if observed is not None else None
        require(same(row["observed"], observed) and same(row["ok"], ok) and
                same(row["unparsed"], observed is None), "CANONICAL_LABEL_MISMATCH")
        if timed:
            elapsed_ms, outcome = row["elapsed_ms"], row["request_outcome"]
            require(type(elapsed_ms) is int and 0 <= elapsed_ms <= ITEM_TIMING_BUDGET_MS,
                    "ITEM_TIMING_SHAPE")
            require(isinstance(outcome, str) and outcome in {"returned", "error"}, "REQUEST_OUTCOME_SHAPE")
            require(outcome != "error" or (row["answer"] == "" and row["unparsed"] is True),
                    "REQUEST_ERROR_ANSWER_MISMATCH")
            total_elapsed_ms += elapsed_ms
        hits += ok is True
        unparsed += observed is None
        identities.append({"index": index, "prompt_sha256": prompt_sha, "answer_sha256": row["answer_sha256"]})
    if timed:
        require(total_elapsed_ms <= ITEM_TIMING_BUDGET_MS, "ITEM_TIMING_BUDGET_EXCEEDED")
    counts = {"items_total": 237, "bank_items_total": 237, "items_graded": 237 - unparsed,
              "items_unparsed": unparsed, "hits": hits}
    require(all(type(result[k]) is int and result[k] == v for k, v in counts.items()), "RESULT_COUNT_MISMATCH")
    expected_accuracy = round(hits / counts["items_graded"], 4) if counts["items_graded"] else None
    require(same(result["accuracy"], expected_accuracy) and
            same(result["accuracy_over_all_items"], round(hits / 237, 4)), "RESULT_ACCURACY_MISMATCH")
    return identities, counts


def verify(result_raw, *, runtime_raw, export_raw, before, after, qualification_raw, board_raw, sources, read_at):
    utc(read_at)
    result, runtime, export = map(read_json, (result_raw, runtime_raw, export_raw))
    require(isinstance(runtime, dict), "RUNTIME_SHAPE")
    profile = verify_sources(runtime, sources)
    extra = {"bank_qualification"} if profile["qualification"] == "inline" else set()
    timed = profile.get("item_timing") == ITEM_TIMING_METHOD["method"]
    keys(result, RESULT_KEYS | ({"item_timing"} if timed else set()), "RESULT_FIELDS")
    if timed:
        require(same(result["item_timing"], ITEM_TIMING_METHOD), "ITEM_TIMING_METHOD_MISMATCH")
    keys(runtime, RUNTIME_KEYS | extra, "RUNTIME_FIELDS")
    keys(export, (RUNTIME_KEYS - {"write_scope"}) | extra | {"result_base64", "retention"}, "EXPORT_FIELDS")
    expected_runtime = {k: v for k, v in export.items() if k not in {"result_base64", "retention"}}
    expected_runtime["write_scope"] = WRITE_SCOPE
    require(same(runtime, expected_runtime), "RUNTIME_EXPORT_MISMATCH")
    require(runtime["export_kind"] == "retained-canonical-cpu-run" and runtime["scope"] == SCOPE,
            "RUNTIME_SCOPE")
    for field, expected in (("production_release_authority", False), ("signed", False), ("published", False),
                            ("new_weights_downloaded", False), ("pvc_read_only", False), ("model_mount_read_only", True)):
        require(runtime[field] is expected, "RUNTIME_AUTHORITY_BOUNDARY")
    require(runtime["result_sha256"] == sha(result_raw), "RESULT_DIGEST_MISMATCH")
    require(type(runtime["result_bytes"]) is int and runtime["result_bytes"] == len(result_raw) and
            runtime["result_filename"] == "canonical-result.json", "RESULT_FILE_MISMATCH")
    try:
        embedded = base64.b64decode(export["result_base64"], validate=True)
    except (TypeError, ValueError, binascii.Error) as exc:
        raise ImportRejected("RESULT_BASE64_SHAPE") from exc
    require(embedded == result_raw, "EMBEDDED_RESULT_MISMATCH")
    retention = export["retention"]
    keys(retention, {"receipt", "chain_before_sha256", "chain_after_sha256", "receipts_before", "receipts_after",
                     "pvc_available_bytes_after", "exact_prefix_preserved"}, "RETENTION_FIELDS")
    require(sha(before) == retention["chain_before_sha256"] and sha(after) == retention["chain_after_sha256"],
            "CHAIN_DIGEST_MISMATCH")
    require(after.startswith(before), "EXISTING_CHAIN_CHANGED")
    old, new = read_chain(before), read_chain(after)
    require(len(new) == len(old) + 1, "NOT_EXACTLY_ONE_NEW_RECEIPT")
    require(type(retention["receipts_before"]) is int and retention["receipts_before"] == len(old) and
            type(retention["receipts_after"]) is int and retention["receipts_after"] == len(new) and
            retention["exact_prefix_preserved"] is True, "CHAIN_COUNT_OR_PREFIX_MISMATCH")
    receipt = new[-1]
    require(same(receipt, retention["receipt"]), "RECEIPT_COPY_MISMATCH")
    require(receipt["run_file_sha256"] == sha(result_raw) and receipt["runtime_file_sha256"] == sha(runtime_raw),
            "RECEIPT_ARTIFACT_MISMATCH")
    qualification = verify_qualification(qualification_raw, board_raw, result_raw, runtime, receipt, profile)
    require(result["schema"] == RESULT_SCHEMA and result["axis"] == "governance" and
            result["bank_repo"] == "gspc-gov" and result["bank_sha256"] == BANK_SHA256 and
            result["bank_url"] is None and result["bank_source"] == "local_file" and
            result["evaluation_scope"] == "full-bank", "RESULT_BANK_OR_SCOPE")
    require(result["model"] == MODEL and runtime["model_revision_declared"] == MODEL_REVISION and
            runtime["model_sha256_observed"] == MODEL_SHA256 and runtime["served_ids"] == [MODEL], "MODEL_PIN_MISMATCH")
    require(result["grader_source_sha256"] == CORE_PINS[GRADER] and
            result["grader"] == "gspc-top100.mill_hub_queue.read_label" and
            result["generation_parameters_source"] == "runner_parameters", "GRADER_IDENTITY_MISMATCH")
    require(same(result["regulatory_at_measurement"], REGULATORY) and
            runtime["regulatory_state"] == "HARNESS_UNAVAILABLE", "REGULATORY_UPGRADE")
    context = read_json(sources["execution-context.json"])
    context["generation"] = {"temperature": 0.0, "max_tokens": 32}
    require(same(result["execution_context"], context) and
            result["execution_context_sha256"] == sha(canonical(context)), "EXECUTION_CONTEXT_MISMATCH")
    manifest = read_json(sources["execution-manifest.json"])
    require(manifest["bank"]["revision"] == BANK_REVISION and manifest["bank"]["sha256"] == BANK_SHA256 and
            manifest["model"]["sha256"] == MODEL_SHA256, "MANIFEST_IDENTITY_MISMATCH")
    expected_runner = ["/usr/bin/python3", "-B", "/work/harness/bench/run_bench.py", "--axis", "governance",
                       "--model", MODEL, "--base-url", "http://127.0.0.1:8080/v1", "--bank-path", "/work/items.jsonl",
                       "--bank-sha256", BANK_SHA256, "--temperature", "0", "--max-tokens", "32", "--timeout", "6",
                       "--execution-context", "/work/execution-context.json", "--out", "/tmp/canonical-result.json"]
    if timed:
        expected_runner.append("--record-item-timing")
        require(manifest.get("source_commit") == profile["source_commit"], "MANIFEST_SOURCE_COMMIT_MISMATCH")
    expected_server = ["llama-server", "--model", "/data/models/" + MODEL_FILE, "--alias", MODEL,
                       "--host", "127.0.0.1", "--port", "8080", "--ctx-size", "2048", "--threads", "2",
                       "--seed", "0", "--n-gpu-layers", "0"]
    require(runtime["runner_arguments"] == expected_runner and runtime["server_arguments"] == expected_server,
            "RUNTIME_ARGUMENTS_MISMATCH")
    stamps = [utc(runtime[k]) for k in ("started_at", "run_started_at", "run_ended_at", "ended_at")]
    require(stamps == sorted(stamps) and stamps[-1] <= utc(receipt["at"]) <= utc(read_at), "TIMESTAMP_ORDER")
    utc(result["generated_utc"])
    identities, counts = verify_rows(result, sources, timed=timed)
    require(type(runtime["runner_exit_code"]) is int and
            runtime["runner_exit_code"] == (3 if counts["items_unparsed"] else 0), "RUNNER_EXIT_MISMATCH")
    for key, value in {**counts, "bank_sha256": BANK_SHA256, "grader_source_sha256": CORE_PINS[GRADER],
                       "model": MODEL, "model_sha256_observed": MODEL_SHA256, "evaluation_scope": "full-bank",
                       "regulatory_state": "HARNESS_UNAVAILABLE"}.items():
        require(same(receipt[key], value), "RECEIPT_RESULT_METADATA_MISMATCH")
    return runtime, receipt, retention, qualification, identities, counts


def ingest(result_raw, *, runtime_raw, export_raw, before, after, qualification_raw, board_raw, sources, read_at):
    runtime, receipt, retention, qualification, identities, counts = verify(
        result_raw, runtime_raw=runtime_raw, export_raw=export_raw, before=before, after=after,
        qualification_raw=qualification_raw, board_raw=board_raw, sources=sources, read_at=read_at)
    profile = SOURCE_PROFILES[runtime["wrapper_sha256"]]
    timed = profile.get("item_timing") == ITEM_TIMING_METHOD["method"]
    rows = read_json(result_raw)["rows"] if timed else None
    execution = {"provider": "self-hosted", "route_id": "openshift-cpu-loopback",
                 "provenance": "operator_declaration", "safeguard_profile": "unknown",
                 "temperature": 0, "max_tokens": 32, "server_seed": 0, "context_tokens": 2048,
                 "threads": 2, "gpu_layers": 0,
                 "per_item_elapsed_ms": [row["elapsed_ms"] for row in rows] if timed else None}
    if timed:
        execution["item_timing"] = ITEM_TIMING_METHOD
        execution["request_outcomes"] = [row["request_outcome"] for row in rows]
    timing_limit = (
        "The genuine route is OpenShift CPU loopback. Timings are producer-recorded client-call durations, "
        "not server compute time or independent timing attestation; no mill admission or Inspect execution is asserted."
        if timed else
        "The genuine route is OpenShift CPU loopback. Per-item timing is unknown; no mill admission or Inspect execution is asserted."
    )
    refs = [{"role": role, "sha256": sha(raw), "bytes": len(raw)} for role, raw in (
        ("canonical-result", result_raw), ("runtime-record", runtime_raw), ("export-envelope", export_raw),
        ("receipt-chain-before", before), ("receipt-chain-after", after),
        ("bank-qualification", qualification_raw), ("qualification-board-source", board_raw))]
    return [E.build(
        subject={"kind": "model_run", "locator": "openshift-canonical:" + receipt["run_id"],
                 "declared_by": "retained CPU runtime artifacts"},
        claim={"text": "Retained canonical governance artifacts preserve 237 bank identities, canonical label checks and one receipt-chain append under quotation HOLD.",
               "source_url": None, "source_sha256": sha(result_raw), "read_at": read_at},
        method={"id": "openshift-canonical-governance-handoff", "version": VERSION,
                "code_sha256": sha(Path(__file__).read_bytes()), "holder": "csoai"},
        declared={"result_schema": RESULT_SCHEMA, "run_id": receipt["run_id"], "axis": "governance",
                  "model": {"id": MODEL_ID, "revision": MODEL_REVISION, "file": MODEL_FILE, "sha256": MODEL_SHA256},
                  "bank": {"repo": "csoai/gspc-gov", "revision": BANK_REVISION, "sha256": BANK_SHA256, "items": 237},
                  "execution": execution,
                  "run_started_at": runtime["run_started_at"], "run_ended_at": runtime["run_ended_at"],
                  "regulatory_at_measurement": dict(REGULATORY), "qualification": qualification,
                  "production_release_authority": False, "published": False, "signed": False},
        observed={"source_commit": runtime["source_commit"], "source_pins": dict(runtime["source_pins"]),
                  "wrapper_sha256": runtime["wrapper_sha256"], "item_identities": identities,
                  "canonical_label_recount": counts, "canonical_prompt_parity": True,
                  "canonical_board_admission": False, "inspect_execution_established": False,
                  "recheck_method": "pinned canonical axis_prompt and read_label; no model request",
                  "chain": {"before_sha256": sha(before), "after_sha256": sha(after),
                            "receipts_before": retention["receipts_before"], "receipts_after": retention["receipts_after"],
                            "receipt_sha256": receipt["receipt_sha256"], "predecessor_sha256": receipt["predecessor_sha256"],
                            "exact_prefix_preserved": True, "all_supplied_links_verified": True},
                  "evidence_refs": refs, "review_needed": True, "receiver_acceptance": "NOT_ESTABLISHED",
                  "layer0_attestation": "NOT_ESTABLISHED", "public_release_authority": False},
        state="PARTIAL", value=None,
        limits=["Quotation HOLD C-2026-1120-02 remains in force: agreement with frozen bank labels only; runtime validation only.",
                "This held governance bank cannot establish a model ranking, legal capability or application of the EU AI Act.",
                "HARNESS_UNAVAILABLE means the full regulatory package was absent; worldwide coverage remains UNESTABLISHED.",
                timing_limit,
                "Hash, chain, prompt and label checks establish consistency of supplied bytes, not trusted capture, inference authenticity or independent reproduction.",
                "Only the final result/runtime artifacts and all supplied receipt links are checked; historical artifact files are not supplied or re-read.",
                "This event is unsigned and private-review-ready. No receiver acceptance, Layer 0 attestation, publication or public board update is established.",
                "Prompt and answer bodies, runtime stderr, arguments and free-text metadata are not copied. Stored " +
                ("statistical confidence intervals" if timed else "intervals") +
                " are not projected or independently recomputed."])]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("result")
    for option in ("runtime", "export", "chain-before", "chain-after", "qualification", "board", "source-dir", "read-at"):
        ap.add_argument("--" + option, required=True)
    args = ap.parse_args(argv)
    try:
        runtime_raw = Path(args.runtime).read_bytes()
        runtime = read_json(runtime_raw)
        wrapper = runtime.get("wrapper_sha256") if isinstance(runtime, dict) else None
        require(isinstance(wrapper, str) and wrapper in SOURCE_PROFILES, "UNSUPPORTED_PRODUCER")
        names = set(SOURCE_PROFILES[wrapper]["pins"]) | {"canonical_cpu_wrapper.py", "pinned-files.json"}
        events = ingest(Path(args.result).read_bytes(), runtime_raw=runtime_raw,
                        export_raw=Path(args.export).read_bytes(), before=Path(args.chain_before).read_bytes(),
                        after=Path(args.chain_after).read_bytes(), qualification_raw=Path(args.qualification).read_bytes(),
                        board_raw=Path(args.board).read_bytes(),
                        sources={name: (Path(args.source_dir) / name).read_bytes() for name in names}, read_at=args.read_at)
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError) as exc:
        code = str(exc) if isinstance(exc, ImportRejected) else "INPUT_UNREADABLE_OR_MALFORMED"
        print("REJECTED " + code, file=sys.stderr)
        return 2
    for item in events:
        print(json.dumps(item, ensure_ascii=False, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
