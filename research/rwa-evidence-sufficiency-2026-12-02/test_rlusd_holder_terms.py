#!/usr/bin/env python3
"""Issuer public Terms marker extraction and honest legal effect HOLD tests."""
import copy
import json
import pathlib
import unittest
from rlusd_holder_terms import (
    SCHEMA,MARKERS,DATE_MARKER,inspect_terms,compare,parsed_text
)
HERE=pathlib.Path(__file__).resolve().parent
REAL=json.loads((HERE/"rlusd-terms-2026-11-16-source-readback.json").read_text())
def html(markers=None,date=DATE_MARKER,scripts="",append=""):
    v=markers if markers is not None else MARKERS
    body=date+" "+" ".join(v.values())+" "+append
    return ("<html><head><script>"+scripts+"</script></head><body>"+body+"</body></html>").encode()

class IssuerTermsTest(unittest.TestCase):
    def test_real_source_date_and_8_markers(self):
        self.assertEqual(REAL["schema"],SCHEMA)
        self.assertEqual(REAL["source_state"],"SOURCE_CLAUSES_OBSERVED_WITH_LIMITATIONS")
        self.assertEqual(REAL["source_published_last_updated"],"2026-11-16")
        self.assertEqual(sum(REAL["selected_marker_checks"].values()),8)
        self.assertEqual(REAL["source_sha256"],
                         "bd9f88198dd11b770938275cb9a7f2284d1c256af5699258e75691995833aa42")
    def test_raw_page_is_not_independent_legal_right_or_signature(self):
        for k in ("customer_identity_authenticated","lawful_redemption_order_executed",
                  "legal_rights_adjudicated","trustee_interest_validity_independently_proved",
                  "current_issuer_operating_licence_verified_by_this_read",
                  "actual_bank_reserve_register_produced",
                  "commercial_or_standards_partnership","meok_human_mandate_verified",
                  "verified_historical_document_comparison"):
            self.assertFalse(REAL[k])
    def test_real_redemption_right_is_customer_conditional_not_automatic(self):
        self.assertEqual(REAL["direct_redemption"],
              "CUSTOMER_AGREEMENT_AND_CUSTOMER_ELIGIBILITY_REQUIRED_IF_MARKERS_OBSERVED")
        self.assertEqual(REAL["customer_identity_authenticated"],False)
    def test_reserve_not_directly_withdrawable_as_asset_by_token(self):
        self.assertEqual(REAL["reserve_withdrawal_claim"],
             "NO_DIRECT_RIGHT_TO_WITHDRAW_RESERVE_ASSETS_IN_PUBLISHED_TERMS")
        self.assertFalse(REAL["legal_rights_adjudicated"])
    def test_collateral_trustee_and_issuer_are_distinct_roles(self):
        self.assertEqual(REAL["issuer_role_as_described"],"Ripple Custody & Trust Co.")
        self.assertEqual(REAL["collateral_trustee_as_described"],"Ripple National Trust Bank")
        self.assertNotEqual(REAL["issuer_role_as_described"],REAL["collateral_trustee_as_described"])
    def test_synthetic_reference_has_same_marker_state(self):
        v=inspect_terms(html())
        self.assertEqual(v["source_state"],"SOURCE_CLAUSES_OBSERVED_WITH_LIMITATIONS")
        self.assertEqual(v["selected_marker_digest_not_full_contract_digest"],
                         REAL["selected_marker_digest_not_full_contract_digest"])
    def test_html_analytics_script_drift_not_full_legal_difference(self):
        a=inspect_terms(html(scripts="track_1"))
        b=inspect_terms(html(scripts="track_2"))
        r=compare(a,b)
        self.assertTrue(r["raw_source_changed"])
        self.assertFalse(r["selected_markers_changed"])
        self.assertEqual(r["state"],"BYTE_DRIFT_SELECTED_MARKERS_SAME_REVIEW_OTHER_CLAUSES")
        self.assertFalse(r["current_legal_effect_determined"])
    def test_page_unknown_extra_clause_still_review_not_false_clean(self):
        a=inspect_terms(html())
        b=inspect_terms(html(append="New terms might exist outside selected markers."))
        r=compare(a,b)
        self.assertEqual(r["state"],"BYTE_DRIFT_SELECTED_MARKERS_SAME_REVIEW_OTHER_CLAUSES")
        self.assertFalse(r["actual_amendment_comparison_completed"])
    def test_issuer_name_changed_requires_review(self):
        modified=dict(MARKERS);modified["issuer_name"]="OTHER LEGAL ISSUER"
        z=inspect_terms(html(markers=modified))
        self.assertEqual(z["source_state"],"HOLD_PUBLISHER_LEGAL_CLAUSES_CHANGED_OR_MISSING")
        self.assertFalse(z["selected_marker_checks"]["issuer_name"])
    def test_collateral_trustee_changed_requires_review(self):
        modified=dict(MARKERS);modified["collateral_trustee"]="OTHER TRUSTEE"
        z=inspect_terms(html(markers=modified))
        self.assertFalse(z["selected_marker_checks"]["collateral_trustee"])
    def test_customer_redemption_conditions_removed_requires_review(self):
        modified=dict(MARKERS);modified.pop("redemption_requires_customer")
        z=inspect_terms(html(markers=modified))
        self.assertFalse(z["selected_marker_checks"]["redemption_requires_customer"])
    def test_reserve_withdrawal_language_changed_requires_review(self):
        modified=dict(MARKERS);modified["no_direct_reserve_withdrawal"]="Every token can withdraw any reserve"
        z=inspect_terms(html(markers=modified))
        self.assertEqual(z["source_state"],"HOLD_PUBLISHER_LEGAL_CLAUSES_CHANGED_OR_MISSING")
    def test_older_public_version_date_is_not_new_2026_terms(self):
        z=inspect_terms(html(date="Last updated: October 3, 2024"))
        self.assertIsNone(z["source_published_last_updated"])
        self.assertEqual(z["source_state"],"HOLD_PUBLISHER_LEGAL_CLAUSES_CHANGED_OR_MISSING")
    def test_later_true_marker_change_is_human_review_candidate(self):
        a=inspect_terms(html())
        modified=dict(MARKERS);modified["collateral_trustee"]="NEW TRUSTEE"
        b=inspect_terms(html(markers=modified))
        z=compare(a,b)
        self.assertEqual(z["state"],"HOLD_SELECTED_CLAUSE_CHANGE_HUMAN_REVIEW")
        self.assertTrue(z["selected_markers_changed"])
        self.assertFalse(z["correction_published"])
    def test_wrong_subject_not_comparable(self):
        a=copy.deepcopy(REAL);b=copy.deepcopy(REAL);b["url"]="https://another-bank.example"
        with self.assertRaisesRegex(ValueError,"NOT_COMPARABLE_PUBLISHER_TERMS"):compare(a,b)
    def test_garbage_html_not_mistaken_as_terms(self):
        r=inspect_terms(b"<html>ripple terms maybe</html>")
        self.assertEqual(r["source_state"],"HOLD_PUBLISHER_LEGAL_CLAUSES_CHANGED_OR_MISSING")
    def test_oversized_input_refused(self):
        with self.assertRaisesRegex(ValueError,"SOURCE_TOO_LARGE_OR_BAD_TYPE"):
            parsed_text(b"x"*350001)
    def test_first_live_readback_matches_second_frozen_selected_markers(self):
        f=json.loads((HERE/"rlusd-terms-followup-source-readback.json").read_text())
        self.assertEqual(f["comparison_to_prior"]["state"],"IDENTICAL_SOURCE_BYTES")
        self.assertFalse(f["comparison_to_prior"]["selected_markers_changed"])
    def test_no_automatic_rewrite_or_approval_on_exact_source(self):
        z=compare(REAL,copy.deepcopy(REAL))
        self.assertEqual(z["state"],"IDENTICAL_SOURCE_BYTES")
        self.assertFalse(z["current_legal_effect_determined"])
        self.assertFalse(z["real_person_or_reviewer_authenticated"])
        self.assertFalse(z["correction_published"])

if __name__=="__main__":unittest.main(verbosity=2)
