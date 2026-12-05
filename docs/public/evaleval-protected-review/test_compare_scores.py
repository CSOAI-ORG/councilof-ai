import json
from pathlib import Path
import unittest

from compare_scores import compare

ROOT = Path(__file__).parent
BASE = (ROOT / "baseline.jsonl").read_bytes()
CANDIDATE = (ROOT / "candidate.jsonl").read_bytes()
POLICY = (ROOT / "fixture-policy.json").read_bytes()
EMPTY = b'{"protected_items":[]}'


class ScoreControls(unittest.TestCase):
    def test_equal_score_still_holds_on_protected_regression(self):
        result = compare(BASE, CANDIDATE, POLICY)
        self.assertEqual(result["scores"], [17, 17])
        self.assertEqual(result["transitions"], {"0->0": 6, "0->1": 12, "1->0": 12, "1->1": 5})
        self.assertEqual(result["state"], "REVIEW_REQUIRED")
        self.assertEqual(len(result["protected_regressions"]), 1)

    def test_without_protected_regression_report_stays_unsigned(self):
        result = compare(BASE, CANDIDATE, EMPTY)
        self.assertEqual(result["state"], "COMPARISON_READY")
        self.assertEqual(result["approval"], "NOT_RECORDED")
        self.assertEqual(result["scorer_equivalence"], "NOT_ESTABLISHED")

    def test_permuting_preserves_decision_and_changes_file_digest(self):
        prior = compare(BASE, CANDIDATE, POLICY)
        again = compare(BASE, b"\n".join(reversed(CANDIDATE.splitlines())), POLICY)
        self.assertEqual(prior["decision_sha256"], again["decision_sha256"])
        self.assertEqual(prior["item_set_sha256"], again["item_set_sha256"])
        self.assertNotEqual(prior["source_sha256"], again["source_sha256"])

    def test_dropped_row_blocks_comparison(self):
        self.assertEqual(compare(BASE, b"\n".join(CANDIDATE.splitlines()[1:]), POLICY)["state"], "INCOMPARABLE")

    def test_duplicate_full_key_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            compare(BASE, CANDIDATE.rstrip() + b"\n" + CANDIDATE.splitlines()[0], POLICY)

    def test_unknown_protected_key_blocks_comparison(self):
        policy = {"protected_items": [{"sample_id": "unseen", "sample_hash": "0" * 64}]}
        self.assertEqual(compare(BASE, CANDIDATE, json.dumps(policy).encode())["state"], "INCOMPARABLE")

    def test_boolean_score_is_rejected(self):
        rows = list(map(json.loads, CANDIDATE.splitlines()))
        rows[0]["evaluation"]["score"] = True
        with self.assertRaisesRegex(ValueError, "non-binary"):
            compare(BASE, b"\n".join(json.dumps(row).encode() for row in rows), POLICY)

    def test_repeated_prompt_digest_preserves_distinct_items(self):
        rows = list(map(json.loads, CANDIDATE.splitlines()[:2]))
        rows[1]["sample_hash"] = rows[0]["sample_hash"]
        self.assertNotEqual(rows[0]["sample_id"], rows[1]["sample_id"])
        raw = b"\n".join(json.dumps(row).encode() for row in rows)
        self.assertEqual(compare(raw, raw, EMPTY)["distinct_rows"], [2, 2])
        self.assertEqual(compare(raw, raw, EMPTY)["rows_reusing_a_prompt_digest"], [2, 2])
