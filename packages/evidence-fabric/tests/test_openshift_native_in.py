# SPDX-License-Identifier: Apache-2.0
"""Synthetic controls for the native handoff; no cluster or inference required."""
import base64
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("openshift_native_in", ROOT / "ingest/openshift_native_in.py")
I = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(I)


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True) + "\n").encode()


def seal_receipt(receipt):
    receipt["receipt_sha256"] = I.receipt_digest(receipt)
    return receipt


def wire_receipt(receipt):
    return (json.dumps(receipt, sort_keys=True, separators=(",", ":")) + "\n").encode()


def fixture():
    # This fixture is explicitly synthetic, with test-only source pins. The
    # production CLI has no flag for replacing its supported source pins.
    instruction = "Synthetic fixture: emit one label."
    items = [("Synthetic item " + str(i), I.TIERS[i % 4], "fixture:" + str(i)) for i in range(1, 25)]
    sources = {"gspc_governance.py": ("INSTRUCTION = " + repr(instruction) + "\nITEMS = " + repr(items) + "\n").encode(),
               "_gspc_scoring.py": b"# synthetic retained scorer\n",
               "run_openshift.py": b"# synthetic native runner\n", "measure.sh": b"# synthetic launcher\n"}
    pins = {name: I.sha(raw) for name, raw in sources.items()}
    rows = [{"id": i, "anchor": anchor, "expected": expected,
             "prompt_sha256": I.sha((instruction + "\n\nScenario: " + scenario).encode()),
             "raw_output": expected, "legacy_label": expected, "strict_label": expected}
            for i, (scenario, expected, anchor) in enumerate(items, 1)]
    result = {"schema": I.NATIVE_SCHEMA, "scope": I.NATIVE_SCOPE, "run_id": "ocp-20261215T030000Z",
              "task": "gspc_governance", "started_at": "2026-12-15T03:00:00Z", "ended_at": "2026-12-15T03:00:10Z",
              "model": {"id": I.MODEL_ID, "file": I.MODEL_FILE, "revision": I.MODEL_REVISION,
                        "file_sha256": {I.MODEL_FILE: I.MODEL_SHA256}, "temperature": 0, "max_tokens": 32},
              "task_sha256": pins["gspc_governance.py"], "scoring_source_sha256": pins["_gspc_scoring.py"],
              "rows": rows, "production_release_authority": False, "human_approval": "NOT_OBTAINED",
              "capsule_signature": "NOT_ISSUED", "publication": "NOT_PUBLISHED",
              "legacy": I.recount_stored_labels(rows, "legacy_label"),
              "strict": I.recount_stored_labels(rows, "strict_label")}
    predecessor = seal_receipt({"run_id": "ocp-20261215T020000Z", "run_file_sha256": "a" * 64,
                                "predecessor_sha256": None})
    before = wire_receipt(predecessor)
    export = {"export_schema": I.EXPORT_SCHEMA, "scope": I.EXPORT_SCOPE,
              "source_pins": pins, "canonical_prompt_parity": False, "public_release_authority": False,
              "chain_before_sha256": I.sha(before), "chain_receipts_before": 1, "chain_receipts_after": 2}
    bundle = {"result": result, "export": export, "before": before, "sources": sources, "pins": pins}
    reseal(bundle)
    return bundle


def reseal(bundle):
    result = bundle["result"]
    raw = encoded(result)
    previous = json.loads(bundle["before"].splitlines()[-1])["receipt_sha256"]
    receipt = seal_receipt({"run_id": result["run_id"], "run_file_sha256": I.sha(raw),
                            "predecessor_sha256": previous, "at": result["ended_at"],
                            "legacy": result["legacy"], "strict": result["strict"], "scope": result["scope"]})
    bundle["result_raw"], bundle["receipt"] = raw, receipt
    bundle["after"] = bundle["before"] + wire_receipt(receipt)
    bundle["export"].update({"result_filename": result["run_id"] + ".json", "result_bytes": len(raw),
                             "result_sha256": I.sha(raw), "result_base64": base64.b64encode(raw).decode(),
                             "receipt": copy.deepcopy(receipt), "chain_after_sha256": I.sha(bundle["after"])})


def kwargs(bundle):
    return dict(export_raw=encoded(bundle["export"]), receipt_raw=encoded(bundle["receipt"]),
                before=bundle["before"], after=bundle["after"], sources=bundle["sources"],
                read_at="2026-12-15T03:01:00Z")


class NativeHandoff(unittest.TestCase):
    def setUp(self):
        self.b = fixture()
        self.pin_patch = patch.object(I, "SOURCE_PINS", dict(self.b["pins"]))
        self.pin_patch.start()
        self.addCleanup(self.pin_patch.stop)

    def ingest(self):
        return I.ingest(self.b["result_raw"], **kwargs(self.b))[0]

    def test_accepted_native_record_preserves_identity_and_requires_review(self):
        event = self.ingest()
        self.assertEqual(I.E.validate(event), [])
        self.assertEqual(event["state"], "PARTIAL")
        self.assertIsNone(event["value"])
        self.assertIsNone(event["signature"])
        self.assertEqual(event["negative_control"]["got"], "NOT_RUN")
        self.assertEqual(event["observed"]["native_item_count"], 24)
        self.assertEqual([r["id"] for r in event["observed"]["native_task_identities"]], list(range(1, 25)))
        self.assertIs(event["observed"]["canonical_prompt_parity"], False)
        self.assertIs(event["observed"]["canonical_board_result"], False)
        self.assertIs(event["observed"]["review_needed"], True)
        self.assertNotIn("Synthetic item", json.dumps(event))
        self.assertNotIn("raw_output", json.dumps(event))
        import jsonschema
        jsonschema.validate(event, json.loads((ROOT / "schema/evidence-event-0.1.schema.json").read_text()))

    def test_changed_exact_result_bytes_are_rejected(self):
        self.b["result_raw"] += b" "
        with self.assertRaisesRegex(I.ImportRejected, "RESULT_DIGEST_MISMATCH"):
            self.ingest()

    def test_extra_model_metadata_is_not_copied_from_resealed_artifacts(self):
        validated_model = copy.deepcopy(self.b["result"]["model"])
        response = "SYNTHETIC_RESPONSE_MUST_STAY_OUT"
        prompt = "SYNTHETIC_PROMPT_MUST_STAY_OUT"
        self.b["result"]["model"].update(raw_output=response, additional={"prompt": prompt})
        reseal(self.b)
        event = self.ingest()
        self.assertEqual(event["declared"]["model"], validated_model)
        self.assertEqual(I.E.validate(event), [])
        for text in (response, prompt):
            self.assertNotIn(text, json.dumps(event))

    def test_invalid_timestamp_metadata_is_rejected_after_resealing(self):
        invalid = ({"prompt": "SYNTHETIC_PROMPT_MUST_STAY_OUT"}, ["synthetic response"],
                   None, True, 17, "synthetic raw output", "2026-02-30T03:00:00Z",
                   "2026-12-15T03:00:00", "2026-12-15T03:00:00+01:00",
                   "2026-12-15T03:00:00.1234567+00:00")
        for key in ("started_at", "ended_at"):
            for value in invalid:
                with self.subTest(key=key, value=value):
                    self.b = fixture()
                    self.b["result"][key] = value
                    reseal(self.b)
                    with patch.object(I.E, "build") as build:
                        with self.assertRaisesRegex(I.ImportRejected, "NATIVE_TIMESTAMP_SHAPE") as error:
                            self.ingest()
                        build.assert_not_called()
                    self.assertEqual(str(error.exception), "NATIVE_TIMESTAMP_SHAPE")

    def test_native_utc_iso_timestamp_forms_are_preserved(self):
        for started, ended in (("2026-12-15T03:00:00.123456+00:00", "2026-12-15T03:00:10.654321+00:00"),
                               ("2026-12-15T03:00:00+00:00", "2026-12-15T03:00:10+00:00")):
            with self.subTest(started=started):
                self.b = fixture()
                self.b["result"].update(started_at=started, ended_at=ended)
                reseal(self.b)
                event = self.ingest()
                self.assertEqual(event["declared"]["started_at"], started)
                self.assertEqual(event["declared"]["ended_at"], ended)
                self.assertEqual(I.E.validate(event), [])

    def test_mismatched_prefix_rejected_even_when_declared_hash_updated(self):
        self.b["before"] = b" " + self.b["before"]
        self.b["export"]["chain_before_sha256"] = I.sha(self.b["before"])
        with self.assertRaisesRegex(I.ImportRejected, "EXISTING_CHAIN_CHANGED"):
            self.ingest()

    def test_invalid_predecessor_rejected_even_with_valid_new_receipt_digest(self):
        self.b["receipt"]["predecessor_sha256"] = "b" * 64
        seal_receipt(self.b["receipt"])
        self.b["after"] = self.b["before"] + wire_receipt(self.b["receipt"])
        self.b["export"].update(receipt=self.b["receipt"], chain_after_sha256=I.sha(self.b["after"]))
        with self.assertRaisesRegex(I.ImportRejected, "PREDECESSOR_MISMATCH"):
            self.ingest()

    def test_modified_historical_receipt_rejected_even_when_prefix_hashes_updated(self):
        first = json.loads(self.b["before"])
        first["run_file_sha256"] = "c" * 64  # Deliberately keep its old digest.
        self.b["before"] = wire_receipt(first)
        self.b["after"] = self.b["before"] + wire_receipt(self.b["receipt"])
        self.b["export"].update(chain_before_sha256=I.sha(self.b["before"]), chain_after_sha256=I.sha(self.b["after"]))
        with self.assertRaisesRegex(I.ImportRejected, "RECEIPT_DIGEST_MISMATCH"):
            self.ingest()

    def test_source_bytes_and_self_declared_replacement_pins_are_refused(self):
        for name in I.SOURCE_PINS:
            with self.subTest(name=name):
                original = self.b["sources"][name]
                self.b["sources"][name] = original + b"# changed\n"
                with self.assertRaisesRegex(I.ImportRejected, "SOURCE_DIGEST_MISMATCH"):
                    self.ingest()
                self.b["export"]["source_pins"][name] = I.sha(self.b["sources"][name])
                with self.assertRaisesRegex(I.ImportRejected, "UNSUPPORTED_SOURCE_PINS"):
                    self.ingest()
                self.b["sources"][name] = original
                self.b["export"]["source_pins"][name] = I.SOURCE_PINS[name]

    def test_wrong_prompt_or_expected_identity_refused_after_all_result_hashes_resealed(self):
        for key, value in (("prompt_sha256", "d" * 64), ("expected", "PROHIBITED"), ("anchor", "other")):
            with self.subTest(key=key):
                self.b = fixture()
                self.b["result"]["rows"][0][key] = value
                reseal(self.b)
                with self.assertRaisesRegex(I.ImportRejected, "NATIVE_TASK_IDENTITY_MISMATCH"):
                    self.ingest()

    def test_partial_duplicate_and_boolean_row_ids_are_rejected(self):
        for change in (lambda rows: rows.pop(), lambda rows: rows[1].update(id=1), lambda rows: rows[0].update(id=True)):
            self.b = fixture()
            change(self.b["result"]["rows"])
            reseal(self.b)
            with self.assertRaisesRegex(I.ImportRejected, "NATIVE_ROW"):
                self.ingest()

    def test_headline_cannot_override_stored_label_recount(self):
        self.b["result"]["rows"][0]["strict_label"] = None
        reseal(self.b)
        with self.assertRaisesRegex(I.ImportRejected, "NATIVE_SUMMARY_MISMATCH"):
            self.ingest()

    def test_native_boundary_cannot_be_upgraded(self):
        for key, value in (("production_release_authority", True), ("human_approval", "APPROVED"),
                           ("capsule_signature", "ISSUED"), ("publication", "PUBLISHED")):
            self.b = fixture()
            self.b["result"][key] = value
            reseal(self.b)
            with self.assertRaisesRegex(I.ImportRejected, "RESEARCH_BOUNDARY_MISMATCH"):
                self.ingest()
        self.b = fixture()
        self.b["export"]["canonical_prompt_parity"] = True
        with self.assertRaisesRegex(I.ImportRejected, "CANONICAL_PARITY_BOUNDARY"):
            self.ingest()

    def test_missing_chain_and_additional_receipt_refuse_import(self):
        self.b["before"] = b""
        with self.assertRaisesRegex(I.ImportRejected, "CHAIN_BEFORE_DIGEST_MISMATCH"):
            self.ingest()
        self.b = fixture()
        extra = seal_receipt({"run_id": "ocp-20261215T040000Z", "run_file_sha256": "e" * 64,
                              "predecessor_sha256": self.b["receipt"]["receipt_sha256"]})
        self.b["after"] += wire_receipt(extra)
        self.b["export"]["chain_after_sha256"] = I.sha(self.b["after"])
        with self.assertRaisesRegex(I.ImportRejected, "NOT_EXACTLY_ONE_NEW_RECEIPT"):
            self.ingest()

    def test_duplicate_keys_and_nonfinite_json_are_rejected(self):
        for raw in (b'{"run_id":"one","run_id":"two"}', b'{"number":NaN}'):
            with self.assertRaises(I.ImportRejected):
                I.read_json(raw)

    def test_cli_failure_is_bounded_and_emits_no_partial_event(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "PRIVATE-input.json"
            path.write_text('{"private":"sensitive fixture"}')
            result = subprocess.run([sys.executable, str(Path(I.__file__)), str(path), "--export", str(path),
                                     "--receipt", str(path), "--chain-before", str(path), "--chain-after", str(path),
                                     "--source-dir", directory, "--read-at", "2026-12-15T03:01:00Z"],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")
            self.assertNotIn("PRIVATE", result.stderr)
            self.assertNotIn("sensitive", result.stderr)
            self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
