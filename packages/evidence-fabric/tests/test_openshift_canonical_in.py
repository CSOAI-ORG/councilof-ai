# SPDX-License-Identifier: Apache-2.0
"""Synthetic offline handoff controls. No private results, cluster or model calls."""
import base64
import copy
import importlib.util
import json
from pathlib import Path
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
SPEC = importlib.util.spec_from_file_location("openshift_canonical_in", ROOT / "ingest/openshift_canonical_in.py")
I = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(I)


def encoded(value):
    return (json.dumps(value, sort_keys=True) + "\n").encode()


def wire(receipt):
    return I.canonical(receipt) + b"\n"


def fixture(inline=False, prior=False, timed=False):
    # The real, already-public canonical functions are exercised against a wholly
    # synthetic bank. Only test process patches permit these replacement pins.
    inline = inline or timed
    sources = {name: (REPO / name).read_bytes() for name in I.CORE_PINS}
    mill = types.ModuleType("synthetic_bank_canonical_functions")
    mill.__file__ = I.GRADER
    exec(compile(sources[I.GRADER], I.GRADER, "exec"), mill.__dict__)
    labels = ["HIGH_RISK", "LIMITED_RISK", "MINIMAL_RISK", "PROHIBITED"]
    items = [{"prompt": "SYNTHETIC_PRIVATE_PROMPT_" + str(i), "expected": labels[i % 4]} for i in range(237)]
    sources["items.jsonl"] = b"".join(encoded(item) for item in items)
    bank_sha = I.sha(sources["items.jsonl"])
    board = {"daily_report_quotation": {"held_axes": {"governance": I.CORRECTION}, "policy_as_of": "2026-11-22"},
             "axes": [{"axis": "governance", "limit": I.QUOTE}]}
    board_raw = encoded(board)
    qualification = {"bank_repo": "csoai/gspc-gov", "bank_sha256": bank_sha,
                     "bank_correction_id": I.CORRECTION, "quotation_state": "HOLD", "score_meaning": I.MEANING,
                     "runtime_validation_only": True, "model_ranking_claim": False, "legal_capability_claim": False,
                     "ai_act_application_claim": False, "board_source_url": "https://councilof.ai/api/gspc",
                     "board_source_sha256": I.sha(board_raw), "board_observed_date": "2026-12-15",
                     "board_observed_time_utc": "03:38", "board_time_precision": "minute",
                     "quotation_policy_as_of": "2026-11-22", "quotation_source_pointer": "daily_report_quotation.held_axes.governance",
                     "claim_source_pointer": "axes[axis=governance].limit", "source_claim_quote": I.QUOTE,
                     "source_limitation_summary": "SYNTHETIC_PRIVATE_SUMMARY"}
    context = {"version": 1, "provider": "self-hosted", "model": I.MODEL, "route_id": "openshift-cpu-loopback",
               "access_channel": "self_hosted", "access_program": "none", "cyber_tier": "not_applicable",
               "safeguard_profile": "unknown", "generation": {"temperature": 0, "max_tokens": 32},
               "provenance": {"source": "operator_declaration", "observed_at": "2026-12-15T03:36:00Z", "evidence_sha256": "a" * 64}}
    sources["execution-context.json"] = encoded(context)
    manifest = {"bank": {"revision": I.BANK_REVISION, "sha256": bank_sha},
                "model": {"sha256": I.MODEL_SHA256}}
    if timed:
        manifest["source_commit"] = I.TIMED_SOURCE_COMMIT
    sources["execution-manifest.json"] = encoded(manifest)
    sources["retain_canonical.py"] = b"# synthetic retained writer; never executed\n"
    sources["canonical_cpu_wrapper.py"] = b"# synthetic qualified wrapper\n" if inline else b"# synthetic initial wrapper\n"
    if timed:
        sources["canonical_cpu_wrapper.py"] = b"# synthetic timed wrapper; never executed\n"
    if inline:
        sources["bank-qualification.json"] = encoded(qualification)
    wrapper = I.sha(sources["canonical_cpu_wrapper.py"])
    pins = {name: I.sha(raw) for name, raw in sources.items() if name != "canonical_cpu_wrapper.py"}
    sources["pinned-files.json"] = encoded(pins)
    profile = {"qualification": "inline" if inline else "retrospective", "pins": pins}
    if timed:
        profile.update(source_commit=I.TIMED_SOURCE_COMMIT, item_timing=I.ITEM_TIMING_METHOD["method"])
    rows = []
    for index, item in enumerate(items):
        # An allowed final label with private preceding text proves the event
        # projects only hashes/recounts, not even a parseable answer body.
        answer = "SYNTHETIC_PRIVATE_ANSWER_" + str(index) + "\n" + item["expected"]
        observed = mill.read_label(answer, labels)
        assert observed == item["expected"]
        rows.append({"index": index, "expected": item["expected"], "observed": observed, "ok": True,
                     "unparsed": False, "answer": answer, "answer_sha256": I.sha(answer.encode()),
                     "answer_missing": False, "prompt_sha256": I.sha(mill.axis_prompt("governance", item["prompt"], labels).encode())})
        if timed:
            rows[-1].update(elapsed_ms=index % 17, request_outcome="returned")
    result = dict.fromkeys(I.RESULT_KEYS)
    result_context = copy.deepcopy(context)
    result_context["generation"]["temperature"] = 0.0
    result.update(schema=I.RESULT_SCHEMA, axis="governance", bank_repo="gspc-gov", bank_url=None,
                  bank_source="local_file", bank_sha256=bank_sha, model=I.MODEL,
                  execution_context=result_context, execution_context_sha256=I.sha(I.canonical(result_context)),
                  generation_parameters_source="runner_parameters", grader="gspc-top100.mill_hub_queue.read_label",
                  grader_source_sha256=I.CORE_PINS[I.GRADER], regulatory_at_measurement=copy.deepcopy(I.REGULATORY),
                  evaluation_scope="full-bank", items_total=237, bank_items_total=237, items_graded=237,
                  items_unparsed=0, hits=237, accuracy=1.0, accuracy_over_all_items=1.0,
                  label_vocabulary=labels, generated_utc="2026-12-15T03:40:00Z", rows=rows)
    if timed:
        result["item_timing"] = copy.deepcopy(I.ITEM_TIMING_METHOD)
    runtime = {"ended_at": "2026-12-15T03:40:01Z", "export_kind": "retained-canonical-cpu-run",
               "model_mount_read_only": True, "model_revision_declared": I.MODEL_REVISION,
               "model_sha256_observed": I.MODEL_SHA256, "new_weights_downloaded": False,
               "production_release_authority": False, "published": False, "pvc_read_only": False,
               "regulatory_state": "HARNESS_UNAVAILABLE", "result_filename": "canonical-result.json",
               "run_ended_at": "2026-12-15T03:40:00Z", "run_started_at": "2026-12-15T03:38:00Z",
               "runner_arguments": ["/usr/bin/python3", "-B", "/work/harness/bench/run_bench.py", "--axis", "governance",
                                    "--model", I.MODEL, "--base-url", "http://127.0.0.1:8080/v1", "--bank-path", "/work/items.jsonl",
                                    "--bank-sha256", bank_sha, "--temperature", "0", "--max-tokens", "32", "--timeout", "6",
                                    "--execution-context", "/work/execution-context.json", "--out", "/tmp/canonical-result.json"],
               "runner_exit_code": 0, "runner_stderr": "", "scope": I.SCOPE, "served_ids": [I.MODEL],
               "server_arguments": ["llama-server", "--model", "/data/models/" + I.MODEL_FILE, "--alias", I.MODEL,
                                    "--host", "127.0.0.1", "--port", "8080", "--ctx-size", "2048", "--threads", "2",
                                    "--seed", "0", "--n-gpu-layers", "0"],
               "server_version": "synthetic server", "signed": False, "source_commit": I.SOURCE_COMMIT,
               "source_pins": copy.deepcopy(pins), "started_at": "2026-12-15T03:37:59Z",
               "wrapper_sha256": wrapper, "write_scope": I.WRITE_SCOPE}
    if inline:
        runtime["bank_qualification"] = copy.deepcopy(qualification)
    if timed:
        runtime["source_commit"] = I.TIMED_SOURCE_COMMIT
        runtime["runner_arguments"].append("--record-item-timing")
    b = {"result": result, "runtime": runtime, "sources": sources, "profile": profile, "wrapper": wrapper,
         "bank_sha": bank_sha, "board_raw": board_raw, "qualification": qualification, "inline": inline, "before": b""}
    reseal(b)
    if prior:
        previous = copy.deepcopy(b["receipt"])
        previous["run_id"] = "canonical-governance-20261215T020000000000Z-00000001"
        previous["run_file"] = previous["run_id"] + ".result.json"
        previous["runtime_file"] = previous["run_id"] + ".runtime.json"
        previous["at"] = "2026-12-15T02:00:00Z"
        previous["receipt_sha256"] = I.receipt_digest(previous)
        b["before"] = wire(previous)
        reseal(b)
    return b


def reseal(b):
    result, runtime = b["result"], b["runtime"]
    raw = encoded(result)
    runtime.update(result_sha256=I.sha(raw), result_bytes=len(raw))
    runtime_raw = encoded(runtime)
    run_id = "canonical-governance-20261215T034002000000Z-00000002"
    previous = json.loads(b["before"].splitlines()[-1])["receipt_sha256"] if b["before"] else None
    receipt = {"at": "2026-12-15T03:40:02Z", "kind": "canonical-governance-run-receipt", "run_id": run_id,
               "run_file": run_id + ".result.json", "run_file_sha256": I.sha(raw),
               "runtime_file": run_id + ".runtime.json", "runtime_file_sha256": I.sha(runtime_raw),
               "predecessor_sha256": previous, "production_release_authority": False, "signature": None,
               "model_sha256_observed": runtime["model_sha256_observed"], "regulatory_state": runtime["regulatory_state"]}
    for key in ("bank_items_total", "bank_sha256", "evaluation_scope", "grader_source_sha256", "hits", "items_graded", "items_total", "items_unparsed", "model"):
        receipt[key] = result[key]
    if b["inline"]:
        receipt["bank_qualification"] = copy.deepcopy(runtime["bank_qualification"])
        for key in I.QUALIFIED_RECEIPT_KEYS - {"bank_qualification"}:
            receipt[key] = runtime["bank_qualification"][key]
    receipt["receipt_sha256"] = I.receipt_digest(receipt)
    after = b["before"] + wire(receipt)
    export = {k: copy.deepcopy(v) for k, v in runtime.items() if k != "write_scope"}
    export.update(result_base64=base64.b64encode(raw).decode(), retention={"receipt": copy.deepcopy(receipt),
                  "chain_before_sha256": I.sha(b["before"]), "chain_after_sha256": I.sha(after),
                  "receipts_before": len(b["before"].splitlines()), "receipts_after": len(after.splitlines()),
                  "pvc_available_bytes_after": 1024 ** 3, "exact_prefix_preserved": True})
    qualification_doc = b["qualification"] if b["inline"] else {
        "kind": "retrospective-bank-qualification", "recorded_at": "2026-12-15T03:43:00Z",
        "qualification": b["qualification"], "bound_results": [{"path": "synthetic/result.json",
        "sha256": I.sha(raw), "bytes": len(raw), "items_total": 237, "evaluation_scope": "full-bank"}],
        "raw_result_bytes_unchanged": True, "authority": "Synthetic qualification only"}
    b.update(result_raw=raw, runtime_raw=runtime_raw, export=export, after=after, receipt=receipt,
             qualification_raw=encoded(qualification_doc))


def kwargs(b):
    return {"runtime_raw": b["runtime_raw"], "export_raw": encoded(b["export"]), "before": b["before"],
            "after": b["after"], "qualification_raw": b["qualification_raw"], "board_raw": b["board_raw"],
            "sources": b["sources"], "read_at": "2026-12-15T04:00:00Z"}


class CanonicalHandoff(unittest.TestCase):
    def run_import(self, b, **overrides):
        with patch.object(I, "BANK_SHA256", b["bank_sha"]), patch.object(I, "BOARD_SHA256", I.sha(b["board_raw"])), \
                patch.object(I, "SOURCE_PROFILES", {b["wrapper"]: b["profile"]}):
            return I.ingest(b["result_raw"], **(kwargs(b) | overrides))[0]

    def test_initial_and_inline_profiles_keep_hold_and_private_data_out(self):
        for inline in (False, True):
            with self.subTest(inline=inline):
                b = fixture(inline=inline)
                event = self.run_import(b)
                self.assertEqual(I.E.validate(event), [])
                self.assertEqual(event["state"], "PARTIAL")
                self.assertIsNone(event["value"])
                self.assertIsNone(event["signature"])
                self.assertEqual(event["declared"]["qualification"]["quotation_state"], "HOLD")
                self.assertEqual(event["declared"]["regulatory_at_measurement"], I.REGULATORY)
                self.assertIsNone(event["declared"]["execution"]["per_item_elapsed_ms"])
                self.assertEqual(event["declared"]["execution"]["route_id"], "openshift-cpu-loopback")
                self.assertEqual(len(event["observed"]["item_identities"]), 237)
                self.assertFalse(event["observed"]["canonical_board_admission"])
                self.assertNotIn("SYNTHETIC_PRIVATE", json.dumps(event))
                import jsonschema
                jsonschema.validate(event, json.loads((ROOT / "schema/evidence-event-0.1.schema.json").read_text()))

    def test_changed_exact_result_and_runtime_bytes_are_rejected(self):
        b = fixture()
        b["result_raw"] += b" "
        with self.assertRaisesRegex(I.ImportRejected, "RESULT_DIGEST_MISMATCH"):
            self.run_import(b)
        b = fixture()
        b["runtime_raw"] += b" "
        with self.assertRaisesRegex(I.ImportRejected, "RECEIPT_ARTIFACT_MISMATCH"):
            self.run_import(b)

    def test_changed_embedded_answer_bytes_are_rejected(self):
        b = fixture()
        b["export"]["result_base64"] = base64.b64encode(b["result_raw"] + b" ").decode()
        with self.assertRaisesRegex(I.ImportRejected, "EMBEDDED_RESULT_MISMATCH"):
            self.run_import(b)

    def test_resealed_wrong_bank_axis_task_and_grader_are_rejected(self):
        for key, value in (("axis", "safety"), ("bank_sha256", "b" * 64), ("grader_source_sha256", "c" * 64),
                           ("evaluation_scope", "partial-prefix"), ("model", "other/model")):
            b = fixture()
            b["result"][key] = value
            reseal(b)
            with self.subTest(key=key), self.assertRaises(I.ImportRejected):
                self.run_import(b)
        for key, value in (("prompt_sha256", "d" * 64), ("expected", "PROHIBITED"), ("index", True)):
            b = fixture()
            b["result"]["rows"][0][key] = value
            reseal(b)
            with self.subTest(key=key), self.assertRaisesRegex(I.ImportRejected, "BANK_TASK_IDENTITY_MISMATCH|ROW_INDEX"):
                self.run_import(b)

    def test_wrong_source_is_refused_before_execution_even_with_self_declared_pin(self):
        b = fixture()
        b["sources"][I.GRADER] += b"\nraise RuntimeError('MUST_NOT_EXECUTE')\n"
        with self.assertRaisesRegex(I.ImportRejected, "SOURCE_DIGEST_MISMATCH"):
            self.run_import(b)
        b["runtime"]["source_pins"][I.GRADER] = I.sha(b["sources"][I.GRADER])
        reseal(b)
        with self.assertRaisesRegex(I.ImportRejected, "UNSUPPORTED_SOURCE_PINS"):
            self.run_import(b)

    def test_qualification_cannot_be_detached_or_attached_to_other_result(self):
        for key, value in (("sha256", "a" * 64), ("bytes", 1), ("items_total", 30), ("evaluation_scope", "partial-prefix")):
            b = fixture()
            doc = json.loads(b["qualification_raw"])
            doc["bound_results"][0][key] = value
            with self.subTest(key=key), self.assertRaisesRegex(I.ImportRejected, "QUALIFICATION_RESULT_NOT_BOUND"):
                self.run_import(b, qualification_raw=encoded(doc))
        b = fixture()
        with self.assertRaisesRegex(I.ImportRejected, "QUALIFICATION_RECEIPT_FIELDS"):
            self.run_import(b, qualification_raw=encoded(b["qualification"]))

    def test_resealed_qualification_upgrades_cannot_launder_hold(self):
        for key, value in (("quotation_state", "RELEASED"), ("bank_correction_id", "NONE"),
                           ("runtime_validation_only", False), ("model_ranking_claim", True),
                           ("legal_capability_claim", True), ("ai_act_application_claim", True),
                           ("score_meaning", "model capability"), ("board_source_sha256", "f" * 64),
                           ("model_ranking_claim", 0)):
            b = fixture()
            b["qualification"][key] = value
            reseal(b)
            with self.subTest(key=key, value=value), self.assertRaisesRegex(I.ImportRejected, "QUALIFICATION_UPGRADE_OR_MISMATCH"):
                self.run_import(b)

    def test_inline_qualification_and_pinned_policy_must_match(self):
        b = fixture(inline=True)
        b["runtime"]["bank_qualification"]["quotation_state"] = "RELEASED"
        reseal(b)
        with self.assertRaisesRegex(I.ImportRejected, "QUALIFICATION_UPGRADE_OR_MISMATCH"):
            self.run_import(b)
        b = fixture(inline=True)
        changed = copy.deepcopy(b["qualification"])
        changed["source_limitation_summary"] = "replacement"
        with self.assertRaisesRegex(I.ImportRejected, "QUALIFICATION_SOURCE_DIGEST_MISMATCH"):
            self.run_import(b, qualification_raw=encoded(changed))

    def test_changed_board_snapshot_is_rejected_against_supported_pin(self):
        b = fixture()
        with self.assertRaisesRegex(I.ImportRejected, "BOARD_SOURCE_DIGEST_MISMATCH"):
            self.run_import(b, board_raw=b["board_raw"] + b" ")

    def test_changed_history_cannot_be_resealed_into_an_append(self):
        b = fixture(prior=True)
        old = json.loads(b["before"])
        old["hits"] -= 1
        old["receipt_sha256"] = I.receipt_digest(old)
        tail = copy.deepcopy(b["receipt"])
        tail["predecessor_sha256"] = old["receipt_sha256"]
        tail["receipt_sha256"] = I.receipt_digest(tail)
        b["after"] = wire(old) + wire(tail)
        b["export"]["retention"].update(chain_after_sha256=I.sha(b["after"]), receipt=tail)
        with self.assertRaisesRegex(I.ImportRejected, "EXISTING_CHAIN_CHANGED"):
            self.run_import(b)

    def test_resealed_broken_chain_and_extra_receipt_are_rejected(self):
        b = fixture(prior=True)
        b["receipt"]["predecessor_sha256"] = "f" * 64
        b["receipt"]["receipt_sha256"] = I.receipt_digest(b["receipt"])
        b["after"] = b["before"] + wire(b["receipt"])
        b["export"]["retention"].update(chain_after_sha256=I.sha(b["after"]), receipt=b["receipt"])
        with self.assertRaisesRegex(I.ImportRejected, "PREDECESSOR_MISMATCH"):
            self.run_import(b)
        b = fixture()
        extra = copy.deepcopy(b["receipt"])
        extra["run_id"] = "canonical-governance-20261215T040000000000Z-00000003"
        extra["run_file"] = extra["run_id"] + ".result.json"
        extra["runtime_file"] = extra["run_id"] + ".runtime.json"
        extra["predecessor_sha256"] = b["receipt"]["receipt_sha256"]
        extra["receipt_sha256"] = I.receipt_digest(extra)
        b["after"] += wire(extra)
        b["export"]["retention"]["chain_after_sha256"] = I.sha(b["after"])
        with self.assertRaisesRegex(I.ImportRejected, "NOT_EXACTLY_ONE_NEW_RECEIPT"):
            self.run_import(b)

    def test_resealed_answer_or_headline_cannot_override_canonical_recheck(self):
        b = fixture()
        b["result"]["rows"][0]["answer"] = "unparseable synthetic answer"
        b["result"]["rows"][0]["answer_sha256"] = I.sha(b["result"]["rows"][0]["answer"].encode())
        reseal(b)
        with self.assertRaisesRegex(I.ImportRejected, "CANONICAL_LABEL_MISMATCH"):
            self.run_import(b)
        b = fixture()
        b["result"]["hits"] -= 1
        reseal(b)
        with self.assertRaisesRegex(I.ImportRejected, "RESULT_COUNT_MISMATCH"):
            self.run_import(b)

    def test_resealed_metadata_injection_is_rejected_before_event_build(self):
        for location in ("result", "runtime", "row", "qualification", "context"):
            b = fixture()
            target = {"result": b["result"], "runtime": b["runtime"], "row": b["result"]["rows"][0],
                      "qualification": b["qualification"], "context": b["result"]["execution_context"]}[location]
            target["raw_output"] = {"private_prompt": "SYNTHETIC_INJECTION"}
            reseal(b)
            with self.subTest(location=location), patch.object(I.E, "build") as build:
                with self.assertRaises(I.ImportRejected):
                    self.run_import(b)
                build.assert_not_called()

    def test_per_item_timing_and_route_cannot_be_fabricated(self):
        b = fixture()
        b["result"]["rows"][0]["elapsed_ms"] = 0
        reseal(b)
        with self.assertRaisesRegex(I.ImportRejected, "ROW_FIELDS"):
            self.run_import(b)
        b = fixture()
        b["result"]["execution_context"]["route_id"] = "hf-router"
        b["result"]["execution_context_sha256"] = I.sha(I.canonical(b["result"]["execution_context"]))
        reseal(b)
        with self.assertRaisesRegex(I.ImportRejected, "EXECUTION_CONTEXT_MISMATCH"):
            self.run_import(b)

    def test_timed_profile_preserves_qualified_client_timings_and_hold(self):
        b = fixture(timed=True, prior=True)
        event = self.run_import(b)
        execution = event["declared"]["execution"]
        self.assertEqual(execution["per_item_elapsed_ms"], [i % 17 for i in range(237)])
        self.assertEqual(execution["request_outcomes"], ["returned"] * 237)
        self.assertEqual(execution["item_timing"], I.ITEM_TIMING_METHOD)
        self.assertEqual(execution["route_id"], "openshift-cpu-loopback")
        self.assertEqual(event["observed"]["source_commit"], I.TIMED_SOURCE_COMMIT)
        self.assertEqual(event["declared"]["qualification"]["quotation_state"], "HOLD")
        self.assertEqual(event["declared"]["regulatory_at_measurement"], I.REGULATORY)
        self.assertEqual(event["state"], "PARTIAL")
        self.assertIsNone(event["value"])
        self.assertIsNone(event["signature"])
        self.assertFalse(event["declared"]["production_release_authority"])
        self.assertFalse(event["observed"]["canonical_board_admission"])
        self.assertIn("producer-recorded client-call", " ".join(event["limits"]))
        self.assertNotIn("SYNTHETIC_PRIVATE", json.dumps(event))
        self.assertEqual(I.E.validate(event), [])
        import jsonschema
        jsonschema.validate(event, json.loads((ROOT / "schema/evidence-event-0.1.schema.json").read_text()))

    def test_resealed_malformed_timings_are_refused(self):
        for value in (True, False, -1, 1.0, "1", None, {}, I.ITEM_TIMING_BUDGET_MS + 1):
            b = fixture(timed=True)
            b["result"]["rows"][0]["elapsed_ms"] = value
            reseal(b)
            with self.subTest(value=value), self.assertRaisesRegex(I.ImportRejected, "ITEM_TIMING_SHAPE"):
                self.run_import(b)
        b = fixture(timed=True)
        for row in b["result"]["rows"]:
            row["elapsed_ms"] = 1000
        reseal(b)
        with self.assertRaisesRegex(I.ImportRejected, "ITEM_TIMING_BUDGET_EXCEEDED"):
            self.run_import(b)

    def test_resealed_request_outcome_cannot_claim_a_returned_answer_was_an_error(self):
        for value in (True, None, {}, "success", "server_compute"):
            b = fixture(timed=True)
            b["result"]["rows"][0]["request_outcome"] = value
            reseal(b)
            with self.subTest(value=value), self.assertRaisesRegex(I.ImportRejected, "REQUEST_OUTCOME_SHAPE"):
                self.run_import(b)
        b = fixture(timed=True)
        b["result"]["rows"][0]["request_outcome"] = "error"
        reseal(b)
        with self.assertRaisesRegex(I.ImportRejected, "REQUEST_ERROR_ANSWER_MISMATCH"):
            self.run_import(b)

    def test_timed_request_error_remains_unparsed_and_retains_its_duration(self):
        for outcome in ("error", "returned"):
            b = fixture(timed=True)
            b["result"]["rows"][0].update(answer="", answer_sha256=I.sha(b""), observed=None, ok=None,
                                           unparsed=True, elapsed_ms=6000, request_outcome=outcome)
            b["result"].update(items_graded=236, items_unparsed=1, hits=236,
                               accuracy_over_all_items=round(236 / 237, 4))
            b["runtime"]["runner_exit_code"] = 3
            reseal(b)
            with self.subTest(outcome=outcome):
                event = self.run_import(b)
                self.assertEqual(event["declared"]["execution"]["per_item_elapsed_ms"][0], 6000)
                self.assertEqual(event["declared"]["execution"]["request_outcomes"][0], outcome)
                self.assertEqual(event["observed"]["canonical_label_recount"]["items_unparsed"], 1)
                self.assertEqual(event["state"], "PARTIAL")
                self.assertIsNone(event["value"])

    def test_timing_method_and_scope_cannot_be_relabelled_or_injected(self):
        for key, value in (("method", "server-compute"), ("unit", "second"), ("rounding", "ceil"),
                           ("scope", "server time"), ("request_outcomes", {}),
                           ("does_not_establish", ""), ("raw_output", "SYNTHETIC_PRIVATE_TEXT")):
            b = fixture(timed=True)
            b["result"]["item_timing"][key] = value
            reseal(b)
            with self.subTest(key=key), patch.object(I.E, "build") as build:
                with self.assertRaisesRegex(I.ImportRejected, "ITEM_TIMING_METHOD_MISMATCH"):
                    self.run_import(b)
                build.assert_not_called()

    def test_timed_profile_requires_its_source_and_opt_in_argument(self):
        b = fixture(timed=True)
        b["runtime"]["source_commit"] = I.SOURCE_COMMIT
        reseal(b)
        with self.assertRaisesRegex(I.ImportRejected, "UNSUPPORTED_SOURCE_PINS"):
            self.run_import(b)
        b = fixture(timed=True)
        b["runtime"]["runner_arguments"].remove("--record-item-timing")
        reseal(b)
        with self.assertRaisesRegex(I.ImportRejected, "RUNTIME_ARGUMENTS_MISMATCH"):
            self.run_import(b)
        b = fixture(timed=True)
        b["result"]["rows"][0].pop("elapsed_ms")
        reseal(b)
        with self.assertRaisesRegex(I.ImportRejected, "ROW_FIELDS"):
            self.run_import(b)

    def test_old_profile_does_not_accept_backfilled_timing_metadata(self):
        for inline in (False, True):
            b = fixture(inline=inline)
            b["result"]["item_timing"] = copy.deepcopy(I.ITEM_TIMING_METHOD)
            for row in b["result"]["rows"]:
                row.update(elapsed_ms=0, request_outcome="returned")
            reseal(b)
            with self.subTest(inline=inline), self.assertRaisesRegex(I.ImportRejected, "RESULT_FIELDS"):
                self.run_import(b)

    def test_regulatory_and_release_upgrades_are_refused(self):
        for location, key, value in (("runtime", "signed", True), ("runtime", "published", True),
                                     ("runtime", "production_release_authority", True),
                                     ("runtime", "regulatory_state", "AVAILABLE")):
            b = fixture()
            b[location][key] = value
            reseal(b)
            with self.subTest(key=key), self.assertRaises(I.ImportRejected):
                self.run_import(b)
        b = fixture()
        b["result"]["regulatory_at_measurement"]["worldwide_coverage"] = "ESTABLISHED"
        reseal(b)
        with self.assertRaisesRegex(I.ImportRejected, "REGULATORY_UPGRADE"):
            self.run_import(b)

    def test_timestamp_metadata_is_strict_and_unprojected_text_stays_private(self):
        for value in ({"answer": "SYNTHETIC_INJECTION"}, "arbitrary response", "2026-02-30T03:38:00Z", True):
            b = fixture()
            b["runtime"]["run_started_at"] = value
            reseal(b)
            with self.subTest(value=value), self.assertRaisesRegex(I.ImportRejected, "TIMESTAMP_SHAPE"):
                self.run_import(b)
        b = fixture()
        b["runtime"].update(runner_stderr="SYNTHETIC_PRIVATE_STDERR", server_version="SYNTHETIC_PRIVATE_VERSION")
        b["result"]["what_this_is"] = "SYNTHETIC_PRIVATE_DESCRIPTION"
        reseal(b)
        event = self.run_import(b)
        self.assertNotIn("SYNTHETIC_PRIVATE", json.dumps(event))

    def test_existing_renderers_preserve_partial_null_and_hold(self):
        for timed in (False, True):
            event = self.run_import(fixture(timed=timed))
            for name in ("otel", "ocsf"):
                with self.subTest(timed=timed, renderer=name):
                    spec = importlib.util.spec_from_file_location("canonical_test_" + name, ROOT / "render" / (name + ".py"))
                    renderer = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(renderer)
                    rendered = renderer.render_batch([event]) if name == "otel" else renderer.render(event)
                    text = json.dumps(rendered)
                    self.assertIn("PARTIAL", text)
                    self.assertIn("HOLD", text)
                    self.assertNotIn("SYNTHETIC_PRIVATE", text)


if __name__ == "__main__":
    unittest.main()
