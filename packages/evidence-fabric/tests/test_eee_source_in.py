# SPDX-License-Identifier: Apache-2.0
"""Offline synthetic controls for source observations, not model evaluations."""
from contextlib import redirect_stderr, redirect_stdout
import copy
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

FABRIC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FABRIC / "ingest"))
import eee_source_in as S  # noqa: E402

T1, T2 = "2020-01-01T00:00:00Z", "2020-01-02T00:00:00Z"


def row(path, oid="a", **extra):
    return {"path": path, "oid": oid * 40, "size": 42, "lfs": False, **extra}


class EeeSourceObservation(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.sequence = 0

    def manifest(self, rows, *, commit="a" * 40, when=T1, **metadata):
        self.sequence += 1
        directory = self.root / str(self.sequence)
        directory.mkdir()
        body = b"".join(json.dumps(r, sort_keys=True).encode() + b"\n" for r in sorted(rows, key=lambda r: r["path"]))
        path = directory / "manifest.jsonl.gz"
        path.write_bytes(gzip.compress(body, mtime=0))
        meta = {"schema": "csoai.hf-freeze/0.1", "repo": S.C.SOURCE, "prefix": "data/",
                "commit": commit, "frozen_at": when, "n_files": len(rows),
                "body_sha256": hashlib.sha256(body).hexdigest(), **metadata}
        path.with_name("manifest.meta.json").write_text(json.dumps(meta))
        return path

    def pair(self, left, right, **kwargs):
        return (self.manifest(left), self.manifest(right, commit="b" * 40, when=T2, **kwargs))

    def advice(self, left, right, **kwargs):
        event, _ = S.observe(*self.pair(left, right), **kwargs)
        return event["observed"]["impact_advice"]

    def cli(self, before, after, output, *extra):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = S.main(["--before", str(before), "--after", str(after), "--out", str(output), *extra])
        return code, stdout.getvalue(), stderr.getvalue()

    def test_unchanged_observation_has_no_candidates_no_renewal_and_recorded_old_time(self):
        rows = [row("data/a.json"), row("data/a_samples.jsonl"), row("data/notes.md")]
        before = self.manifest(rows)
        after = self.manifest(rows, when=T2)
        event, delta = S.observe(before, after)
        obs = event["observed"]
        self.assertEqual(event["state"], "PARTIAL")
        self.assertIsNone(event["value"])
        self.assertIsNone(event["signature"])
        self.assertEqual(event["negative_control"]["got"], "NOT_RUN")
        self.assertEqual(event["claim"]["read_at"], T2)
        self.assertEqual(obs["read_at"], T2)
        self.assertEqual(obs["source_change_state"], "NO_SOURCE_PIN_DIFFERENCES")
        self.assertEqual(obs["impact_advice"]["total"], 0)
        self.assertEqual(obs["impact_advice"]["all_affected_metadata_sha256"], hashlib.sha256(b"").hexdigest())
        self.assertEqual(delta["all_files"]["unchanged"], 3)
        self.assertEqual(obs["model_execution"], "NOT_REQUESTED")
        self.assertEqual(obs["claim_validity"], "NOT_RENEWED")
        self.assertEqual(obs["producer_authentication"], "NOT_ESTABLISHED")
        self.assertEqual(obs["impact_advice"]["external_claim_dependency_registry"], "NOT_ESTABLISHED")
        self.assertEqual(S.E.compute_event_id(event), event["event_id"])

    def test_records_sidecars_and_other_files_are_distinct_and_same_owner_deduplicates(self):
        left = [row("data/a.json"), row("data/a_samples.jsonl"), row("data/b.json"),
                row("data/b_samples.jsonl"), row("data/c.json"), row("data/c_samples.jsonl"),
                row("data/stay.json"), row("data/notes.md")]
        right = [row("data/a.json", "c"), row("data/a_samples.jsonl", "c"),
                 row("data/c.json"), row("data/c_samples.jsonl", "c"),
                 row("data/d.json"), row("data/d_samples.jsonl"), row("data/stay.json"),
                 row("data/orphan_samples.jsonl"), row("data/notes.md", "c")]
        event, delta = S.observe(*self.pair(left, right))
        advice = event["observed"]["impact_advice"]
        self.assertEqual(advice["counts"], {"ARITHMETIC_REVIEW_REQUIRED": 3,
                         "REMOVAL_REVIEW_REQUIRED": 1, "MAPPING_HOLD": 2})
        self.assertEqual(len({r["target_ref"] for r in advice["details"]}), 6)
        self.assertEqual(delta["records"], {"n_t1": 4, "n_t2": 4, "added": 1, "removed": 1, "changed": 1, "unchanged": 2})
        self.assertEqual(delta["sidecars"], {"n_t1": 3, "n_t2": 4, "added": 2, "removed": 1, "changed": 2, "unchanged": 0})
        self.assertEqual(event["observed"]["file_pin_delta"]["other_files"]["changed"], 1)
        self.assertEqual(event["observed"]["inventory"]["t2"]["paired_record_paths"], 3)
        self.assertEqual(event["observed"]["inventory"]["t2"]["orphan_sidecar_paths"], 1)

    def test_sidecar_only_addition_change_or_removal_requires_one_arithmetic_review(self):
        for a, b in ((None, row("data/a_samples.jsonl")),
                     (row("data/a_samples.jsonl"), row("data/a_samples.jsonl", "b")),
                     (row("data/a_samples.jsonl"), None)):
            with self.subTest(before=a, after=b):
                event, delta = S.observe(*self.pair([row("data/a.json")] + ([a] if a else []),
                                                  [row("data/a.json")] + ([b] if b else [])))
                advice = event["observed"]["impact_advice"]
                self.assertEqual(advice["total"], 1)
                self.assertEqual(advice["counts"]["ARITHMETIC_REVIEW_REQUIRED"], 1)
                self.assertEqual(advice["details"][0]["record"]["pin_change"], "UNCHANGED")
                self.assertEqual(delta["records"]["changed"], 0)
                producer = event["observed"]["capsule_producer"]
                self.assertFalse(producer["changed_by_this_observation"])
                self.assertEqual(producer["existing_correction"], "https://github.com/CSOAI-ORG/councilof-ai/pull/5268")

    def test_removed_record_with_retained_sidecar_requires_removal_and_mapping_hold(self):
        advice = self.advice([row("data/a.json"), row("data/a_samples.jsonl")], [row("data/a_samples.jsonl")])
        self.assertEqual(advice["counts"], {"ARITHMETIC_REVIEW_REQUIRED": 0,
                         "REMOVAL_REVIEW_REQUIRED": 1, "MAPPING_HOLD": 1})
        hold = next(r for r in advice["details"] if r["action"] == "MAPPING_HOLD")
        self.assertEqual(hold["source"]["pin_change"], "UNCHANGED")
        self.assertEqual(hold["reason"], "OWNER_RECORD_ABSENT_FROM_CANDIDATE")

    def test_absent_sidecar_is_not_reported_as_added(self):
        advice = self.advice([row("data/a.json")], [row("data/a.json", "b")])
        sidecar = advice["details"][0]["sidecar"]
        self.assertEqual(sidecar["pin_change"], "ABSENT")
        self.assertFalse(sidecar["content_id_changed"])
        self.assertIsNone(sidecar["before_pin"])
        self.assertIsNone(sidecar["after_pin"])

    def test_similar_but_not_exact_owner_and_unknown_files_stay_mapping_holds(self):
        advice = self.advice([row("data/a.json"), row("data/old.txt"), row("data/lost_samples.jsonl")],
                             [row("data/a.json"), row("data/A_samples.jsonl"), row("data/new.jsonl")])
        self.assertEqual(advice["counts"]["ARITHMETIC_REVIEW_REQUIRED"], 0)
        self.assertEqual(advice["counts"]["MAPPING_HOLD"], 4)
        self.assertEqual({r["action"] for r in advice["details"]}, {"MAPPING_HOLD"})
        self.assertEqual(advice["review_recipient"], "NOT_ESTABLISHED")
        self.assertEqual(advice["execution_authority"], "NONE")

    def test_full_pin_metadata_changes_are_visible_without_rewriting_legacy_oid_counts(self):
        event, delta = S.observe(*self.pair([row("data/a.json")], [row("data/a.json", size=43)]))
        self.assertEqual(delta["state"], "NO_SOURCE_FILE_CHANGES")
        self.assertEqual(delta["records"]["changed"], 0)
        self.assertEqual(event["observed"]["file_pin_delta"]["records"]["changed"], 1)
        self.assertEqual(event["observed"]["impact_advice"]["total"], 1)

    def test_details_are_bounded_deterministic_and_digest_covers_omitted_metadata(self):
        left = [row(f"data/{i:04}.json") for i in range(510)]
        right = [row(f"data/{i:04}.json", "b") for i in range(510)]
        before, after = self.pair(left, right)
        outputs = [S.observe(before, after, detail_limit=limit)[0]["observed"]["impact_advice"]
                   for limit in (0, 1, 100, 500)]
        self.assertEqual(len({a["all_affected_metadata_sha256"] for a in outputs}), 1)
        for advice, limit in zip(outputs, (0, 1, 100, 500)):
            self.assertEqual(advice["total"], 510)
            self.assertEqual(advice["details_retained"], limit)
            self.assertEqual(advice["details_omitted"], 510 - limit)
            self.assertTrue(advice["details_truncated"])
            self.assertEqual(advice["details"], outputs[-1]["details"][:limit])
        self.assertEqual(S.observe(before, after)[0]["observed"]["impact_advice"], outputs[2])
        omitted_path = next(r["path"] for r in right if S.path_ref(r["path"]) != outputs[1]["details"][0]["target_ref"])
        modified = [{**r, "size": 43} if r["path"] == omitted_path else r for r in right]
        changed = S.observe(before, self.manifest(modified, commit="c" * 40, when=T2), detail_limit=1)[0]["observed"]["impact_advice"]
        self.assertEqual(changed["details"], outputs[1]["details"])
        self.assertNotEqual(changed["all_affected_metadata_sha256"], outputs[1]["all_affected_metadata_sha256"])

    def test_full_metadata_digest_can_be_independently_recomputed(self):
        advice = self.advice([row("data/a.json"), row("data/orphan_samples.jsonl")],
                             [row("data/a.json", "b"), row("data/orphan_samples.jsonl", "b")])
        raw = b"".join(S.E.jcs(r) + b"\n" for r in sorted(advice["details"], key=lambda r: r["target_ref"]))
        self.assertEqual(hashlib.sha256(raw).hexdigest(), advice["all_affected_metadata_sha256"])

    def test_invalid_detail_limits_are_refused_before_input_read(self):
        for limit in (-1, 501, True, 1.5, "1"):
            with self.subTest(limit=limit), patch.object(S.C, "manifest_comparison") as read:
                with self.assertRaises(ValueError):
                    S.observe("unused", "unused", detail_limit=limit)
                read.assert_not_called()

    def test_only_fixed_pin_fields_and_hashes_leave_input_boundary(self):
        marker = "SYNTHETIC_PRIVATE_TEXT_DO_NOT_PROPAGATE"
        left = [row(f"data/{marker}.json", hidden=marker)]
        right = [row(f"data/{marker}.json", "b", hidden=marker)]
        before, after = self.pair(left, right, operator_note=marker, source_verification="VERIFIES")
        event, _ = S.observe(before, after)
        documents = S.packet(event)
        for document in documents.values():
            self.assertNotIn(marker, document)
            self.assertNotIn("VERIFIES", document)
            self.assertNotIn(str(self.root), document)
        detail = event["observed"]["impact_advice"]["details"][0]
        self.assertEqual(set(detail["record"]["before_pin"]), {"oid", "size", "lfs"})
        self.assertEqual(detail["target_ref"], S.path_ref(left[0]["path"]))

    def test_each_manifest_and_metadata_is_loaded_once_without_network_or_execution(self):
        before, after = self.pair([row("data/a.json")], [row("data/a.json", "b")])
        with patch.object(S.C, "_read_regular", wraps=S.C._read_regular) as read, \
                patch.object(S.C, "api", side_effect=AssertionError("network forbidden")), \
                patch("socket.create_connection", side_effect=AssertionError("network forbidden")), \
                patch("subprocess.run", side_effect=AssertionError("dispatch forbidden")):
            S.observe(before, after)
        self.assertEqual(read.call_count, 4)
        self.assertEqual({call.args[0] for call in read.call_args_list},
                         {before, after, before.with_name("manifest.meta.json"), after.with_name("manifest.meta.json")})

    def test_reversed_time_and_same_revision_contradictory_pins_are_refused(self):
        before = self.manifest([row("data/a.json")], when=T2)
        earlier = self.manifest([row("data/a.json")], when=T1)
        with self.assertRaisesRegex(ValueError, "reversed"):
            S.observe(before, earlier)
        for changed in (row("data/a.json", "b"), row("data/a.json", size=43), row("data/other.json")):
            with self.subTest(changed=changed):
                after = self.manifest([changed], when=T2)
                with self.assertRaisesRegex(ValueError, "contradictory"):
                    S.observe(before, after)

    def test_identical_revision_pins_may_have_different_serialized_metadata_without_freshness_upgrade(self):
        before = self.manifest([row("data/a.json", note="first")])
        after = self.manifest([row("data/a.json", note="second")])
        event, delta = S.observe(before, after)
        self.assertFalse(delta["manifest_body_equal"])
        self.assertEqual(event["observed"]["impact_advice"]["total"], 0)
        self.assertEqual(event["claim"]["read_at"], T1)

    def test_invalid_source_digest_count_or_row_is_refused_before_retention(self):
        before = self.manifest([row("data/a.json")])
        invalid = [self.manifest([row("data/a.json")], repo="someone/else"),
                   self.manifest([row("data/a.json")], body_sha256="0" * 64),
                   self.manifest([row("data/a.json")], n_files=2),
                   self.manifest([row("data/../bad.json")]),
                   self.manifest([row("data/a.json"), row("data/a.json")]),
                   self.manifest([row("data/a.json", size=True)]),
                   self.manifest([row("data/a.json")], when="not-a-time")]
        for after in invalid:
            with self.subTest(source=after):
                out = self.root / "refused"
                code, stdout, stderr = self.cli(before, after, out)
                self.assertEqual(code, 2)
                self.assertEqual(stdout, "")
                self.assertTrue(stderr.startswith("UNMEASURED:"))
                self.assertNotIn(str(self.root), stderr)
                self.assertFalse(out.exists())

    def test_symlinks_nonregular_files_and_compressed_limits_fail_without_raw_error(self):
        before = self.manifest([row("data/a.json")])
        for kind in ("symlink", "directory", "fifo"):
            with self.subTest(kind=kind):
                directory = self.root / kind
                directory.mkdir()
                path = directory / "manifest.jsonl.gz"
                if kind == "symlink":
                    path.symlink_to(before)
                elif kind == "directory":
                    path.mkdir()
                else:
                    os.mkfifo(path)
                code, stdout, stderr = self.cli(before, path, self.root / "refused")
                self.assertEqual((code, stdout), (2, ""))
                self.assertNotIn(str(self.root), stderr)
        with patch.object(S.C, "MAX_ZIP", 1):
            self.assertEqual(self.cli(before, before, self.root / "refused")[0], 2)

    def test_packet_uses_current_schemas_registry_and_no_measured_carrier_score(self):
        event, _ = S.observe(*self.pair([row("data/a.json")], [row("data/a.json", "b")]))
        documents = S.packet(event)
        acceptance = json.loads(documents["validation.json"])
        self.assertEqual(acceptance["event_json_schema"], "VALIDATED")
        self.assertEqual(acceptance["ocsf_json_schema"], "VALIDATED")
        self.assertEqual(acceptance["otel_semantic_registry_subset"], "VALIDATED")
        self.assertEqual(acceptance["live_receiver_acceptance"], "NOT_ESTABLISHED")
        for name, pin in acceptance["files"].items():
            raw = documents[name].encode()
            self.assertEqual(pin, {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
        otel = json.loads(documents["otel.json"])
        record = otel["resourceLogs"][0]["scopeLogs"][0]["logRecords"][0]
        self.assertEqual(record["timeUnixNano"], record["observedTimeUnixNano"])
        self.assertNotIn("gen_ai.evaluation.score.value", documents["otel.json"])
        self.assertEqual(json.loads(documents["ocsf.json"])["status_detail"], "PARTIAL")
        S.check_otel(otel)

    def test_otel_semantic_check_rejects_wrong_name_missing_required_duplicate_and_numeric_score(self):
        event, _ = S.observe(*self.pair([row("data/a.json")], [row("data/a.json")]))
        original = json.loads(S.packet(event)["otel.json"])
        for mutation in ("name", "required", "duplicate", "numeric", "wrong_type"):
            with self.subTest(mutation=mutation):
                document = copy.deepcopy(original)
                record = document["resourceLogs"][0]["scopeLogs"][0]["logRecords"][0]
                if mutation == "name":
                    record["eventName"] = "invented"
                elif mutation == "required":
                    record["attributes"] = [a for a in record["attributes"] if a["key"] != "gen_ai.evaluation.name"]
                elif mutation == "duplicate":
                    record["attributes"].append(record["attributes"][0])
                elif mutation == "numeric":
                    record["attributes"].append({"key": "gen_ai.evaluation.score.value", "value": {"doubleValue": 1.0}})
                else:
                    next(a for a in record["attributes"] if a["key"] == "gen_ai.evaluation.name")["value"] = {"intValue": "1"}
                with self.assertRaises(ValueError):
                    S.check_otel(document)

    def test_cli_retains_generated_summary_and_exact_legacy_delta_and_never_overwrites(self):
        before, after = self.pair([row("data/a.json")], [row("data/a.json", "b")])
        output, delta_path = self.root / "packet", self.root / "delta.json"
        code, stdout, stderr = self.cli(before, after, output, "--delta-receipt", str(delta_path))
        self.assertEqual((code, stderr), (0, ""))
        event = json.loads((output / "events.jsonl").read_text())
        self.assertEqual(json.loads(stdout)["event_id"], event["event_id"])
        self.assertEqual((output / "summary.md").read_text(), S.summary(event))
        self.assertEqual(delta_path.read_text(), json.dumps(S.C.delta_receipt(before, after), indent=2, sort_keys=True) + "\n")
        retained = {p.name: p.read_bytes() for p in output.iterdir()}
        self.assertEqual(self.cli(before, after, output)[0], 3)
        self.assertEqual(self.cli(before, after, self.root / "second", "--delta-receipt", str(delta_path))[0], 3)
        self.assertFalse((self.root / "second").exists())
        self.assertEqual(retained, {p.name: p.read_bytes() for p in output.iterdir()})

    def test_cli_schema_failures_and_argument_errors_are_bounded(self):
        import jsonschema
        before, after = self.pair([row("data/a.json")], [row("data/a.json")])
        marker = "SYNTHETIC_PRIVATE_FAILURE_TEXT"
        with patch("jsonschema.validate", side_effect=jsonschema.ValidationError(marker)):
            code, stdout, stderr = self.cli(before, after, self.root / "refused")
        self.assertEqual((code, stdout), (2, ""))
        self.assertNotIn(marker, stderr)
        self.assertFalse((self.root / "refused").exists())
        err = io.StringIO()
        with redirect_stderr(err), self.assertRaises(SystemExit) as caught:
            S.main(["--detail-limit", marker])
        self.assertEqual(caught.exception.code, 2)
        self.assertNotIn(marker, err.getvalue())


if __name__ == "__main__":
    unittest.main()
