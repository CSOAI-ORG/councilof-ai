"""Regression tests for source evidence routing and replay."""
import unittest
from copy import deepcopy

from change_handoff import build
from render_openshift_job import CONFIG_MAP_BUDGET, RUNTIME_DIGEST, render


class ReplayJobTest(unittest.TestCase):
    def test_manifest_pins_the_runtime_and_names_the_input_mount(self):
        inputs = {"reaction.json": "{}", "board.json": "{}"}
        manifest = render(inputs)
        self.assertEqual(manifest, render(dict(reversed(list(inputs.items())))))
        config, job = manifest["items"]
        pod = job["spec"]["template"]["spec"]
        self.assertRegex(RUNTIME_DIGEST, r"^[0-9a-f]{64}$")
        self.assertEqual(pod["containers"][0]["image"], f"registry.access.redhat.com/ubi9/python-312@sha256:{RUNTIME_DIGEST}")
        self.assertTrue(job["metadata"]["name"].endswith(RUNTIME_DIGEST[:8]))
        self.assertEqual(pod["volumes"][0]["configMap"]["name"], config["metadata"]["name"])
        self.assertTrue(config["immutable"])
        self.assertFalse(pod["automountServiceAccountToken"])

    def test_large_replays_project_all_inputs_without_altering_bytes(self):
        inputs = {"board.json": "b" * 184_293, "reaction.json": "r" * 669_445,
                  "evals.json": "é" * 28_000, "change_handoff.py": "s" * 5_974}
        manifest = render(inputs)
        self.assertEqual(manifest, render(dict(reversed(list(inputs.items())))))
        *maps, job = manifest["items"]
        self.assertEqual(len(maps), 2)
        self.assertTrue(all(item["immutable"] for item in maps))
        self.assertEqual({k: v for item in maps for k, v in item["data"].items()}, inputs)
        self.assertTrue(all(
            sum(len(k.encode()) + len(v.encode()) for k, v in item["data"].items()) <= CONFIG_MAP_BUDGET
            for item in maps
        ))
        volume = job["spec"]["template"]["spec"]["volumes"][0]
        self.assertEqual(volume["projected"]["sources"], [
            {"configMap": {"name": item["metadata"]["name"]}} for item in maps
        ])

    def test_replay_rejects_oversized_inputs_and_totals(self):
        with self.assertRaisesRegex(ValueError, "input exceeds"):
            render({"reaction.json": "é" * (CONFIG_MAP_BUDGET // 2)})
        with self.assertRaisesRegex(ValueError, "bounded replay budget"):
            render({f"{i}.json": "x" * 650_000 for i in range(3)})


class ReviewHandoffTest(unittest.TestCase):
    def setUp(self):
        self.board = {"axes": [{"axis": "governance", "status": "MEASURED"}], "totals": {"axes": 1}}
        self.reaction = {
            "schema": "csoai.regulatory-reaction/1", "observed_at": "2026-12-04T00:00:00Z",
            "comparison_counts": {"DIFFERS_FROM_FROZEN_DIGEST_AT_CAPTURE": 1},
            "review_requests": [{"request_id": "f1", "provision_id": "law:1", "related_gspc_axes": ["governance"]}],
            "global_spine": {
                "state": "VERIFIED_REVIEW_BRANCH_INPUT", "upstream_classes": {"AMENDED": 1},
                "provisions_examined": 1, "review_requests": [{
                    "request_id": "g1", "provision_id": "law:1", "frozen_comparison_request_id": "f1",
                }],
            },
        }
        self.evaluations = [{
            "path": "data/assessment.json", "revision": "a", "axis": "governance", "state": "MATCH",
            "samples_sha256": "b", "aggregate_sha256": "c", "adapter_commit": "d",
            "results": [{"recomputed": "0.51"}],
        }]

    def test_adapter_and_result_changes_reopen_the_axis(self):
        before = build(self.board, self.reaction, self.evaluations)
        for key, replacement in (
            ("adapter_commit", "e"), ("aggregate_sha256", "f"), ("results", [{"recomputed": "0.52"}]),
        ):
            with self.subTest(field=key):
                after = deepcopy(self.evaluations)
                after[0][key] = replacement
                result = build(self.board, self.reaction, after, before)
                self.assertEqual(result["axes_new_or_changed"], ["governance"])

    def test_outage_preserves_frozen_work_and_prior_global_comparison(self):
        before = build(self.board, self.reaction, self.evaluations)
        outage = deepcopy(self.reaction)
        outage["global_spine"] = {"state": "ROWS_NOT_CONSUMED", "upstream_state": "UPSTREAM_UNAVAILABLE"}
        held = build(self.board, outage, self.evaluations, before)
        self.assertEqual([row["id"] for row in held["routes"]], ["frozen:f1"])
        self.assertEqual([row["id"] for row in held["retained_global_routes_for_comparison"]], ["global:g1"])
        self.assertIsNone(held["global_provisions_reported"])
        self.assertIsNone(held["global_provision_counts"])
        self.assertEqual(held["absent_from_current_snapshot"], [])
        repeated = build(self.board, outage, self.evaluations, held)
        recovered = build(self.board, self.reaction, self.evaluations, repeated)
        self.assertEqual(recovered["new_or_changed"], [])
        self.assertEqual(recovered["retained_global_routes_for_comparison"], [])

    def test_changed_axis_reopens_only_related_reviews_on_legacy_migration(self):
        self.board["axes"].append({"axis": "reliability", "status": "MEASURED"})
        self.board["totals"]["axes"] = 2
        self.reaction["review_requests"].append({
            "request_id": "f2", "provision_id": "law:2", "related_gspc_axes": ["reliability"],
        })
        before = build(self.board, self.reaction, self.evaluations)
        for route in before["routes"]:
            route.pop("review_input_sha256")
        stable = build(self.board, self.reaction, self.evaluations, before)
        self.assertEqual(stable["new_or_changed"], [])
        self.board["axes"][0]["limit"] = "Revised scope"
        changed = build(self.board, self.reaction, self.evaluations, before)
        self.assertEqual(changed["axes_new_or_changed"], ["governance"])
        self.assertEqual(changed["new_or_changed"], ["frozen:f1", "global:g1"])
        self.assertEqual(changed["review_reopened_for_axis_evidence"], changed["new_or_changed"])
        self.assertEqual(changed["routes"][1], stable["routes"][1])
        repeated = build(self.board, self.reaction, self.evaluations, changed)
        self.assertEqual(repeated["new_or_changed"], [])

    def test_recovery_compares_axis_evidence_against_retained_binding(self):
        before = build(self.board, self.reaction, self.evaluations)
        outage = deepcopy(self.reaction)
        outage["global_spine"] = {"state": "ROWS_NOT_CONSUMED"}
        self.board["axes"][0]["limit"] = "Changed during outage"
        held = build(self.board, outage, self.evaluations, before)
        self.assertEqual(held["new_or_changed"], ["frozen:f1"])
        recovered = build(self.board, self.reaction, self.evaluations, held)
        self.assertEqual(recovered["new_or_changed"], ["global:g1"])
        self.assertEqual(recovered["review_reopened_for_axis_evidence"], ["global:g1"])

    def test_legacy_outage_without_original_axis_binding_reopens_route(self):
        before = build(self.board, self.reaction, self.evaluations)
        outage = deepcopy(self.reaction)
        outage["global_spine"] = {"state": "ROWS_NOT_CONSUMED"}
        held = build(self.board, outage, self.evaluations, before)
        held["retained_global_routes_for_comparison"][0].pop("review_input_sha256")
        recovered = build(self.board, self.reaction, self.evaluations, held)
        self.assertEqual(recovered["new_or_changed"], ["global:g1"])

    def test_available_snapshot_still_reports_actual_absence(self):
        before = build(self.board, self.reaction, self.evaluations)
        self.reaction["global_spine"]["review_requests"] = []
        result = build(self.board, self.reaction, self.evaluations, before)
        self.assertEqual(result["absent_from_current_snapshot"], ["global:g1"])
        self.assertEqual(result["retained_global_routes_for_comparison"], [])


if __name__ == "__main__":
    unittest.main()
