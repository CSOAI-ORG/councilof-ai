#!/usr/bin/env python3
"""Issuer/trustee/holder temporal accountability without fabricated legal authority."""
import copy,json,pathlib,unittest
from rlusd_role_timeline import (
    SCHEMA,OCC_CAS_URL,OCC_CAS_SHA,build
)
ROOT=pathlib.Path(__file__).resolve().parent
TERMS=json.loads((ROOT/"rlusd-terms-2026-11-16-source-readback.json").read_text())
REPORT=json.loads((ROOT/"rlusd-oct2026-attestation-scope.json").read_text())
OCC={"status":"OFFICIAL_CHARTER_DATE_OBSERVED","sha256":OCC_CAS_SHA}
def result(terms=None,report=None,occ=None,date="2026-12-02"):
 return build(copy.deepcopy(TERMS if terms is None else terms),
              copy.deepcopy(REPORT if report is None else report),
              copy.deepcopy(OCC if occ is None else occ),
              date)

class RoleTimelineTest(unittest.TestCase):
 def test_real_verified_occ_charter_asof(self):
  r=result()
  self.assertEqual(r["schema"],SCHEMA)
  self.assertEqual(r["official_charter"]["effective_date_as_recorded"],"2026-10-26")
  self.assertEqual(r["official_charter"]["OCC_control_number"],"2025-Charter-342347")
 def test_report_predates_public_terms(self):
  r=result()
  self.assertEqual(r["issuer_financial_report"]["accounting_as_of"],"2026-10-30")
  self.assertEqual(r["issuer_terms"]["document_last_updated"],"2026-11-16")
  self.assertTrue(r["temporal_relationships"]["report_precedes_updated_user_terms"])
 def test_charter_does_not_prove_security_interest_oct30(self):
  r=result()
  self.assertEqual(r["temporal_relationships"]["trustee_security_interest_effective_on_report_date"],
                   "NOT_PROVED_BY_CHARTER_AND_TERMS_DATES_ALONE")
  self.assertFalse(r["issuer_financial_report"]["attests_actual_trustee_role_asof_oct30"])
 def test_issuer_and_trustee_distinct(self):
  r=result()
  self.assertNotEqual(r["issuer_terms"]["stated_issuer"],r["issuer_terms"]["stated_collateral_trustee"])
 def test_redemption_customer_condition_not_automatic(self):
  r=result()
  self.assertEqual(r["issuer_terms"]["direct_redemption_customer_requirement"],
                   "PUBLISHER_STATED_CUSTOMER_AGREEMENT_REQUIRED")
  self.assertFalse(r["issuer_terms"]["individual_customer_eligibility_authenticated"])
 def test_cannot_claim_direct_withdrawal_of_reserve_assets(self):
  self.assertEqual(result()["issuer_terms"]["direct_reserve_asset_withdrawal_right"],
                   "NOT_CONFERRED_BY_CURRENT_PUBLIC_TERMS")
 def test_real_person_not_authorised(self):
  h=result()["HIM_review_candidate"]
  self.assertFalse(h["qualified_human_assigned"])
  self.assertFalse(h["mandate_verified"])
  self.assertFalse(h["case_enqueued"])
  self.assertFalse(h["root_ceremony_executed"])
 def test_lawyer_and_trustee_appropriate_roles_not_random_student(self):
  roles=result()["HIM_review_candidate"]["needed_roles"]
  self.assertIn("ISSUER_LEGAL_COUNSEL",roles)
  self.assertIn("COLLATERAL_TRUSTEE_OR_AUTHORISED_AGENT",roles)
  self.assertIn("INSTITUTION_CUSTOMER_ENTITLEMENT_OPERATOR",roles)
 def test_older_2024_indexed_date_is_not_publisher_frozen_edition(self):
  self.assertFalse(result()["temporal_relationships"]["original_2024_user_terms_cryptographically_archived"])
  self.assertFalse(result()["temporal_relationships"]["legal_change_between_2024_and_2026_qualified"])
 def test_false_current_terms_marker_refused(self):
  t=copy.deepcopy(TERMS);t["source_state"]="HOLD_PUBLISHER_LEGAL_CLAUSES_CHANGED_OR_MISSING"
  with self.assertRaisesRegex(ValueError,"ISSUER_TERMS_CLAUSE_SCOPE_UNQUALIFIED"):result(terms=t)
 def test_unknown_issuer_state_refused(self):
  t=copy.deepcopy(TERMS);t["selected_marker_checks"]["issuer_name"]=False
  with self.assertRaisesRegex(ValueError,"MISSING_RELEVANT_PUBLIC_CONTRACT_WORDING"):result(terms=t)
 def test_false_prev_law_date_refused(self):
  t=copy.deepcopy(TERMS);t["source_published_last_updated"]="2026-09-01"
  with self.assertRaisesRegex(ValueError,"TERMS_DATE_UNQUALIFIED"):result(terms=t)
 def test_false_occ_charter_refused(self):
  with self.assertRaisesRegex(ValueError,"OCC_CHARTER_UNQUALIFIED"):
   result(occ={"status":"CONDITIONAL_ONLY","sha256":OCC_CAS_SHA})
 def test_wrong_report_date_refused(self):
  x=copy.deepcopy(REPORT);x["report_dates"][1]["date"]="2026-12-01"
  with self.assertRaisesRegex(ValueError,"RESERVE_REPORT_DATE_UNQUALIFIED"):result(report=x)
 def test_future_capture_does_not_rewrite_issue_date(self):
  r=result(date="2026-12-03")
  self.assertEqual(r["issuer_terms"]["document_last_updated"],"2026-11-16")
  self.assertEqual(r["issuer_financial_report"]["accounting_as_of"],"2026-10-30")
 def test_capture_cannot_predate_terms(self):
  with self.assertRaisesRegex(ValueError,"ROLE_SOURCE_TIME_ORDER_INVALID"):result(date="2026-11-01")
 def test_actual_two_stage_charter_and_terms_not_compliance(self):
  r=result()
  self.assertFalse(r["temporal_relationships"]["current_trustee_interest_legally_adjudicated"])
  self.assertFalse(r["temporal_relationships"]["individual_redemption_entitlement_verified"])
  self.assertEqual(r["outcome"],"ROLE_TIMELINE_QUALIFIED_SOURCES_BUT_HOLDER_RIGHTS_NOT_ESTABLISHED")
 def test_saved_report_reproduces_identical_typed_scopes(self):
  r=result()
  saved=json.loads((ROOT/"rlusd-role-timeline.json").read_text())
  for k in ("official_charter","issuer_terms","issuer_financial_report","temporal_relationships","HIM_review_candidate","outcome"):
   self.assertEqual(r[k],saved[k])

if __name__=="__main__":unittest.main(verbosity=2)
