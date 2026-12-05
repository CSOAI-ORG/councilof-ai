#!/usr/bin/env python3
"""Evidence-only legal source status and date-scoping negative controls."""
import copy
import json
import pathlib
import unittest
from rwa_regulatory_status import (
    SCHEMA,validate_source_status,check_online_snapshot,REPORT_SCHEMA
)
DIR=pathlib.Path(__file__).resolve().parent
REG=json.loads((DIR/"rwa-regulatory-temporal-sources.json").read_text())

class LawTemporalTest(unittest.TestCase):
    def setUp(self):self.record=copy.deepcopy(REG)
    def row(self,i):return next(x for x in self.record["sources"] if x["id"]==i)
    def check(self):return validate_source_status(self.record)
    def test_real_official_document_statuses_are_separate(self):
        out=self.check()
        self.assertEqual(out["schema"],REPORT_SCHEMA)
        self.assertEqual(len(out["source_rows"]),4)
        self.assertFalse(out["all_global_regulation_covered"])
        self.assertFalse(out["individual_issuer_applicability_established"])
        self.assertFalse(out["legal_compliance_issued"])
    def test_nydfs_2022_is_guidance_not_claim_of_no_new_rule(self):
        row=self.row("nydfs-usd-stablecoin-guidance-2022")
        self.assertEqual(row["source_type"],"ISSUED_AGENCY_GUIDANCE")
        self.assertEqual(row["active_at_observation"],"NOT_INDEPENDENTLY_DETERMINED")
        self.assertIn("NEEDS_LEGAL_REVIEW",self.check()["source_rows"][0]["state"])
    def test_nydfs_part202_is_not_enacted_by_pdf_url(self):
        row=self.row("nydfs-part-202-proposal-2026")
        self.assertEqual(row["seen_http_status"],403)
        self.assertIsNone(row["raw_sha256"])
        self.assertIn("PROPOSAL_NOT_A_CURRENT_RULE",self.check()["source_rows"][1]["state"])
    def test_federal_rule_published_but_future_effective(self):
        row=self.row("occ-final-genius-2026")
        self.assertEqual(row["publication_date"],"2026-10-23")
        self.assertEqual(row["reported_effective_date"],"2027-01-18")
        self.assertIn("FUTURE_EFFECTIVE",self.check()["source_rows"][2]["state"])
    def test_uk_fca_regime_future_and_not_us_issuer(self):
        row=self.row("fca-crypto-regime-2027")
        self.assertEqual(row["reported_effective_date"],"2027-10-25")
        self.assertEqual(row["jurisdiction"],"UK")
        self.assertIn("FUTURE_EFFECTIVE",self.check()["source_rows"][3]["state"])
    def test_all_sources_are_not_global_coverage(self):
        out=self.check()
        self.assertEqual(out["covered_jurisdictions"],["UK","US-FEDERAL","US-NY"])
        self.assertNotIn("EU",out["covered_jurisdictions"])
    def test_unverified_proposal_does_not_become_operative(self):
        self.row("nydfs-part-202-proposal-2026")["active_at_observation"]="EFFECTIVE"
        with self.assertRaisesRegex(ValueError,"PROPOSAL_MISREPRESENTED_AS_LAW"):self.check()
    def test_nydfs_proposal_missing_asof_does_not_grant_truth(self):
        self.row("nydfs-part-202-proposal-2026")["raw_sha256"]="a"*64
        with self.assertRaisesRegex(ValueError,"PROPOSAL_NOT_INDEPENDENTLY_FETCHED"):self.check()
    def test_nydfs_2022_not_assumed_current_or_withdrawn(self):
        self.row("nydfs-usd-stablecoin-guidance-2022")["active_at_observation"]="EFFECTIVE_COMPLIANT"
        with self.assertRaisesRegex(ValueError,"2022_GUIDANCE_CURRENTNESS_UNQUALIFIED"):self.check()
    def test_false_2026_oc_c_effective_refused(self):
        self.row("occ-final-genius-2026")["reported_effective_date"]="2026-10-23"
        with self.assertRaisesRegex(ValueError,"FUTURE_RULE_CLAIM_UNQUALIFIED"):self.check()
    def test_false_2026_uk_regime_effective_refused(self):
        self.row("fca-crypto-regime-2027")["reported_effective_date"]="2026-10-25"
        with self.assertRaisesRegex(ValueError,"FUTURE_RULE_CLAIM_UNQUALIFIED"):self.check()
    def test_future_source_before_publication_refused(self):
        self.row("occ-final-genius-2026")["publication_date"]="2026-12-03"
        with self.assertRaisesRegex(ValueError,"FUTURE_PUBLICATION_IMPOSSIBLE"):self.check()
    def test_cross_jurisdiction_swap_refused(self):
        self.row("fca-crypto-regime-2027")["jurisdiction"]="US-NY"
        with self.assertRaisesRegex(ValueError,"WRONG_JURISDICTION_OR_STATUS"):self.check()
    def test_wrong_source_scope_count_refused(self):
        self.record["sources"].pop()
        with self.assertRaisesRegex(ValueError,"FOUR_SCOPED_SOURCES_REQUIRED"):self.check()
    def test_duplicate_source_id_refused(self):
        self.record["sources"][1]["id"]="nydfs-usd-stablecoin-guidance-2022"
        with self.assertRaisesRegex(ValueError,"SOURCE_SCOPE_OR_DUPLICATE"):self.check()
    def test_http_200_requires_exact_sha_and_bytes(self):
        self.row("occ-final-genius-2026")["raw_sha256"]=None
        with self.assertRaisesRegex(ValueError,"READABLE_SOURCE_DIGEST_MISSING"):self.check()
    def test_regulatory_binding_is_a_human_question_not_auto_compliance(self):
        self.row("occ-final-genius-2026")["applicability"]="COMPLIANT_GLOBAL"
        with self.assertRaisesRegex(ValueError,"FALSE_APPLICABILITY_CONCLUSION"):self.check()
    def test_new_2027_asof_requires_method_review(self):
        with self.assertRaisesRegex(ValueError,"ADDITIONAL_ASOF_REQUIRES_VERSION_REVIEW"):
            validate_source_status(self.record,"2027-02-01")
    def test_publication_is_not_application(self):
        self.record["publication_status_is_not_legal_applicability"]=False
        with self.assertRaisesRegex(ValueError,"INVALID_REGULATORY_BOUNDARY"):self.check()

if __name__=="__main__":unittest.main(verbosity=2)
