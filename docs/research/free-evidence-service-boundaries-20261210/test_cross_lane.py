"""Offline tests of synthetic cross-lane boundaries and the existing Council scorer."""
import importlib.util
from pathlib import Path
import unittest
from cross_lane import (evidence, free_verification, authority_disposition,
                        paid_service_ledger, buyer_examples, experiment)


class Boundaries(unittest.TestCase):
    def test_free_evidence_with_unknown_payment(self):
        self.assertEqual(free_verification(evidence()), "MOCK_VERIFIED")
        self.assertTrue(paid_service_ledger(settlement="UNKNOWN")["free_verification_available"])
    def test_tampered(self):
        self.assertEqual(free_verification(evidence(tampered=True)), "REJECT_DIGEST")
    def test_wrong_subject(self):
        self.assertEqual(free_verification(evidence(subject="other")), "REJECT_SUBJECT")
    def test_zero_is_not_pass(self):
        self.assertEqual(free_verification(evidence(measured=0)), "HOLD_NOT_MEASURED")
    def test_stale(self):
        self.assertEqual(free_verification(evidence(age_hours=73)), "HOLD_STALE")
    def test_expiry_boundary(self):
        self.assertEqual(free_verification(evidence(age_hours=72)), "MOCK_VERIFIED")
    def test_signature_claim_not_identity(self):
        self.assertEqual(free_verification(evidence(identity_bound=False)), "HOLD_IDENTITY")
    def test_mandate_missing(self):
        self.assertEqual(authority_disposition("MOCK_VERIFIED", "satisfied", "absent", recipient_ack=True), "HOLD_MANDATE")
    def test_mandate_revoked(self):
        self.assertEqual(authority_disposition("MOCK_VERIFIED", "satisfied", "revoked", recipient_ack=True), "REJECT_MANDATE")
    def test_incompatible(self):
        self.assertEqual(authority_disposition("MOCK_VERIFIED", "contradicted", "authorized", recipient_ack=True), "REJECT_LINEAGE")
    def test_inconclusive(self):
        self.assertEqual(authority_disposition("MOCK_VERIFIED", "inconclusive", "authorized", recipient_ack=True), "HOLD_LINEAGE")
    def test_missing_ack(self):
        self.assertEqual(authority_disposition("MOCK_VERIFIED", "satisfied", "authorized", recipient_ack=False), "HOLD_RECIPIENT_ACK")
    def test_mock_review_only(self):
        self.assertEqual(authority_disposition("MOCK_VERIFIED", "satisfied", "authorized", recipient_ack=True), "REVIEWABLE_SYNTHETIC_DELIVERY")
    def test_free_read_not_paid_service(self):
        self.assertFalse(paid_service_ledger()["paid_service_complete_in_fixture"])
    def test_200_headers_not_delivery(self):
        self.assertFalse(paid_service_ledger(request=True, scope_accepted=True, settlement="SETTLED")["paid_service_complete_in_fixture"])
    def test_ack_not_settlement(self):
        self.assertFalse(paid_service_ledger(request=True, scope_accepted=True, delivered=True, recipient_ack=True)["paid_service_complete_in_fixture"])
    def test_repeat_not_payment(self):
        self.assertFalse(paid_service_ledger(repeat_requested=True)["paid_service_complete_in_fixture"])
    def test_unknown_no_auto_retry(self):
        self.assertFalse(paid_service_ledger(settlement="UNKNOWN")["payment_retry_authorized"])
    def test_invoice_stages_separate(self):
        self.assertTrue(paid_service_ledger(request=True, scope_accepted=True, delivered=True, recipient_ack=True, settlement="SETTLED")["paid_service_complete_in_fixture"])
    def test_full_factorial(self):
        r = experiment()
        self.assertEqual((r["case_count"], r["naive_false_allows"], r["synthetic_reviewable"]), (36, 17, 2))
        self.assertFalse(r["production_acceptance"])
    def test_buyer_frozen_shape(self):
        e, o = buyer_examples()
        self.assertEqual((len(e["cases"]), len(o["cases"])), (20, 19))
    def test_existing_council_buyer_scorer(self):
        root = Path(__file__).resolve().parents[3]
        scorer = root / "docs/research/buyer-blind-score-2026-12-07/score.py"
        if not scorer.exists():
            self.skipTest("Requires full Council repository checkout; no fallback scorer")
        spec = importlib.util.spec_from_file_location("council_buyer_score_existing", scorer)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        e, o = buyer_examples()
        report = module.compare(e, o)
        self.assertEqual((report["expected_cases"], report["observed_cases"], report["missing_observations"]), (20, 19, 1))
        self.assertEqual((report["false_allows"], report["unnecessary_holds"], report["unnecessary_referrals"]), (2, 1, 1))


if __name__ == "__main__":
    unittest.main()
