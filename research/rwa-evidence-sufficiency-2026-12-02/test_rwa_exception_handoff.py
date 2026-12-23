#!/usr/bin/env python3
"""RWA source impact triage: actual observations, prospective human cases only."""
import copy,json,pathlib,unittest
from rwa_exception_handoff import SCHEMA, CASE_SCHEMA, build, source_controls, sha, VALID_MODES

HERE=pathlib.Path(__file__).resolve().parent
NAMES=("rwa-rlusd-evidence-thread.json","rwa-venturi-capsule-research.json",
       "rlusd-followup-source-diff.json","rlusd-terms-followup-source-readback.json",
       "rlusd-role-timeline.json","rwa-regulatory-scope-report.json")
INPUTS=[json.loads((HERE/f).read_text()) for f in NAMES]
PUBLIC=json.loads((HERE/"rwa-exception-public-triage.json").read_text())
SIM=json.loads((HERE/"rwa-exception-consequential-review-simulation.json").read_text())
def inputs():return copy.deepcopy(INPUTS)
def run(mode="PUBLIC_RESEARCH_ONLY",inp=None):
 return build(*(inputs() if inp is None else inp),mode=mode)

class RwaCaseHandoffTest(unittest.TestCase):
 def test_public_only_no_human_cases(self):
  q=run()
  self.assertEqual(q["schema"],SCHEMA)
  self.assertEqual(q["mode"],"PUBLIC_RESEARCH_ONLY")
  self.assertEqual(q["cases_submitted_to_him"],0)
  self.assertEqual(q["qualified_human_decisions"],0)
  self.assertEqual(q["human_candidate_count"],0)
  self.assertEqual(len(q["review_candidates"]),2)
  self.assertEqual(len(q["source_recoveries"]),1)
 def test_actual_routine_ledger_advance_no_human(self):
  q=run()
  self.assertEqual(q["monitoring"][0]["from"],108708008)
  self.assertEqual(q["monitoring"][0]["to"],108708024)
  self.assertEqual(q["monitoring"][0]["new_professional_review_tasks"],0)
 def test_identical_current_terms_no_human_queue(self):
  q=run()
  self.assertEqual(q["monitoring"][1]["state"],"NO_TYPED_SOURCE_CHANGE")
  self.assertEqual(q["monitoring"][1]["new_professional_review_tasks"],0)
 def test_regulatory_html_drift_is_source_triage_not_legislative_effect(self):
  q=run()
  self.assertEqual(q["technical_source_triage_count"],2)
  self.assertEqual({x["topic"] for x in q["review_candidates"]},
    {"nydfs_usd_stablecoin_guidance_2022","fca_crypto_regime_2027"})
  self.assertTrue(all(x["routing_class"]=="PROPOSED_SOURCE_NORMALISER_TRIAGE" for x in q["review_candidates"]))
  self.assertTrue(all(x["assigned_reviewer_identity"] is None for x in q["review_candidates"]))
 def test_unavailable_nydfs_proposal_is_source_recovery_not_current_law(self):
  q=run()
  self.assertEqual(q["source_recoveries"][0]["routing_class"],"SOURCE_RECOVERY_NOT_LEGAL_CLEARANCE")
  self.assertFalse(q["source_recoveries"][0]["source_bytes_verified_available"])
  self.assertIsNone(q["source_recoveries"][0]["source_bytes_sha256"])
  self.assertFalse(q["source_recoveries"][0]["real_HIM_case_created"])
 def test_future_occ_and_fca_not_human_reviews_today(self):
  q=run()
  self.assertEqual(len(q["regulatory_future"]),2)
  self.assertTrue(all(x["state"]=="FUTURE_EFFECTIVE_MONITOR_ONLY" for x in q["regulatory_future"]))
  self.assertTrue(all(x["human_review_request_now"] is False for x in q["regulatory_future"]))
 def test_financial_pledge_simulation_two_additional_only(self):
  q=run("PLEDGE_REVIEW_SIMULATION")
  self.assertEqual(q["human_candidate_count"],2)
  self.assertEqual(len(q["review_candidates"]),4)
  self.assertEqual(q["cases_submitted_to_him"],0)
  self.assertEqual(q["production_authority"],False)
  self.assertEqual(q["qualified_human_decisions"],0)
 def test_redemption_simulation_same_candidate_digests(self):
  a=run("PLEDGE_REVIEW_SIMULATION")
  b=run("REDEEM_REVIEW_SIMULATION")
  self.assertEqual([x["case_id"] for x in a["review_candidates"]],
                  [x["case_id"] for x in b["review_candidates"]])
 def test_financial_data_request_not_legal_claim(self):
  q=run("PLEDGE_REVIEW_SIMULATION")
  c=q["review_candidates"][0]
  self.assertEqual(c["routing_class"],"PROPOSED_FINANCIAL_DATA_REVIEW")
  self.assertEqual(c["proposed_owner_role"],"FINANCIAL_RISK_ANALYST")
  self.assertFalse(c["actual_asset_or_money_effect"])
  self.assertIsNone(c["assigned_reviewer_identity"])
 def test_customer_entitlement_requires_actual_institution_principal(self):
  q=run("PLEDGE_REVIEW_SIMULATION")
  c=q["review_candidates"][1]
  self.assertEqual(c["routing_class"],"PROPOSED_LEGAL_AND_ENTITLEMENT_REVIEW")
  self.assertIn("CUSTOMER_ENTITLEMENT_OWNER",c["proposed_owner_role"])
  self.assertFalse(c["authenticated_institutional_mandate"])
  self.assertFalse(c["professional_competence_evaluated"])
 def test_each_proposed_case_has_exact_source_and_event_links(self):
  q=run("PLEDGE_REVIEW_SIMULATION")
  ids={x["event_id"] for x in INPUTS[0]["events"]}
  for x in q["review_candidates"]:
   self.assertEqual(x["schema"],CASE_SCHEMA)
   self.assertEqual(x["scope"],"HISTORICAL_PUBLIC_RESEARCH_ONLY")
   self.assertTrue(set(x["source_evidence_event_ids"]).issubset(ids))
   self.assertEqual(len(x["case_id"]),28)
   self.assertTrue(x["case_id"].startswith("rwa-"))
 def test_case_ids_unique_even_across_public_recovery(self):
  q=run("PLEDGE_REVIEW_SIMULATION")
  ids=[x["case_id"] for x in q["review_candidates"]+q["source_recoveries"]]
  self.assertEqual(len(ids),len(set(ids)))
 def test_repeat_run_same_cases_no_unbounded_growth(self):
  a=run("PLEDGE_REVIEW_SIMULATION")
  b=run("PLEDGE_REVIEW_SIMULATION")
  self.assertEqual(a,b)
  self.assertEqual(len(a["review_candidates"]),4)
 def test_reject_unknown_action_or_executable_command(self):
  for x in ("TRANSFER","PLEDGE_REAL","SETTLE","HIM_APPROVED","GLOBAL_COMPLIANT"):
   with self.subTest(x=x),self.assertRaisesRegex(ValueError,"REAL_EFFECTS_NOT_AN_AVAILABLE_MODE"):
    run(x)
 def test_forged_graph_unsigned_sha_fails_preflight(self):
  arr=inputs();arr[0]["thread"]["graph_plain_jcs_sha256_not_merkle"]="f"*64
  with self.assertRaisesRegex(ValueError,"PINNED_EVIDENCE_GRAPH_UNQUALIFIED"):
   run(inp=arr)
 def test_mutated_graph_event_id_rejected(self):
  arr=inputs();arr[0]["events"][1]["declared"]["reported_reserve_usd"]="123"
  with self.assertRaisesRegex(ValueError,"EVIDENCE_EVENT_ID_AND_SCHEMA_UNQUALIFIED"):
   run(inp=arr)
 def test_forged_graph_with_same_saved_digest_rejected(self):
  arr=inputs();arr[0]["thread"]["asset_transfer"]=True
  with self.assertRaisesRegex(ValueError,"GRAPH_JCS_REPLAY_MISMATCH"):
   run(inp=arr)
 def test_forged_native_capsule_bytes_rejected(self):
  arr=inputs();arr[1]["capsules"][1]["declared"]["reported_reserves_usd"]="4"
  with self.assertRaisesRegex(ValueError,"VENTURI_CAPSULE_JCS_REPLAY_MISMATCH"):
   run(inp=arr)
 def test_forged_root_rejected(self):
  arr=inputs();arr[1]["batch_unsigned_rfc6962_merkle_root"]="a"*64
  with self.assertRaisesRegex(ValueError,"CAPSULE_SOURCE_AND_ROOT_MISMATCH"):
   run(inp=arr)
 def test_unsigned_capsules_cannot_become_signed(self):
  arr=inputs();arr[1]["signer"]={"kid":"fake"}
  with self.assertRaisesRegex(ValueError,"UNSUPPORTED_CAPSULE_AUTHORISATION"):
   run(inp=arr)
 def test_eu_417_provision_bindings_not_applicable_to_rlusd(self):
  arr=inputs();arr[1]["provision_binding"]=[{"id":"EU"}]
  with self.assertRaisesRegex(ValueError,"UNSUPPORTED_GLOBAL_REGULATORY_OR_GSPC_ADMISSION"):
   run(inp=arr)
 def test_forged_human_mandate_refused(self):
  arr=inputs();arr[4]["HIM_review_candidate"]["mandate_verified"]=True
  with self.assertRaisesRegex(ValueError,"HOLDER_LEGAL_AUTHORITY_UNQUALIFIED"):
   run(inp=arr)
 def test_real_issuer_trustee_roles_not_replaceable_by_volunteers(self):
  arr=inputs();arr[4]["HIM_review_candidate"]["needed_roles"][0]="STUDENT"
  with self.assertRaisesRegex(ValueError,"HOLDER_LEGAL_AUTHORITY_UNQUALIFIED"):
   run(inp=arr)
 def test_future_regulation_falsified_refused(self):
  arr=inputs();arr[5]["source_rows"][2]["state"]="CURRENT_AND_COMPLIANT"
  with self.assertRaisesRegex(ValueError,"FUTURE_RULE_MISCLASSIFIED"):run(inp=arr)
 def test_proposed_nydfs_source_becoming_available_not_silently_cleared(self):
  arr=inputs();arr[5]["live_http_capture"]["sources"][1]["state"]="NOW_IN_FORCE"
  q=run(inp=arr)
  self.assertEqual(q["qualified_human_decisions"],0)
  self.assertEqual(q["cases_submitted_to_him"],0)
  self.assertEqual(len(q["source_recoveries"]),0)
 def test_ledger_progress_forged_review_changed_refused(self):
  arr=inputs();arr[2]["frozen_to_fluid_comparison"]["state"]="REVIEW_SOURCE_OR_CONTROL_CHANGE_CANDIDATE"
  with self.assertRaisesRegex(ValueError,"ACTUAL_ROUTINE_LEDGER_STATE_NOT_REPRODUCED"):run(inp=arr)
 def test_unchanged_current_terms_forged_clause_change_refused(self):
  arr=inputs();arr[3]["comparison_to_prior"]["state"]="HOLD_SELECTED_CLAUSE_CHANGE_HUMAN_REVIEW"
  with self.assertRaisesRegex(ValueError,"TERMS_HAVE_CHANGED_OR_NOT_PINNED"):run(inp=arr)
 def test_source_corrections_always_unpublished(self):
  q=run("PLEDGE_REVIEW_SIMULATION")
  self.assertFalse(q["corrected_historical_capsules"])
  self.assertTrue(all(x["correction_published"] is False for x in q["review_candidates"]+q["source_recoveries"]))
 def test_challenge_cannot_impersonate_registered_him_framework(self):
  q=run("PLEDGE_REVIEW_SIMULATION")
  self.assertFalse(q["legacy_him_rwa_framework_supported"])
  self.assertEqual(q["known_unsignable_authority"],"NOT_AUTHENTICATED_NOT_ENROLLED")
 def test_outbound_ops_never_called_from_pure_builder(self):
  import urllib.request
  old=urllib.request.urlopen
  def fail(*a,**k):raise AssertionError("unexpected outbound network")
  urllib.request.urlopen=fail
  try:q=run("PLEDGE_REVIEW_SIMULATION")
  finally:urllib.request.urlopen=old
  self.assertEqual(q["cases_submitted_to_him"],0)
 def test_frozen_public_output_matches_rebuild(self):
  self.assertEqual(PUBLIC,run())
  self.assertEqual(SIM,run("PLEDGE_REVIEW_SIMULATION"))

if __name__=="__main__":
 unittest.main(verbosity=2)
