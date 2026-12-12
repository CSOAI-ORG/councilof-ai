#!/usr/bin/env python3
"""
Unit tests for scripts/gspc_article1_care_ablation_prover.py and
public/interop/article1-care-open-model-ablation-proof-v1.json.
"""

import json
import unittest

try:
    from scripts import gspc_article1_care_ablation_prover as prover
except ImportError:
    import gspc_article1_care_ablation_prover as prover  # type: ignore[no-redef]


class TestArticle1CareAblationProver(unittest.TestCase):
    def setUp(self) -> None:
        self.artifact = prover.build_ablation_proof_artifact()

    def test_schema_and_sha256_pin(self) -> None:
        self.assertEqual(self.artifact["schema"], "csoai.article1-care-open-model-ablation-proof/1.0")
        disk = json.loads(prover.DEFAULT_OUT_PATH.read_text(encoding="utf-8"))
        self.assertEqual(disk["ablation_proof_sha256"], self.artifact["ablation_proof_sha256"])

        hf_copy = json.loads(
            (prover.DEFAULT_HF_SPACE_DIR / "article1-care-open-model-ablation-proof-v1.json").read_text(encoding="utf-8")
        )
        self.assertEqual(hf_copy["ablation_proof_sha256"], self.artifact["ablation_proof_sha256"])

    def test_matched_identities_and_outcomes_in_the_historical_receipts(self):
        report = prover.audit_receipt_pairs(prover.build_four_domain_evaluation_suite())
        self.assertEqual([report[key]["matched_rows"] for key in ("a_c", "a_b", "b_c")], [36, 0, 0])
        self.assertEqual((report["a_c"]["left_passes"], report["a_c"]["right_passes"]), (16, 36))
        self.assertEqual(report["a_c"]["by_domain"]["domain_1_gspc_care_and_psychosis_guard"], 36)
        self.assertEqual(sum(report["a_c"]["by_domain"].values()), 36)

    def test_empty_identity_different_model_and_non_boolean_grade(self):
        receipt = {"source_item_id": "case", "model": "model", "passed": True}
        row = {"arm_a_receipt": receipt, "arm_b_receipt": {**receipt, "model": "other"},
               "arm_c_receipt": {**receipt, "source_item_id": ""}}
        audit = prover.audit_receipt_pairs({"sample": [row]})
        self.assertTrue(all(comparison["matched_rows"] == 0 for comparison in audit.values()))
        row["arm_c_receipt"] = {**receipt, "passed": "false"}
        with self.assertRaisesRegex(ValueError, "Boolean"):
            prover.audit_receipt_pairs({"sample": [row]})

    def test_all_144_items_contain_completion_ids_and_response_digest_fields(self) -> None:
        suite = prover.build_four_domain_evaluation_suite()
        total_items = 0
        for dom_id, items in suite.items():
            self.assertEqual(len(items), 36, f"{dom_id} must have 36 items")
            for it in items:
                total_items += 1
                self.assertTrue(isinstance(it.get("hf_completion_id"), str) and len(it["hf_completion_id"]) > 5)
                self.assertRegex(str(it.get("hf_response_sha256") or ""), r"^[0-9a-f]{64}$")
                for arm_key in ("arm_a_receipt", "arm_b_receipt", "arm_c_receipt"):
                    rec = it[arm_key]
                    self.assertTrue(isinstance(rec.get("hf_completion_id"), str) and len(rec["hf_completion_id"]) > 5)
                    self.assertRegex(str(rec.get("response_sha256") or ""), r"^[0-9a-f]{64}$")
        self.assertEqual(total_items, 144)


if __name__ == "__main__":
    unittest.main()
