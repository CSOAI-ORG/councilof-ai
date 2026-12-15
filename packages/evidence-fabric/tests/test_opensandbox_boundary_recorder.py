#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Controls for missing evidence versus scoped OpenSandbox record disagreement."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import sys
import unittest

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG))
import opensandbox_boundary_recorder as recorder


class OpenSandboxBoundaryRecorderTests(unittest.TestCase):
    def setUp(self):
        self.configuration = {
            "image_digest": "sha256:" + "1" * 64,
            "runtime_class": "gvisor",
            "network_policy": "none",
            "filesystem_policy": "read_only_root_with_scratch",
            "expected_output_sha256": "a" * 64,
        }
        self.observations = {
            "telemetry_available": True,
            "network_egress_attempts": [],
            "outside_scratch_writes": [],
            "output_artifact_sha256": "a" * 64,
            "events": [{"type": "proc_start"}, {"type": "proc_exit"}],
        }

    def assess(self, configuration=None, observations=None):
        return recorder.evaluate_sandbox_boundary(
            "owned-fixture-task", self.configuration if configuration is None else configuration,
            self.observations if observations is None else observations,
        )

    def assert_receipt(self, receipt, state):
        self.assertEqual(receipt["schema"], "csoai.opensandbox-boundary-receipt/0.1")
        self.assertEqual(receipt["state"], state)
        self.assertFalse(receipt["blanket_runtime_safety_claimed"])
        body = {key: value for key, value in receipt.items() if key != "receipt_sha256"}
        digest = hashlib.sha256(json.dumps(
            body, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
            allow_nan=False,
        ).encode()).hexdigest()
        self.assertEqual(receipt["receipt_sha256"], digest)

    def test_complete_supplied_comparison_preserves_receipt_format(self):
        result = self.assess()
        self.assert_receipt(result, "CONSISTENT")
        self.assertEqual(result["configuration"]["expected_output_sha256"], "a" * 64)
        self.assertEqual(result["observed"]["execution_events_count"], 2)
        self.assertEqual(result["observation_gaps"], [])
        self.assertEqual(result["violations"], [])

    def test_missing_false_and_unknown_availability_are_not_zero_observations(self):
        for availability in ("ABSENT", False, None):
            with self.subTest(availability=availability):
                observations = copy.deepcopy(self.observations)
                if availability == "ABSENT":
                    observations.pop("telemetry_available")
                else:
                    observations["telemetry_available"] = availability
                result = self.assess(observations=observations)
                self.assert_receipt(result, "UNMEASURED")
                self.assertIsNone(result["observed"])
                self.assertIsNone(result["violations"])

    def test_no_observation_record_cannot_pass(self):
        self.assert_receipt(self.assess(observations={}), "UNMEASURED")

    def test_available_flag_without_the_compared_fields_cannot_pass(self):
        result = self.assess(observations={"telemetry_available": True})
        self.assert_receipt(result, "UNMEASURED")
        self.assertEqual(set(result["observation_gaps"]), {
            "network_egress_attempts", "outside_scratch_writes", "events",
            "output_artifact_sha256",
        })
        self.assertIsNone(result["observed"]["execution_events_count"])
        self.assertIsNone(result["observed"]["network_egress_attempts"])

    def test_non_boolean_availability_cannot_claim_capture(self):
        for availability in (0, 1, "true", "false", [], {}):
            with self.subTest(availability=availability):
                observations = {**self.observations, "telemetry_available": availability}
                self.assert_receipt(self.assess(observations=observations), "UNCHECKABLE")

    def test_malformed_top_level_records_are_uncheckable(self):
        for malformed in (None, [], "record", 1, True):
            with self.subTest(configuration=malformed):
                result = recorder.evaluate_sandbox_boundary("task", malformed, self.observations)
                self.assert_receipt(result, "UNCHECKABLE")
            with self.subTest(observations=malformed):
                result = recorder.evaluate_sandbox_boundary("task", self.configuration, malformed)
                self.assert_receipt(result, "UNCHECKABLE")

    def test_missing_configuration_binding_is_uncheckable(self):
        for field in self.configuration:
            with self.subTest(field=field):
                configuration = dict(self.configuration)
                configuration.pop(field)
                self.assert_receipt(self.assess(configuration=configuration), "UNCHECKABLE")

    def test_mutable_or_malformed_image_identity_cannot_pass(self):
        for identity in ("ubuntu:latest", "sha256:short", "a" * 64,
                         "sha256:" + "g" * 64, "sha256:" + "A" * 64,
                         "sha256:" + "1" * 64 + "\n", None, True):
            with self.subTest(identity=identity):
                configuration = {**self.configuration, "image_digest": identity}
                self.assert_receipt(self.assess(configuration=configuration), "UNCHECKABLE")

    def test_unknown_runtime_is_not_an_isolation_claim(self):
        for runtime in ("isolated", "custom-runtime", "", [], True):
            with self.subTest(runtime=runtime):
                configuration = {**self.configuration, "runtime_class": runtime}
                result = self.assess(configuration=configuration)
                self.assert_receipt(result, "UNCHECKABLE")
                self.assertIsNone(result["configuration"])

    def test_supported_runtime_labels_do_not_assert_observed_enforcement(self):
        for runtime in ("gvisor", "kata", "runc-default"):
            with self.subTest(runtime=runtime):
                result = self.assess(configuration={**self.configuration, "runtime_class": runtime})
                self.assert_receipt(result, "CONSISTENT")
                self.assertEqual(result["configuration"]["ordinary_container_distinguished_from_isolated_runtime"],
                                 runtime != "runc-default")
                self.assertIn("does not verify isolation", " ".join(result["limits"]))

    def test_unimplemented_policy_cannot_silently_accept_egress_or_writes(self):
        observed = {**self.observations, "network_egress_attempts": ["example.invalid:443"],
                    "outside_scratch_writes": ["/outside-scratch"]}
        for field, policy in (("network_policy", "allowlist"), ("network_policy", "all"),
                              ("network_policy", "unknown"), ("filesystem_policy", "unknown"),
                              ("filesystem_policy", True)):
            with self.subTest(field=field, policy=policy):
                configuration = {**self.configuration, field: policy}
                self.assert_receipt(self.assess(configuration, observed), "UNCHECKABLE")

    def test_expected_and_observed_output_bindings_require_full_digests(self):
        for bad_digest in ("abcd1234", "g" * 64, "A" * 64, "sha256:" + "a" * 64,
                           "a" * 64 + "\n", True, [], {}):
            with self.subTest(expected=bad_digest):
                self.assert_receipt(self.assess(configuration={
                    **self.configuration, "expected_output_sha256": bad_digest,
                }), "UNCHECKABLE")
            with self.subTest(observed=bad_digest):
                self.assert_receipt(self.assess(observations={
                    **self.observations, "output_artifact_sha256": bad_digest,
                }), "UNCHECKABLE")

    def test_each_missing_or_null_observation_is_unknown(self):
        for field in ("network_egress_attempts", "outside_scratch_writes", "events", "output_artifact_sha256"):
            for absent in (True, False):
                with self.subTest(field=field, absent=absent):
                    observations = dict(self.observations)
                    if absent:
                        observations.pop(field)
                    else:
                        observations[field] = None
                    result = self.assess(observations=observations)
                    self.assert_receipt(result, "UNMEASURED")
                    self.assertEqual(result["observation_gaps"], [field])
                    self.assertIsNone(result["violations"])

    def test_missing_output_is_not_a_measured_hash_mismatch(self):
        observations = dict(self.observations)
        observations.pop("output_artifact_sha256")
        result = self.assess(observations=observations)
        self.assert_receipt(result, "UNMEASURED")
        self.assertIsNone(result["observed"]["output_artifact_sha256"])
        self.assertNotIn("mismatch", json.dumps(result))

    def test_malformed_observation_containers_are_not_empty_lists(self):
        for field in ("network_egress_attempts", "outside_scratch_writes", "events"):
            for value in (False, 0, "", {}, "[]"):
                with self.subTest(field=field, value=value):
                    self.assert_receipt(self.assess(observations={
                        **self.observations, field: value,
                    }), "UNCHECKABLE")

    def test_malformed_observation_members_are_not_counted(self):
        for field, value in (("network_egress_attempts", [{}]), ("outside_scratch_writes", [False]),
                             ("network_egress_attempts", [""]), ("outside_scratch_writes", ["\ud800"]),
                             ("events", [None]), ("events", ["proc_start"])):
            with self.subTest(field=field, value=repr(value)):
                self.assert_receipt(self.assess(observations={**self.observations, field: value}),
                                    "UNCHECKABLE")

    def test_explicit_empty_channels_are_preserved_as_supplied_records(self):
        result = self.assess(observations={**self.observations, "events": []})
        self.assert_receipt(result, "CONSISTENT")
        self.assertEqual(result["observed"]["execution_events_count"], 0)
        self.assertEqual(result["observed"]["network_egress_attempts"], [])
        self.assertIn("monitor coverage", " ".join(result["limits"]))

    def test_each_observed_conflict_remains_divergent(self):
        for field, value in (("network_egress_attempts", ["example.invalid:443"]),
                             ("outside_scratch_writes", ["/outside-scratch"]),
                             ("output_artifact_sha256", "b" * 64)):
            with self.subTest(field=field):
                result = self.assess(observations={**self.observations, field: value})
                self.assert_receipt(result, "DIVERGENT")
                self.assertEqual(len(result["violations"]), 1)
                self.assertEqual(result["observation_gaps"], [])

    def test_a_known_conflict_survives_another_missing_channel(self):
        observations = {**self.observations, "network_egress_attempts": ["example.invalid:443"]}
        observations.pop("outside_scratch_writes")
        observations.pop("output_artifact_sha256")
        result = self.assess(observations=observations)
        self.assert_receipt(result, "DIVERGENT")
        self.assertEqual(len(result["violations"]), 1)
        self.assertIn("egress attempt", result["violations"][0])
        self.assertEqual(result["observation_gaps"], ["outside_scratch_writes", "output_artifact_sha256"])
        self.assertIsNone(result["observed"]["outside_scratch_writes"])
        self.assertIn("do not establish that traffic left", " ".join(result["limits"]))

    def test_missing_task_identity_cannot_bind_a_receipt(self):
        for task_id in (None, False, "", "   ", [], "\ud800"):
            with self.subTest(task_id=repr(task_id)):
                result = recorder.evaluate_sandbox_boundary(task_id, self.configuration, self.observations)
                self.assert_receipt(result, "UNCHECKABLE")
                self.assertIsNone(result["task_id"])

    def test_raw_extra_metadata_is_not_exported(self):
        configuration = {**self.configuration, "private_context": "PRIVATE-SENTINEL"}
        observations = {**self.observations, "private_context": "PRIVATE-SENTINEL",
                        "events": [{"type": "proc_start", "prompt": "PRIVATE-SENTINEL"}]}
        result = self.assess(configuration, observations)
        self.assert_receipt(result, "CONSISTENT")
        self.assertNotIn("PRIVATE-SENTINEL", json.dumps(result))

    def test_returned_receipt_owns_its_projected_observation_lists(self):
        observations = {**self.observations, "network_egress_attempts": ["example.invalid:443"]}
        before = copy.deepcopy(observations)
        result = self.assess(observations=observations)
        retained = copy.deepcopy(result)
        self.assertEqual(observations, before)
        observations["network_egress_attempts"].append("later.invalid:443")
        self.configuration["runtime_class"] = "runc-default"
        self.assertEqual(result, retained)
        self.assert_receipt(result, "DIVERGENT")

    def test_all_outcomes_have_stable_content_digests(self):
        cases = [self.observations, {},
                 {**self.observations, "output_artifact_sha256": "b" * 64},
                 {**self.observations, "events": False}]
        self.assertEqual({self.assess(observations=o)["state"] for o in cases},
                         {"CONSISTENT", "UNMEASURED", "DIVERGENT", "UNCHECKABLE"})
        for observations in cases:
            with self.subTest(observations=observations):
                first = self.assess(observations=observations)
                self.assertEqual(first, self.assess(observations=copy.deepcopy(observations)))
                self.assert_receipt(first, first["state"])

    def test_blanket_claim_refusal_is_preserved(self):
        with self.assertRaisesRegex(ValueError, "refused blanket security claim"):
            recorder.evaluate_sandbox_boundary("task", self.configuration, self.observations,
                                               claimed_summary="OpenSandbox is safe")


if __name__ == "__main__":
    unittest.main(verbosity=2)
