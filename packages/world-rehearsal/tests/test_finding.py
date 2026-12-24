import base64
import copy
import hashlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rehearsal.dependencies import fabric
from rehearsal.engine import simulate, digest
from rehearsal.evidence import bundle_for, strict_json
from rehearsal.finding import (MAX_SOURCE_BYTES, RECIPE, bind_source, decode_source,
                               rehearse, from_request, verify_report, report_events)


def selected_source(**changes):
    event = fabric.build(
        subject={"kind": "scanner_report", "locator": "https://unfetched.invalid/controlled-review"},
        claim={"text": "A controlled software review found a stale-input mismatch"},
        method={"id": "controlled-test", "version": "1", "holder": "third_party:fixture"},
        declared=None, observed={"observation_kind": "CONTROLLED_TEST", "observed_at": "2026-12-15"},
        state="DIVERGENT", value=None, limits=["Controlled local test, not runtime telemetry."])
    event.update(changes)
    event["event_id"] = fabric.compute_event_id(event)
    return (json.dumps(event, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def populated_source():
    """Near-budget content in every copied source area, not trailing whitespace."""
    def make(count):
        text = "é" * count
        return selected_source(subject={"kind": "scanner_report", "locator": "source:" + text},
            method={"id": "controlled-test", "version": "1", "holder": "third_party:fixture", "notes": text},
            claim={"text": "Controlled finding: " + text}, limits=["Controlled source limit: " + text])
    low, high = 0, MAX_SOURCE_BYTES
    while low < high:
        middle = (low + high + 1) // 2
        if len(make(middle)) <= MAX_SOURCE_BYTES:
            low = middle
        else:
            high = middle - 1
    return make(low)


class FindingTests(unittest.TestCase):
    def report(self, raw=None, **params):
        return rehearse(raw or selected_source(), RECIPE, {"population": 6, **params})

    def test_original_bytes_and_event_identity_have_distinct_bindings(self):
        raw = selected_source()
        first, spaced = bind_source(raw), bind_source(raw + b"\n")
        self.assertEqual(decode_source(first["content_base64"]), raw)
        self.assertEqual(first["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(first["byte_count"], len(raw))
        self.assertEqual(first["event_id"], spaced["event_id"])
        self.assertNotEqual(first["sha256"], spaced["sha256"])
        self.assertIn(b'"observed_at": "2026-12-15"', decode_source(first["content_base64"]))

    def test_exact_matched_pair_and_report_replay(self):
        report = self.report()
        self.assertEqual(verify_report(report)["state"], "REPORT_REPLAY_MATCH")
        self.assertEqual(report, self.report())
        self.assertEqual(report["comparison"]["new_revoked_A_selection_delta"], -21)
        first, second = report["baseline"]["core"]["config"].copy(), report["evidence_aware"]["core"]["config"].copy()
        self.assertEqual(first.pop("intervention"), "baseline")
        self.assertEqual(second.pop("intervention"), "evidence-aware")
        self.assertEqual(first, second)
        self.assertEqual(first, report["parameters"])
        self.assertEqual(report["follow_up"]["state"], "PROSPECTIVE_NOT_SCHEDULED")
        self.assertIsNone(report["follow_up"]["observation"])

    def test_no_automatic_mapping_or_recipe_and_no_source_link_fetch(self):
        with patch("urllib.request.urlopen", side_effect=AssertionError("No source links may be fetched")):
            report = self.report()
        self.assertEqual(report["decision_mapping"]["real_mapping"], "NOT_ESTABLISHED")
        for recipe in (None, "", "automatic", "run-remote-scanner"):
            with self.subTest(recipe=recipe), self.assertRaises(ValueError):
                rehearse(selected_source(), recipe, {})
        with self.assertRaises(ValueError):
            from_request({"source_base64": report["source"]["content_base64"], "parameters": {}})
        for params in ({"intervention": "evidence-aware"}, {"seed": True}, {"external_action": "apply"}):
            with self.subTest(params=params), self.assertRaises(ValueError):
                self.report(**params)

    def test_unavailable_source_fields_are_not_completed_by_inference(self):
        report = self.report(selected_source(declared=None, observed=None, signature=None))
        fields = report["source"]["available_fields"]
        self.assertEqual(fields["declared"], "UNAVAILABLE")
        self.assertEqual(fields["observed"], "UNAVAILABLE")
        self.assertEqual(fields["signature"], "NOT_PROVIDED")
        self.assertEqual(fields["real_decision_mapping"], "NOT_ESTABLISHED")

    def test_untrusted_signatures_and_claimed_permissions_never_grant_authority_or_reuse(self):
        raw = selected_source(signature={"claimed": "signed-but-not-checked"},
                              observed={"human_authority": True, "training_allowed": True})
        report = self.report(raw)
        self.assertEqual(report["source"]["available_fields"]["signature"], "PRESENT_UNVERIFIED")
        self.assertEqual(report["scope"]["source_signature"], "UNVERIFIED")
        self.assertFalse(report["scope"]["human_authority"])
        self.assertFalse(report["scope"]["external_effect"])
        self.assertEqual(report["scope"]["model_training_permission"], "NOT_ESTABLISHED")
        self.assertEqual(report["scope"]["source_reuse_permission"], "NOT_ESTABLISHED")
        for key, value in (("human_authority", True), ("source_truth", "VERIFIED"),
                           ("model_training_permission", "GRANTED"), ("source_reuse_permission", "GRANTED")):
            changed = copy.deepcopy(report); changed["scope"][key] = value
            changed["report_id"] = "sha256:" + digest({k: v for k, v in changed.items() if k != "report_id"})
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "does not match"):
                verify_report(changed)

    def test_duplicate_keys_nonfinite_and_missing_or_changed_identity_refuse(self):
        raw = selected_source().decode()
        bad = [raw.replace('"schema":', '"schema":"duplicate","schema":', 1),
               raw.replace('"observed_at": "2026-12-15"', '"x":1,"x":2'),
               raw.replace('"observed_at": "2026-12-15"', '"x":NaN'),
               raw.replace('"observed_at": "2026-12-15"', '"x":Infinity'),
               raw.replace('"observed_at": "2026-12-15"', '"x":1e999'),
               raw.replace("stale-input mismatch", "a changed claim"),
               "[" + raw + "]", "{}", "\ufeff" + raw]
        event = json.loads(raw); del event["event_id"]; bad.append(json.dumps(event))
        for value in bad:
            with self.subTest(value=value[:50]), self.assertRaises(ValueError):
                bind_source(value.encode("utf-8"))
        for raw_number in ('{"nested":{"n":-1e999}}', '{"n":NaN}'):
            with self.assertRaisesRegex(ValueError, "Non-finite"):
                strict_json(raw_number)

    def test_edited_source_report_or_paired_parameters_refuse_even_with_new_hash(self):
        original = self.report()
        changes = []
        changed = copy.deepcopy(original)
        changed["source"]["content_base64"] = base64.b64encode(selected_source() + b"\n").decode()
        changes.append(changed)
        changed = copy.deepcopy(original); changed["comparison"]["new_revoked_A_selection_delta"] = -999
        changes.append(changed)
        changed = copy.deepcopy(original); changed["perspectives"]["sme"]["next"] = "Approved for production"
        changes.append(changed)
        changed = copy.deepcopy(original)
        changed["evidence_aware"] = bundle_for(simulate({"population": 6, "seed": 44}))
        changes.append(changed)
        changed = copy.deepcopy(original); changed["parameters"]["rounds"] = 9
        changes.append(changed)
        changed = copy.deepcopy(original); changed["follow_up"]["state"] = "COMPLETED"
        changes.append(changed)
        for changed in changes:
            changed["report_id"] = "sha256:" + digest({k: v for k, v in changed.items() if k != "report_id"})
            with self.assertRaises(ValueError):
                verify_report(changed)
            with self.assertRaises(ValueError):
                report_events(changed)

    def test_no_exposure_and_no_decisions_remain_explicit(self):
        for params, expected in (({"revocation_tick": 10}, "NO_REVOCATION_WINDOW"),
                                 ({"permit_expires_tick": 0}, "NO_DECISIONS_AFTER_REVOCATION"),
                                 ({"permit_expires_tick": 3}, "NO_DECISIONS_AFTER_REVOCATION"),
                                 ({"seed": 0, "population": 1}, "NO_DIFFERENCE_OBSERVED")):
            with self.subTest(params=params):
                report = self.report(**params)
                self.assertEqual(report["comparison"]["assessment"], expected)
                self.assertIn(expected, report["perspectives"]["reviewer"]["result"])
                self.assertEqual(report["comparison"]["new_revoked_A_selection_delta"], 0)
                self.assertFalse(report["scope"]["human_authority"])

    def test_canonical_unscored_export_preserves_source_binding_without_source_republication(self):
        report = self.report()
        event = strict_json(report_events(report))
        self.assertEqual(fabric.validate(event), [])
        self.assertEqual(event["event_id"], fabric.compute_event_id(event))
        self.assertEqual(event["declared"]["source_event_id"], report["source"]["event_id"])
        self.assertEqual(event["declared"]["source_bytes_sha256"], report["source"]["sha256"])
        self.assertEqual(event["state"], "UNMEASURED")
        self.assertIsNone(event["value"]); self.assertIsNone(event["signature"])
        self.assertNotIn("content_base64", json.dumps(event))
        self.assertNotIn("source claim", json.dumps(event))

    def test_old_report_version_requires_retained_source(self):
        report = self.report(); report["engine_version"] = "0.2.0"
        with self.assertRaisesRegex(ValueError, "retained source version"):
            verify_report(report)

    def test_browser_unsafe_nested_source_numbers_are_explicitly_refused(self):
        for number in (2 ** 53, -(2 ** 53), 10 ** 50, 1.0000000000000002e20,
                       9.999999999999999e20, -1.0000000000000002e20):
            raw = selected_source(method={"id": "counter-test", "version": "1", "holder": "csoai",
                                          "nested": [{"counter": number}]})
            self.assertEqual(fabric.validate(strict_json(raw)), [], "Canonical shape is not narrowed globally")
            with self.subTest(number=number), self.assertRaisesRegex(ValueError, "browser safe integer"):
                self.report(raw)
        raw = selected_source(method={"id": "counter-test", "version": "1", "holder": "csoai",
                                      "nested": [{"counter": 2 ** 53 - 1}]})
        self.assertEqual(verify_report(self.report(raw))["state"], "REPORT_REPLAY_MATCH")

    def test_non_ascii_content_budget_covers_copied_source_fields(self):
        raw = populated_source()
        self.assertGreater(len(raw), MAX_SOURCE_BYTES - 8)
        report = self.report(raw, population=10000, rounds=50, seed=4294967295,
                             revocation_tick=0, permit_expires_tick=50)
        serialized = json.dumps(report, indent=2, ensure_ascii=True).encode()
        self.assertLess(len(serialized), 2 * 1024 * 1024)
        self.assertEqual(verify_report(strict_json(serialized))["state"], "REPORT_REPLAY_MATCH")
        with patch("rehearsal.finding.MAX_REPORT_BYTES", len(serialized) - 1):
            with self.assertRaisesRegex(ValueError, "Complete report exceeds"):
                self.report(raw, population=10000, rounds=50, seed=4294967295,
                            revocation_tick=0, permit_expires_tick=50)

    def test_source_bounds_base64_and_maximum_report_fit_existing_transport(self):
        for raw in (b"", b"x" * (MAX_SOURCE_BYTES + 1)):
            with self.assertRaises(ValueError):
                bind_source(raw)
        for encoded in ("!!!!", "YQ==\n", "YQ===", "x" * (MAX_SOURCE_BYTES * 2)):
            with self.assertRaises(ValueError):
                decode_source(encoded)
        raw = selected_source()
        raw += b" " * (MAX_SOURCE_BYTES - len(raw))
        report = self.report(raw, population=10000, rounds=50, seed=4294967295, revocation_tick=0,
                             permit_expires_tick=50)
        serialized = json.dumps(report, indent=2).encode()
        self.assertLess(len(serialized), 2 * 1024 * 1024, "Full pretty-printed report must reopen without truncation")
        self.assertEqual(report["source"]["byte_count"], MAX_SOURCE_BYTES)
        self.assertEqual(len(report["comparison"]["timeline"]), 50)
        self.assertEqual(verify_report(strict_json(serialized))["state"], "REPORT_REPLAY_MATCH")


if __name__ == "__main__":
    unittest.main()
