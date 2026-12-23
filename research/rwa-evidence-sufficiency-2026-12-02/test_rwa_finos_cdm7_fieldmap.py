#!/usr/bin/env python3
"""FINOS CDM 7.0.0 source-pinned research fieldmap refuses invented standards conformance."""
import copy,json,pathlib,unittest
from unittest.mock import patch
from rwa_finos_cdm7_fieldmap import (
  SCHEMA,REV,ROOT,FILES,GRAPH_ROOT,UNSIGNED_ROOT,build,read_sources
)
DIR=pathlib.Path(__file__).resolve().parent
GRAPH=json.loads((DIR/"rwa-rlusd-evidence-thread.json").read_text())
CAPS=json.loads((DIR/"rwa-venturi-capsule-research.json").read_text())
ROLE=json.loads((DIR/"rlusd-role-timeline.json").read_text())
REPORT=json.loads((DIR/"rwa-finos-cdm7-fieldmap.json").read_text())
def fresh(g=None,c=None,r=None):
 return build(copy.deepcopy(g if g is not None else GRAPH),copy.deepcopy(c if c is not None else CAPS),
              copy.deepcopy(r if r is not None else ROLE))
class Cdm7FieldmapTest(unittest.TestCase):
 def test_cdm_current_release_and_source_pins(self):
  r=fresh()
  self.assertEqual(r["schema"],SCHEMA)
  self.assertEqual(r["cdm_model_version"],"7.0.0")
  self.assertEqual(r["cdm_source_commit"],REV)
  self.assertEqual(len(r["source_manifests"]),4)
  self.assertEqual({x["id"] for x in r["source_manifests"]},set(FILES))
 def test_original_four_external_sources_rechecked(self):
  self.assertEqual(len(REPORT["actual_finos_source_recheck"]),4)
  self.assertEqual([x["source_sha256"] for x in REPORT["source_manifests"]],
                   [x["source_sha256"] for x in REPORT["actual_finos_source_recheck"]])
 def test_digital_asset_is_not_assumed_for_tokenised_underlying_security(self):
  x=fresh()["asset_choice_semantics"]
  self.assertTrue(x["no_false_native_digital_asset_assignment"])
  self.assertIn("excludes",x["important_limit"])
  self.assertIn("UNDETERMINED",x["rlusd_classification"])
 def test_tokenised_asset_wg_not_a_ratified_rosetta_type(self):
  x=fresh()
  self.assertEqual(x["tokenised_asset_type"],"ROADMAP_ITEM_NO_IMPLEMENTED_TYPE_CLAIM")
  self.assertFalse(x["deliverable_gates"]["valid_cdm7_schema_validation"])
  self.assertFalse(x["deliverable_gates"]["accepted_finos_working_group_contribution"])
 def test_issuer_and_trustee_not_conflated(self):
  x=fresh()["proposed_business_terms"]
  self.assertNotEqual(x["issuer_as_published"],x["collateral_trustee_as_published"])
  self.assertIn("Customer",ROLE["issuer_terms"]["direct_redemption_customer_requirement"].replace("CUSTOMER","Customer"))
 def test_cdm_business_event_and_settlement_are_unknown(self):
  r=fresh()["proposed_business_terms"]
  for key in ("trade_state","business_event","settlement_event","cash_leg","asset_transfer_event","control_register_reference"):
   self.assertIsNone(r[key])
 def test_cdm_identifier_dti_not_fabricated(self):
  r=fresh()
  self.assertEqual(r["digital_token_identifier"],"NOT_OBSERVED_OR_VALIDATED")
  self.assertFalse(r["deliverable_gates"]["verified_dti"])
 def test_evidence_graph_and_venturi_binding_exact(self):
  x=fresh()["evidence_sidecar_links"]
  self.assertEqual(x["canonical_evidence_thread_sha256"],GRAPH_ROOT)
  self.assertEqual(x["unsigned_venturi_rfc6962_root"],UNSIGNED_ROOT)
  self.assertEqual(x["capsule_ids"],[v["capsule_id"] for v in CAPS["capsules"]])
  self.assertEqual(x["issuer_ledger_event_id"],GRAPH["events"][0]["event_id"])
 def test_source_commit_pins_genuine_finos_not_random_repo(self):
  self.assertTrue(all(x["source_url"].startswith(ROOT) for x in fresh()["source_manifests"]))
 def test_false_issuer_entitlement_is_always_unreviewed(self):
  r=fresh()["deliverable_gates"]
  self.assertFalse(r["qualified_legal_title"])
  self.assertFalse(r["authenticated_issuer_contract"])
  self.assertFalse(r["institution_human_authenticated"])
 def test_scitt_and_gspc_not_claimed_by_external_fieldmap(self):
  r=fresh()["deliverable_gates"]
  self.assertFalse(r["scitt_ts_receipt_issued"])
  self.assertFalse(r["gspc_measurement_officially_admitted"])
 def test_financial_payment_not_done(self):
  self.assertFalse(fresh()["deliverable_gates"]["money_settlement_observed"])
 def test_original_graph_digest_tamper_refused(self):
  g=copy.deepcopy(GRAPH);g["thread"]["graph_plain_jcs_sha256_not_merkle"]="a"*64
  with self.assertRaisesRegex(ValueError,"WRONG_EVIDENCE_GRAPH"):fresh(g=g)
 def test_canonical_event_scope_tamper_refused(self):
  g=copy.deepcopy(GRAPH);g["events"][2]["state"]="CONSISTENT"
  with self.assertRaisesRegex(ValueError,"EVIDENCE_EVENT_SCOPE_OVERCLAIM"):fresh(g=g)
 def test_faked_signed_capsule_input_refused(self):
  c=copy.deepcopy(CAPS);c["signer"]={"claim":"institution signed"}
  with self.assertRaisesRegex(ValueError,"SIGNED_OR_OFFICIAL_CAPSULE_FALSE_CLAIM"):fresh(c=c)
 def test_role_human_false_approval_refused(self):
  r=copy.deepcopy(ROLE);r["HIM_review_candidate"]["mandate_verified"]=True
  with self.assertRaisesRegex(ValueError,"FALSE_HUMAN_AUTHORITY"):fresh(r=r)
 def test_source_drift_must_hold_not_migrate_to_future(self):
  class FakeHTTP:
   status=200
   def geturl(self):return ROOT+FILES["asset_model"][0]
   def read(self,n):return b"UNKNOWN_Rosetta_model"
   def __enter__(self):return self
   def __exit__(self,*a):pass
  with patch("urllib.request.urlopen",lambda *a,**k:FakeHTTP()):
   with self.assertRaisesRegex(ValueError,"FINOS_SOURCE_REVISION_DRIFT_HOLD"):read_sources()
 def test_current_record_same_as_rebuilt_without_extra_live_read(self):
  x=copy.deepcopy(REPORT);x.pop("actual_finos_source_recheck")
  self.assertEqual(x,fresh())
 def test_evidence_fieldmap_does_not_submit_standards_contribution_or_sales(self):
  self.assertTrue(fresh()["no_external_submission_or_sales_contact"])

if __name__=="__main__":unittest.main(verbosity=2)
