#!/usr/bin/env python3
"""Real source-derived, unsigned Venturi 0.2 RWA capsule interoperability."""
import copy,json,pathlib,unittest
from rwa_venturi_capsule_candidate import (
    SCHEMA,BATCH_SCHEMA,AUTHORITY,VENTURI_SHA,load_venturi,build,MAX_CAPSULE_BYTES
)
from rlusd_evidence_event import load_fabric
HERE=pathlib.Path(__file__).resolve().parent
REPO=HERE.parents[1]
ORIGINAL_VENTURI=REPO/"packages"/"venturi-capsule"/"venturi_capsule.py"
VENTURI_FILE=ORIGINAL_VENTURI if ORIGINAL_VENTURI.is_file() else HERE/"venturi_ref"/"venturi_capsule.py"
ORIGINAL_FABRIC=REPO/"packages"/"evidence-fabric"/"event.py"
FABRIC_FILE=ORIGINAL_FABRIC if ORIGINAL_FABRIC.is_file() else HERE/"pinned_evidence_event.py"
VENTURI=load_venturi(VENTURI_FILE)
FABRIC=load_fabric(FABRIC_FILE)
THREAD=json.loads((HERE/"rwa-rlusd-evidence-thread.json").read_text())
LAW=json.loads((HERE/"rwa-regulatory-temporal-sources.json").read_text())
ATT=json.loads((HERE/"rlusd-oct2026-attestation-scope.json").read_text())
TERMS=json.loads((HERE/"rlusd-terms-2026-11-16-source-readback.json").read_text())
METHOD=(HERE/"rwa_venturi_capsule_candidate.py").read_bytes()
SAVED=json.loads((HERE/"rwa-venturi-capsule-research.json").read_text())
def get(thread=None,law=None,att=None,terms=None,method=METHOD):
 return build(copy.deepcopy(THREAD if thread is None else thread),
              copy.deepcopy(LAW if law is None else law),
              copy.deepcopy(ATT if att is None else att),
              copy.deepcopy(TERMS if terms is None else terms),
              VENTURI,FABRIC,method)

class RwaCapsuleInteropTest(unittest.TestCase):
 def test_existing_council_schema_is_used(self):
  r=get()
  self.assertEqual(r["schema"],BATCH_SCHEMA)
  self.assertEqual(r["capsule_count"],3)
  self.assertEqual([x["schema"] for x in r["capsules"]],[SCHEMA]*3)
  self.assertEqual([x["measurement_state"] for x in r["capsules"]],
                   ["PARTIAL","PARTIAL","UNCHECKABLE"])
 def test_exact_research_ids_reproducible(self):
  actual=[c["capsule_id"] for c in get()["capsules"]]
  self.assertEqual(actual,[
   "d8f0057e74e1933176fd50b3804bd402da36f5fa31ace6cd4d3f371470892d2c",
   "5c6ae32706631a1106215a618accdfe5889a6a5384081ec67e3a4c132d3109be",
   "e480f8ae6f93800e576fcff8b4894303d23a81a10808527b17fc44c272fba611"
  ])
 def test_rfc6962_root_from_original_reference(self):
  r=get()
  self.assertEqual(r["batch_unsigned_rfc6962_merkle_root"],
                   "1b9c775b00ad34d9d76d3bc7d5ec5c0d7e54db18529e5552a4c3c614d1bc3c0e")
  self.assertEqual(VENTURI.merkle_root([c["capsule_id"] for c in r["capsules"]]),
                   r["batch_unsigned_rfc6962_merkle_root"])
 def test_independent_jcs_and_capsule_id_agree(self):
  for c in get()["capsules"]:
   payload={k:v for k,v in c.items() if k!="capsule_id"}
   self.assertEqual(c["capsule_id"],VENTURI.capsule_id(c))
   self.assertEqual(VENTURI.canon(c),FABRIC.jcs(c))
   self.assertEqual(c["capsule_id"],VENTURI.sha(FABRIC.jcs(payload)))
 def test_stays_under_3kb_per_capsule(self):
  for cap in get()["capsules"]:
   self.assertLessEqual(len(VENTURI.canon(cap)),MAX_CAPSULE_BYTES)
 def test_signed_claims_are_disabled(self):
  r=get()
  for name in ("receipt","signer","ots","scitt"):self.assertIsNone(r[name])
  for name in ("admitted_to_gspc","official_measurement","published_signed_index","execution_authority"):
   self.assertFalse(r[name])
 def test_authority_reference_is_never_member_approval(self):
  for c in get()["capsules"]:
   self.assertEqual(c["authority_state"],AUTHORITY)
   self.assertIsNone(c["effect_reference"])
   self.assertIsNone(c["correction_pointer"])
 def test_historic_sets_not_conflated(self):
  r=get()
  self.assertTrue(r["historic_a2a_33_batch_unchanged"])
  self.assertTrue(r["historic_bft_33_roles_unrelated"])
  self.assertTrue(r["gspc_34_axes_not_an_asset_score"])
 def test_no_us_issuer_eu_provision_backfill(self):
  r=get()
  self.assertIsNone(r["provision_binding"])
  self.assertEqual(r["provision_binding_omission"],
                  "FROZEN_EU_CELEX_417_NOT_JURISDICTIONAL_PROOF_FOR_US_ISSUER")
  self.assertNotIn("provisions",r["capsules"][0])
 def test_real_issuer_report_is_oct30_all_networks(self):
  cap=get()["capsules"][1]
  self.assertEqual(cap["declared"]["date"],"2026-10-30")
  self.assertEqual(cap["declared"]["networks"],"ALL_APPROVED_NETWORKS")
  self.assertEqual(cap["observed"]["calculated_surplus_usd"],"132513208")
 def test_cross_network_must_be_uncheckable(self):
  cap=get()["capsules"][2]
  self.assertEqual(cap["measurement_state"],"UNCHECKABLE")
  self.assertEqual(cap["observed"]["qualifying_ledger_supply"],"UNMEASURED")
  self.assertEqual(cap["differential"]["issuer_to_trustee_rights_asof_report"],"NOT_ESTABLISHED")
 def test_forged_legal_conclusion_not_an_extra_capsule(self):
  cap=get()["capsules"][2]
  self.assertFalse(cap["differential"]["network_and_date_equivalence"])
  self.assertEqual(cap["differential"]["real_human_authority"],"NONE")
 def test_source_event_scope_tamper_refused(self):
  t=copy.deepcopy(THREAD)
  t["events"][2]["state"]="CONSISTENT"
  with self.assertRaisesRegex(ValueError,"SOURCE_EVENT_SCOPE_UNQUALIFIED"):get(thread=t)
 def test_pdf_financial_sum_tamper_refused(self):
  a=copy.deepcopy(ATT);a["report_dates"][1]["assets"]["cash_usd_deposits"]="1"
  with self.assertRaisesRegex(ValueError,"RESERVE_TABLE_SUM_DISAGREES"):get(att=a)
 def test_regulation_future_date_tamper_refused(self):
  law=copy.deepcopy(LAW);law["sources"][2]["reported_effective_date"]="2026-10-23"
  with self.assertRaisesRegex(ValueError,"FUTURE_RULE_CLAIM_UNQUALIFIED"):get(law=law)
 def test_trustee_source_change_cannot_silently_be_accepted(self):
  terms=copy.deepcopy(TERMS);terms["source_state"]="HOLD_PUBLISHER_LEGAL_CLAUSES_CHANGED_OR_MISSING"
  with self.assertRaisesRegex(ValueError,"UNQUALIFIED_ISSUER_CUSTOMER_TERMS"):get(terms=terms)
 def test_method_bytes_change_all_capsule_ids(self):
  changed=get(method=METHOD+b"\n# experiment changed")
  self.assertNotEqual([c["capsule_id"] for c in changed["capsules"]],
                      [c["capsule_id"] for c in get()["capsules"]])
 def test_pinned_original_venturi_source_prevents_unreviewed_change(self):
  import tempfile
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d)/"venturi_capsule.py"
   p.write_bytes(VENTURI_FILE.read_bytes()+b"\n# changed")
   with self.assertRaisesRegex(ValueError,"SOURCE_VENTURI_REFERENCE_CHANGED"):
    load_venturi(p)
 def test_saved_real_source_candidate_reproduced(self):
  x=get()
  self.assertEqual(SAVED["batch_unsigned_rfc6962_merkle_root"],x["batch_unsigned_rfc6962_merkle_root"])
  self.assertEqual([c["capsule_id"] for c in SAVED["capsules"]],[c["capsule_id"] for c in x["capsules"]])
 def test_3kb_contract_is_explicitly_scoped_unsigned(self):
  self.assertIn("RESEARCH_ONLY_UNSIGNED",get()["title"])
  self.assertEqual(get()["readback_claim"],"SOURCE_DATA_AND_METHOD_ONLY_NOT_LEGAL_OWNERSHIP_OR_SETTLEMENT")

if __name__=="__main__":unittest.main(verbosity=2)
