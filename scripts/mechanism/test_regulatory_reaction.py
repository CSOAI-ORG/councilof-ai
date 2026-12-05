import json
import unittest
from copy import deepcopy
from regulatory_reaction import CHANGED, MATCH, MISSING, ROOT, project


class RegulatoryReactionTest(unittest.TestCase):
    def setUp(self):
        frozen = json.loads((ROOT / "public/interop/frozen-provision-hashes.json").read_bytes())
        self.key = "32024R1689:50"
        self.report = {
            "schema": "csoai.frozen-live-comparison/1", "observed_at": "2026-11-29T03:00:00Z",
            "normaliser_version": frozen["normaliser_version"], "corpus_root": frozen["corpus_root"],
            "by_provision": {key: {"frozen_sha256": old, "capture": None, "comparison": MISSING}
                             for key, old in frozen["anchors"].items()},
        }
        self.row = self.report["by_provision"][self.key]
        self.row.update({"comparison": CHANGED, "capture": {"source_sha256": "c" * 64,
                         "source_url": "https://example.org/regulation", "source_version": "fixture-1",
                         "normaliser_version": frozen["normaliser_version"], "normalised_sha256": "d" * 64,
                         "fetched_at": self.report["observed_at"]}})

    def run_snapshot(self):
        return project(json.dumps(self.report).encode())

    def test_changed_routes_and_local_replay(self):
        r = self.run_snapshot()
        self.assertEqual(r["comparison_counts"], {CHANGED: 1, MISSING: 416})
        self.assertEqual(len(r["source_recovery_required"]), 416)
        self.assertEqual(len(r["review_requests"]), 1)
        review = r["review_requests"][0]
        self.assertIn("provenance", review["related_gspc_axes"])
        self.assertEqual(review["mapped_predicates"], ["art50-marking-evidence"])
        self.assertEqual(review["simulation"]["isolated_meok_cache"],
                         {"invalidated": 1, "dependent_result": "FRESH_RESULT",
                          "unrelated_result": "REUSED_RESULT"})
        twin = review["simulation"]["assurance_fault_twin"]
        self.assertFalse(twin["hold"]["effect_in_simulation"])
        self.assertTrue(twin["proceed_with_stale_instrument"]["effect_in_simulation"])
        self.assertFalse(r["human_decision_recorded"])
        self.assertFalse(r["correction_issued"])

    def test_idempotent_request_and_changed_source_bytes(self):
        receipt = self.run_snapshot()
        self.assertEqual(self.run_snapshot(), receipt)
        original_id = receipt["review_requests"][0]["request_id"]
        self.report["observed_at"] = self.row["capture"]["fetched_at"] = "2026-11-29T04:00:00Z"
        later = self.run_snapshot()
        self.assertEqual(later["review_requests"][0]["request_id"], original_id)
        self.assertNotEqual(later["comparison_sha256"], receipt["comparison_sha256"])
        self.row["capture"]["normalised_sha256"] = "e" * 64
        self.assertNotEqual(self.run_snapshot()["review_requests"][0]["request_id"], original_id)

    def test_match_and_unavailable_do_not_enqueue_change(self):
        self.row["comparison"] = MATCH
        self.row["capture"]["normalised_sha256"] = self.row["frozen_sha256"]
        self.assertEqual(self.run_snapshot()["review_requests"], [])
        self.row.update({"capture": None, "comparison": MISSING})
        r = self.run_snapshot()
        self.assertEqual(r["review_requests"], [])
        self.assertEqual(len(r["source_recovery_required"]), 417)

    def test_verified_spine_queue_requires_complete_retained_bytes(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from regulatory_reaction import digest, upstream_work

        with TemporaryDirectory() as working_dir:
            directory = Path(working_dir)
            def pin(data):
                key = digest(data)
                (directory / key).write_bytes(data)
                return key

            rows = [{"provision_id": "EX:1", "current_law_class": "AMENDED",
                     "instrument_id": "EX-LAW", "jurisdiction": "EX", "v3_sha256": "f" * 64},
                    {"provision_id": "EX:2", "current_law_class": "PINNED_NOT_CHECKED",
                     "instrument_id": "EX-LAW", "jurisdiction": "EX"}]
            rows_pin = pin(b"\n".join(json.dumps(row).encode() for row in rows))
            stale_pin = pin(b'{"obligation_id":"EX:1#1","provision_id":"EX:1"}\n')
            classes = {"AMENDED": 1, "PINNED_NOT_CHECKED": 1}
            report = {"root_v1_matches_frozen": True, "generated_at": "2026-11-28T00:00:00Z", "counts": {"current_law_class": classes,
                      "provisions": 2, "agent_rows_stale_amended": 1},
                      "files_sha256": {"provision_state.jsonl": rows_pin, "stale_drafts.jsonl": stale_pin}}
            summary = {"state": "UPSTREAM_OBSERVATION_VERIFIED", "authority": "REVIEW_BRANCH_DATA",
                       "commit": "e" * 40, "report_sha256": pin(json.dumps(report).encode()),
                       "rows_sha256": rows_pin, "provisions": 2, "jurisdiction_codes": 1, "instrument_ids": 1,
                       "generated_at": report["generated_at"], "upstream_classes": classes}
            result = upstream_work(summary, directory, [])
            self.assertEqual(result["stale_drafts_reviewable"], 1)
            self.assertEqual(len(result["review_requests"]), 1)
            self.assertEqual(result["review_requests"][0]["stale_draft_ids"], ["EX:1#1"])
            self.assertFalse(result["review_requests"][0]["enactment_verified"])
            self.assertEqual(result, upstream_work(summary, directory, []))
            interrupted = upstream_work({**summary, "stale_draft_state": "UNAVAILABLE"}, directory, [])
            self.assertIsNone(interrupted["stale_drafts_reviewable"])
            with self.assertRaises(ValueError):
                upstream_work({**summary, "provisions": 3}, directory, [])
            (directory / rows_pin).write_bytes(b"substituted")
            with self.assertRaises(ValueError):
                upstream_work(summary, directory, [])

    def test_reject_relabelled_or_partial_report(self):
        baseline = deepcopy(self.report)
        for state in [MATCH, MISSING]:
            self.row["comparison"] = state
            with self.assertRaises(ValueError):
                self.run_snapshot()
        self.report = deepcopy(baseline)
        del self.report["by_provision"][self.key]
        with self.assertRaises(ValueError):
            self.run_snapshot()
        self.report = deepcopy(baseline)
        self.report["by_provision"][self.key]["frozen_sha256"] = "c" * 64
        with self.assertRaises(ValueError):
            self.run_snapshot()


if __name__ == "__main__":
    unittest.main()
