"""Offline source/data boundaries; fixtures never execute or contact a service."""
from __future__ import annotations

import copy
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from adapters import connector_envelope as ce  # noqa: E402
from adapters import evalhub_request as er  # noqa: E402

FIXTURE = HERE / "fixtures/evalhub-request/retained-local"
PIN = "a" * 40


class Preflight(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.case = self.root / "case"
        self.case.mkdir()

    def put(self, name, value):
        (self.case / name).write_text(json.dumps(value, sort_keys=True) + "\n")

    def get(self, name):
        return json.loads((self.case / name).read_bytes())

    def change(self, name, operation):
        value = self.get(name)
        operation(value)
        self.put(name, value)

    def retained(self):
        shutil.copytree(FIXTURE, self.case, dirs_exist_ok=True)

    def external(self, kind="hf", data_type="data_set", requirement="required"):
        ref = {"repo_id": "example/dataset", "revision": PIN} if kind == "hf" else {"url": "https://example.org/dataset.git", "ref": PIN}
        request = {"name": "offline-control", "model": {"name": "example/model", "url": "https://example.org/v1"},
                   "benchmarks": [{"id": "example", "provider_id": "fixture-provider",
                                   "test_data_ref": {kind: ref, "type": data_type}}]}
        provider = {"id": "fixture-provider", "runtime": {"k8s": {"image": "example/adapter@sha256:" + "1" * 64, "entrypoint": ["adapter"]}},
                    "benchmarks": [{"id": "example", "metadata": {"schema_version": 1, "evaluation_targets": ["model"],
                                     "test_data": {"requirement": requirement, "accepted_types": [data_type]}}}]}
        binding = {"observed_at": "2026-12-15T03:24:40Z", "backend": "k8s", "operational_readiness": "UNKNOWN",
                   "evaluation_mode": "retained_replay" if data_type == "pre_recorded_data" else "model_execution",
                   "sources": [{"benchmark_index": 0, "kind": kind, **ref}]}
        for name, value in (("request.json", request), ("provider.json", provider), ("binding.json", binding)):
            self.put(name, value)

    def result(self, state=None, code=None):
        result = er.assess(self.case)
        record, envelope, raw = result
        self.assertEqual(er.event.validate(record), [])
        self.assertEqual(ce.validate(envelope), [])
        self.assertEqual(envelope["artifact"]["sha256"], er.sha(raw))
        self.assertEqual(record["observed"]["operational_readiness"], "UNKNOWN")
        self.assertFalse(record["observed"]["submitted"])
        self.assertFalse(envelope["writes_board"])
        self.assertIsNone(envelope["measurement"])
        self.assertIsNone(record["value"])
        if state:
            self.assertEqual(record["state"], state, record["observed"]["checks"])
        if code:
            self.assertIn(code, {c["code"] for c in record["observed"]["checks"]})
        return result

    def test_retained_exact_bytes_replay_and_correct_source_digest(self):
        self.retained()
        self.assertEqual(er.sha((self.case / "request.json").read_bytes()), "c6fed135483fcdfccdedebdc482a17b09a196c964ef07b1659d518dbaf2abcf9")
        record, envelope, raw = self.result("CONSISTENT")
        self.assertEqual(record["claim"]["source_sha256"], er.load_contract()["source"]["sha256"])
        self.assertNotEqual(record["claim"]["source_sha256"], record["observed"]["source_hashes"]["request.json"])
        self.assertEqual(record["observed"]["benchmarks"][0]["evaluation_kind"], "retained_replay")
        self.assertEqual(record["negative_control"], {"id": "provider-id-substitution", "expected": "DIVERGENT", "got": "DIVERGENT"})
        self.assertEqual(envelope["measurement_kind"], "deterministic-facts")
        self.assertEqual(envelope["lifecycle_state"], "PROBED")
        self.assertEqual(er.assess(self.case)[2], raw)

    def test_outputs_match_unchanged_canonical_json_schemas(self):
        import jsonschema
        self.retained()
        record, envelope, _ = self.result("CONSISTENT")
        schemas = ((record, er.ROOT / "packages/evidence-fabric/schema/evidence-event-0.1.schema.json"),
                   (envelope, er.ROOT / "public/schema/connector-envelope-v0.json"))
        for value, path in schemas:
            jsonschema.validate(value, json.loads(path.read_bytes()))

    def test_review_time_is_separate_from_the_retained_job_time(self):
        self.retained()
        record, envelope, _ = self.result("CONSISTENT")
        self.assertEqual(record["claim"]["read_at"], "2026-12-15T03:46:51Z")
        self.assertEqual(envelope["observed_at"], record["claim"]["read_at"])
        self.assertEqual(record["observed"]["review_observed_at"], record["claim"]["read_at"])
        self.assertEqual(record["observed"]["source_observed_at"], "2026-12-06T01:56:35Z")
        self.assertNotEqual(envelope["observed_at"], record["observed"]["source_observed_at"])

    def test_each_retained_pin_is_bound(self):
        self.retained()
        original = self.get("request.json")
        for pin in er.PINS:
            with self.subTest(pin=pin):
                altered = copy.deepcopy(original)
                altered["benchmarks"][0]["parameters"][pin] = "0" * 64
                self.put("request.json", altered)
                self.result("DIVERGENT", "RETAINED_SOURCE_PIN_MISMATCH")

    def test_replay_cannot_be_renamed_new_model_execution(self):
        self.retained()
        self.change("binding.json", lambda b: b.update(evaluation_mode="model_execution"))
        self.result("DIVERGENT", "REPLAY_MODE_MISMATCH")

    def test_selected_adapter_is_hashed_never_executed(self):
        self.retained()
        marker = self.root / "executed"
        raw = f"from pathlib import Path\nPath({str(marker)!r}).touch()\n".encode()
        (self.case / "adapter-source.txt").write_bytes(raw)
        self.change("binding.json", lambda b: b["sources"][0].update(adapter_sha256=er.sha(raw)))
        self.result("DIVERGENT", "RETAINED_ADAPTER_DIGEST_MISMATCH")
        self.assertFalse(marker.exists())

    def test_immutable_hf_and_git_are_pinned_references_only(self):
        for kind in ("hf", "git"):
            with self.subTest(kind=kind):
                self.external(kind)
                record, _, _ = self.result("CONSISTENT")
                self.assertEqual(record["observed"]["benchmarks"][0]["source_state"], "PINNED_REFERENCE_ONLY")

    def test_floating_refs_are_uncheckable_not_invalid_syntax(self):
        for kind, key in (("hf", "revision"), ("git", "ref")):
            for value in ("main", "v1.0", "a" * 7):
                with self.subTest(kind=kind, value=value):
                    self.external(kind)
                    self.change("request.json", lambda r: r["benchmarks"][0]["test_data_ref"][kind].update({key: value}))
                    self.change("binding.json", lambda b: b["sources"][0].update({key: value}))
                    record, envelope, _ = self.result("UNCHECKABLE", "IMMUTABLE_REVISION_UNCHECKABLE")
                    self.assertNotIn("DIVERGENT", {f["state"] for f in record["observed"]["checks"]})
                    self.assertEqual(envelope["lifecycle_state"], "UNCHECKABLE")

    def test_missing_required_source_identity_does_not_match_none_to_none(self):
        for kind, key in (("hf", "repo_id"), ("git", "url")):
            with self.subTest(kind=kind):
                self.external(kind)
                self.change("request.json", lambda r: r["benchmarks"][0]["test_data_ref"][kind].pop(key))
                self.change("binding.json", lambda b: b["sources"][0].pop(key))
                self.result("DIVERGENT", "SOURCE_REF_REQUIRED_FIELD")

    def test_source_identity_and_provider_substitution_rejected(self):
        self.external()
        self.change("binding.json", lambda b: b["sources"][0].update(repo_id="different/dataset"))
        self.result("DIVERGENT", "SOURCE_IDENTITY_MISMATCH")
        self.external()
        self.change("request.json", lambda r: r["benchmarks"][0].update(provider_id="other"))
        self.result("DIVERGENT", "PROVIDER_MISMATCH")

    def test_missing_benchmark_identity_cannot_match_an_unnamed_offer(self):
        self.external()
        self.change("request.json", lambda r: r["benchmarks"][0].pop("id"))
        self.change("provider.json", lambda p: p["benchmarks"][0].pop("id"))
        self.result("DIVERGENT", "BENCHMARK_IDENTITY_REQUIRED")

    def test_source_reference_field_types_follow_the_pinned_schema(self):
        self.external()
        self.change("request.json", lambda r: r["benchmarks"][0]["test_data_ref"]["hf"].update(sub_path=42))
        self.change("binding.json", lambda b: b["sources"][0].update(sub_path=42))
        self.result("DIVERGENT", "SOURCE_REF_FIELD_TYPE")

    def test_pvc_name_pattern_and_length_follow_the_pinned_schema(self):
        for name in ("Bad_Name", "a" * 64):
            with self.subTest(name=name):
                self.kaggle()
                self.change("request.json", lambda r: r["benchmarks"][0]["test_data_ref"]["pvc"].update(claim_name=name))
                self.change("binding.json", lambda b: b["sources"][0]["transport"]["pvc"].update(claim_name=name))
                self.result("DIVERGENT", "SOURCE_REF_FIELD_CONSTRAINT")

    def test_hf_mount_is_not_accepted_by_local_backend(self):
        self.external()
        self.change("provider.json", lambda p: p.update(runtime={"local": {"command": "adapter"}}))
        self.change("binding.json", lambda b: b.update(backend="local"))
        self.result("DIVERGENT", "EXTERNAL_DATA_REQUIRES_K8S")

    def test_unknown_backend_remains_unknown(self):
        self.external()
        self.change("binding.json", lambda b: b.update(backend="UNKNOWN"))
        self.result("UNCHECKABLE", "BACKEND_UNKNOWN")

    def test_unknown_provider_remains_unknown_without_claiming_a_control_ran(self):
        self.external()
        self.change("provider.json", lambda p: p.pop("id"))
        record, _, _ = self.result("UNCHECKABLE", "PROVIDER_ID_UNKNOWN")
        self.assertEqual(record["negative_control"]["got"], "NOT_RUN")

    def test_advisory_hints_do_not_supply_missing_benchmark_capability(self):
        self.external(data_type="pre_recorded_data")
        self.change("provider.json", lambda p: (p["benchmarks"][0].pop("metadata"), p.update(agent={"hints": ["Replay is supported"]}, metadata={"test_data": {"accepted_types": ["pre_recorded_data"]}})))
        self.result("UNCHECKABLE", "REPLAY_SUPPORT_UNDECLARED")

    def test_metadata_is_exact_per_benchmark_and_unknown_version_fails_closed(self):
        self.external()
        self.change("provider.json", lambda p: p["benchmarks"][0]["metadata"].update(schema_version=2))
        self.result("UNCHECKABLE", "METADATA_VERSION_UNSUPPORTED")
        self.external()
        self.change("provider.json", lambda p: p["benchmarks"][0].update(id="different"))
        self.result("UNCHECKABLE", "BENCHMARK_SUPPORT_UNKNOWN")

    def test_declared_data_types_are_enforced_for_the_selected_benchmark(self):
        self.external(data_type="pre_recorded_data")
        self.change("provider.json", lambda p: p["benchmarks"][0]["metadata"]["test_data"].update(accepted_types=["data_set"]))
        self.result("DIVERGENT", "BENCHMARK_DATA_TYPE_MISMATCH")

    def test_required_optional_bundled_generated_semantics(self):
        self.external()
        self.change("request.json", lambda r: r["benchmarks"][0].pop("test_data_ref"))
        self.change("binding.json", lambda b: b.update(sources=[]))
        self.result("DIVERGENT", "TEST_DATA_REQUIRED")
        self.change("provider.json", lambda p: p["benchmarks"][0]["metadata"]["test_data"].update(requirement="optional_with_alternatives"))
        self.result("UNCHECKABLE", "ALTERNATIVE_INPUT_UNVERIFIED")
        for requirement in ("bundled", "generated"):
            with self.subTest(requirement=requirement):
                self.external()
                self.change("provider.json", lambda p: p["benchmarks"][0]["metadata"]["test_data"].update(requirement=requirement, accepted_types=[]))
                self.result("DIVERGENT", "EXTERNAL_DATA_NOT_ACCEPTED")
                self.change("request.json", lambda r: r["benchmarks"][0].pop("test_data_ref"))
                self.change("binding.json", lambda b: b.update(sources=[]))
                self.result("CONSISTENT")

    def test_only_all_prerecorded_benchmarks_can_omit_model_url(self):
        self.external(data_type="pre_recorded_data")
        self.change("request.json", lambda r: r["model"].pop("url"))
        self.result("CONSISTENT")
        self.external()
        self.change("request.json", lambda r: r["model"].pop("url"))
        self.result("DIVERGENT", "MODEL_URL_REQUIRED")

    def test_unknown_source_keys_multiple_sources_and_server_resolved_sha_refused(self):
        for mutation, code in (({"kaggle": {}}, "EXACTLY_ONE_SUPPORTED_SOURCE_REQUIRED"),
                               ({"git": {"url": "https://example.org/data.git", "ref": PIN}}, "EXACTLY_ONE_SUPPORTED_SOURCE_REQUIRED"),
                               ({"resolved_sha": PIN}, "SERVER_RESOLVED_SHA_IN_REQUEST")):
            with self.subTest(mutation=mutation):
                self.external()
                self.change("request.json", lambda r: r["benchmarks"][0]["test_data_ref"].update(mutation))
                self.result("DIVERGENT", code)

    def kaggle(self):
        self.external(data_type="pre_recorded_data")
        transport = {"pvc": {"claim_name": "fixture-data", "sub_path": "frozen-output"}}
        raw = b'{"fixture":"synthetic retained output; no model was run"}\n'
        (self.case / "output.jsonl").write_bytes(raw)
        self.put("version.json", {"ref": "example/kernel", "scriptVersionId": 42, "versionNumber": 3})
        source = {"connector": "kaggle-community-cells", "url": "https://www.kaggle.com/code/example/kernel"}
        subject = {"kind": "model", "id": "fixture:example/model#example", "revision": None}
        envelope = {"schema": ce.SCHEMA, "source": source, "subject": subject, "measurement_kind": "model-comparison",
                    "artifact": {"sha256": er.sha(raw), "bytes": len(raw), "path": "output.jsonl"},
                    "observed_at": "2026-12-15T03:24:40Z", "license": "UNCHECKABLE",
                    "provenance": {"producer": "test fixture", "producer_revision": "UNCHECKABLE"},
                    "lifecycle_state": "QUARANTINED", "measurement": None, "error": None,
                    "idempotency_key": ce.idempotency_key(source, subject, "model-comparison", er.sha(raw)), "writes_board": False}
        self.put("source-envelope.json", envelope)
        self.change("request.json", lambda r: r["benchmarks"][0].update(test_data_ref={**transport, "type": "pre_recorded_data"}))
        bound = {"benchmark_index": 0, "kind": "kaggle_output", "transport": transport,
                 "artifact_path": "output.jsonl", "artifact_sha256": er.sha(raw),
                 "ref": "example/kernel", "version": 42, "version_metadata_path": "version.json",
                 "version_pointer": "/scriptVersionId", "ref_pointer": "/ref", "envelope_path": "source-envelope.json"}
        self.change("binding.json", lambda b: b.update(sources=[bound]))

    def test_versioned_kaggle_bytes_and_reported_quarantine_are_preserved(self):
        self.kaggle()
        record, envelope, _ = self.result("CONSISTENT")
        row = record["observed"]["benchmarks"][0]
        self.assertEqual(row["version_pointer"], "/scriptVersionId")
        self.assertEqual(row["version"], 42)
        self.assertEqual(row["reported_source_lifecycle"], "QUARANTINED")
        self.assertNotIn("source_admission", row)
        self.assertEqual(envelope["lifecycle_state"], "QUARANTINED")

    def test_kaggle_version_fields_and_output_bytes_cannot_be_swapped(self):
        self.kaggle()
        self.change("binding.json", lambda b: b["sources"][0].update(version_pointer="/versionNumber"))
        self.result("DIVERGENT", "KAGGLE_VERSION_BINDING_MISMATCH")
        self.kaggle()
        (self.case / "output.jsonl").write_bytes(b'changed\n')
        self.result("DIVERGENT", "STAGED_BYTES_MISMATCH")
        self.kaggle()
        self.change("binding.json", lambda b: b["sources"][0].pop("version"))
        self.result("UNCHECKABLE", "KAGGLE_VERSION_UNCHECKABLE")

    def test_staging_path_and_provider_shape_fail_closed(self):
        self.kaggle()
        self.change("binding.json", lambda b: b["sources"][0].update(artifact_path="../outside"))
        self.result("UNCHECKABLE", "STAGED_SOURCE_UNAVAILABLE")
        self.external()
        self.change("provider.json", lambda p: p.update(runtime="local"))
        with self.assertRaises(er.InputRefused):
            er.assess(self.case)

    def test_reported_ready_does_not_establish_operational_readiness(self):
        self.external()
        self.change("binding.json", lambda b: b.update(operational_readiness="READY"))
        self.result("CONSISTENT")

    def test_contract_tampering_and_duplicate_json_keys_refused(self):
        self.retained()
        altered = self.root / "contract.json"
        altered.write_bytes(er.CONTRACT.read_bytes() + b" ")
        with self.assertRaises(er.InputRefused):
            er.assess(self.case, altered)
        (self.case / "provider.json").write_bytes(b'{"runtime":{},"runtime":{}}')
        with self.assertRaises(er.InputRefused):
            er.assess(self.case)

    def test_cli_is_repeatable_and_does_not_overwrite_a_prior_record(self):
        self.retained()
        outs = [self.root / "out1", self.root / "out2"]
        for out in outs:
            result = subprocess.run([sys.executable, "-B", str(HERE / "evalhub_request.py"), "--case", str(self.case), "--out", str(out)], capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((outs[0] / er.EVENT_FILE).read_bytes(), (outs[1] / er.EVENT_FILE).read_bytes())
        old = (outs[0] / er.EVENT_FILE).read_bytes()
        result = subprocess.run([sys.executable, "-B", str(HERE / "evalhub_request.py"), "--case", str(self.case), "--out", str(outs[0])], capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual((outs[0] / er.EVENT_FILE).read_bytes(), old)


if __name__ == "__main__":
    unittest.main()
