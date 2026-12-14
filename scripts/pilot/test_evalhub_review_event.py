import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("review_export", HERE / "evalhub-review-event.py")
EXPORT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(EXPORT)


def fixture(run_state="completed", export_state="completed"):
    encode = lambda value: json.dumps(value, separators=(",", ":")).encode()
    job_id = "synthetic-evaluation-job"
    model = {"name": "synthetic-model"}
    config = [{"id": "synthetic-task", "provider_id": "fixture", "parameters": {"num_examples": 2}}]
    result = {"id": "synthetic-task", "provider_id": "fixture", "status": "completed", "metrics": {"fixture_value": 0.5}}
    card = encode({"metadata": {"evaluation_job_id": job_id}, "context": {"model": model, "benchmarks": config},
                   "results": {"status": {"state": run_state}, "benchmarks": [result]}})
    manifest = encode({"schemaVersion": 2, "mediaType": "application/vnd.oci.image.manifest.v1+json",
                       "annotations": {"evaluation_job_id": job_id}, "layers": [{"mediaType": "application/vnd.eval-hub.evaluation-card.v1+json",
                       "digest": "sha256:" + EXPORT.sha(card), "size": len(card)}]})
    job = encode({"resource": {"id": job_id}, "model": model, "benchmarks": config,
                  "status": {"state": run_state, "benchmarks": [{"id": "synthetic-task", "provider_id": "fixture", "benchmark_index": 0, "status": "completed"}]},
                  "results": {"benchmarks": [{**result, "benchmark_index": 0}], "oci": {"status": {"state": export_state}, "evaluation_card": {"oci_digest": "sha256:" + EXPORT.sha(manifest)}}}})
    records = {"job_status": job, "manifest": manifest, "card": card}
    appraisal = {"schema": "csoai.evalhub-oci-appraisal/0.1", "jobId": job_id,
                 "reportedRunState": run_state, "reportedExportState": export_state, "evidenceState": "MATCHED_EXPORT",
                 "manifestDigest": "sha256:" + EXPORT.sha(manifest), "cardDigest": "sha256:" + EXPORT.sha(card),
                 "disposition": "REVIEW_ONLY", "releaseAuthority": "NOT_ESTABLISHED", "runtimeAttestation": "NOT_EVALUATED"}
    return job_id, records, appraisal


class ExportTests(unittest.TestCase):
    def event(self, job_id, records, appraisal):
        return EXPORT.build_event(job_id, records, appraisal, "2026-12-14T00:00:00Z", "SYNTHETIC_CONTRACT_FIXTURE")

    def test_matched_export_is_partial_unsigned_and_unscored(self):
        event = self.event(*fixture())
        self.assertEqual(EXPORT.EVENT.validate(event), [])
        self.assertEqual(event["state"], "PARTIAL")
        self.assertIsNone(event["signature"])
        self.assertIsNone(event["value"])
        self.assertFalse(event["observed"]["execution_allowed"])
        self.assertNotIn("fixture_value", json.dumps(event))

    def test_partial_run_stays_partial(self):
        event = self.event(*fixture("partially_failed"))
        self.assertEqual(event["observed"]["appraisal"]["reportedRunState"], "partially_failed")
        self.assertEqual(event["state"], "PARTIAL")

    def test_missing_and_changed_bytes_cannot_be_matched(self):
        job_id, records, appraisal = fixture()
        for changed in ({**records, "card": None}, {**records, "card": records["card"] + b"\n"}):
            with self.assertRaises(ValueError):
                self.event(job_id, changed, appraisal)

    def test_failed_export_keeps_completed_run_and_hold(self):
        job_id, records, appraisal = fixture(export_state="failed")
        appraisal.update(evidenceState="EXPORT_FAILED", disposition="HOLD", manifestDigest=None, cardDigest=None)
        event = self.event(job_id, records, appraisal)
        self.assertEqual(event["state"], "UNCHECKABLE")
        self.assertEqual(event["observed"]["appraisal"]["reportedRunState"], "completed")
        self.assertEqual(event["observed"]["appraisal"]["disposition"], "HOLD")

    def test_wrong_identity_schema_authority_and_incomplete_run_are_refused(self):
        job_id, records, appraisal = fixture()
        for change in ({"jobId": "other-job"}, {"schema": "future-schema"}, {"releaseAuthority": "APPROVED"},
                       {"runtimeAttestation": "VERIFIED"}, {"reportedRunState": "running"}, {"disposition": "APPROVED"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.event(job_id, records, {**appraisal, **change})

    def test_new_source_bytes_change_event_identity(self):
        job_id, records, appraisal = fixture()
        old = self.event(job_id, records, appraisal)
        new = self.event(job_id, {**records, "job_status": records["job_status"] + b"\n"}, appraisal)
        self.assertNotEqual(old["event_id"], new["event_id"])

    def test_unpinned_receiver_is_refused_before_execution(self):
        with tempfile.TemporaryDirectory() as path:
            with self.assertRaisesRegex(ValueError, "Pinned receiver source mismatch"):
                EXPORT.checked_receiver(path)

    def test_committed_fixture_matches_current_python_canonical_projection(self):
        event = self.event(*fixture())
        retained = EXPORT.ROOT / "packages/council-panel/fixtures/evaluation-evidence.json"
        self.assertEqual(retained.read_bytes(), EXPORT.EVENT.jcs(event) + b"\n")

    def test_nonmatched_appraisal_digests_still_bind_the_supplied_bytes(self):
        job_id, records, appraisal = fixture()
        appraisal.update(evidenceState="INTEGRITY_MISMATCH", disposition="HOLD")
        for key in ("manifestDigest", "cardDigest"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.event(job_id, records, {**appraisal, key: "sha256:" + "0" * 64})

    def test_observation_time_normalizes_to_the_browser_contract(self):
        for supplied in ("2026-12-14 00:00:00+00:00", "2026-12-14T02:00:00+02:00"):
            event = EXPORT.build_event(*fixture(), supplied, "SYNTHETIC_CONTRACT_FIXTURE")
            self.assertEqual(event["claim"]["read_at"], "2026-12-14T00:00:00Z")
        with self.assertRaisesRegex(ValueError, "timezone"):
            EXPORT.build_event(*fixture(), "2026-12-14T00:00:00", "SYNTHETIC_CONTRACT_FIXTURE")

    @unittest.skipUnless(os.environ.get("GSPC_EVALHUB_RECEIVER"), "Set GSPC_EVALHUB_RECEIVER to the pinned PR24 edge-receiver for integration replay")
    def test_actual_pinned_receiver_preserves_native_failure_modes(self):
        receiver = os.environ["GSPC_EVALHUB_RECEIVER"]
        job_id, records, _ = fixture()
        cases = [
            (records, "MATCHED_EXPORT"),
            ({**records, "card": records["card"] + b"\n"}, "INTEGRITY_MISMATCH"),
            ({**records, "card": None}, "ARTIFACT_UNAVAILABLE"),
            (fixture(run_state="running")[1], "RUN_NOT_FINAL"),
            (fixture(export_state="failed")[1], "EXPORT_FAILED"),
        ]
        for retained, expected in cases:
            with self.subTest(expected=expected):
                result = EXPORT.appraise(receiver, job_id, retained)
                self.assertEqual(result["evidenceState"], expected)
                event = self.event(job_id, retained, result)
                self.assertFalse(event["observed"]["execution_allowed"])
                self.assertIsNone(event["value"])


if __name__ == "__main__":
    unittest.main()
