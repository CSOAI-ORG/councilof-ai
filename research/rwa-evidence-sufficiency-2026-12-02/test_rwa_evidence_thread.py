#!/usr/bin/env python3
"""Existing Council Evidence Fabric 3-node RLUSD temporal graph controls."""
import copy
import json
import pathlib
import unittest
from rlusd_evidence_event import load_fabric
from rwa_evidence_thread import build_thread,check_event_doc,GRAPH_SCHEMA
from rwa_regulatory_status import validate_source_status

DIR=pathlib.Path(__file__).resolve().parent
REPO_FABRIC=DIR.parents[1] / "packages" / "evidence-fabric" / "event.py"
FABRIC_FILE=REPO_FABRIC if REPO_FABRIC.is_file() else DIR/"pinned_evidence_event.py"
FABRIC=load_fabric(FABRIC_FILE)
ATT=json.loads((DIR/"rlusd-oct2026-attestation-scope.json").read_text())
RL=json.loads((DIR/"rlusd-actual-issuer-accountroot.json").read_text())
LAW=json.loads((DIR/"rwa-regulatory-temporal-sources.json").read_text())
ACCT=json.loads((DIR/"rlusd-spine-partial-evidence-event.json").read_text())
METHOD=(DIR/"rwa_evidence_thread.py").read_bytes()
DATE="2026-12-02T04:40:00+00:00"

def get(att=None,rl=None,law=None,acc=None):
    return build_thread(
      copy.deepcopy(att if att is not None else ATT),
      copy.deepcopy(rl if rl is not None else RL),
      copy.deepcopy(law if law is not None else LAW),
      copy.deepcopy(acc if acc is not None else ACCT),
      METHOD,FABRIC,DATE)

class ThreadTest(unittest.TestCase):
    def test_three_events_only_original_fabric(self):
        events=get()["events"]
        self.assertEqual(len(events),3)
        for ev in events:self.assertTrue(check_event_doc(ev,FABRIC))
        self.assertEqual([e["state"] for e in events],["PARTIAL","PARTIAL","UNCHECKABLE"])
    def test_canonical_event_ids_pinned(self):
        events=get()["events"]
        self.assertEqual(events[0]["event_id"],"sha256:ea83c3eca9923ad0b3c114acc143a4b7b35bdca2e87d292d062cdaeaf42f1c11")
        self.assertEqual(events[1]["event_id"],"sha256:61d8fae6c7d919e73e938f18555baa69f5189dd3dacdeacb905bd12289a75b45")
        self.assertEqual(events[2]["event_id"],"sha256:9349d81f40453f297245f8f761591c23d5cbda510dd76125520379d7444445b6")
    def test_report_captured_values_and_asof(self):
        r=get()["events"][1]
        self.assertEqual(r["declared"]["as_of"],"2026-10-30")
        self.assertEqual(r["declared"]["reported_reserve_usd"],"2563810766")
        self.assertEqual(r["declared"]["liabilities_reported_units"],"2431297558")
        self.assertEqual(r["observed"]["calculated_report_date_surplus_usd"],"132513208")
        self.assertEqual(r["observed"]["calculated_report_date_coverage_percent"],"105.4503")
        self.assertEqual(r["observed"]["verification_tier"],"ISSUER_HOSTED_DOCUMENT_HASH_PLUS_EXPLICIT_VISUAL_TRANSCRIPTION")
    def test_graph_three_nodes_two_dependencies_no_false_supersession(self):
        d=get()["thread"]
        self.assertEqual(d["schema"],GRAPH_SCHEMA)
        self.assertEqual(len(d["events"]),3)
        self.assertEqual(len(d["dependencies"]),2)
        self.assertTrue(all(e["relation"]=="COMPARE_AS_INCOMPARABLE_SCOPE_NOT_SUPERSEDE" for e in d["dependencies"]))
        self.assertEqual(d["source_relation"],"DID_NOT_SUPERSEDE_OR_CERTIFY_ORIGINAL_DOCUMENT")
    def test_temporal_join_is_uncheckable_not_conflict_proof(self):
        d=get()
        ev=d["events"][2]
        self.assertEqual(ev["state"],"UNCHECKABLE")
        self.assertIsNone(ev["value"])
        self.assertEqual(ev["observed"]["comparison_state"],"HOLD_SCOPE_AND_TIME_NOT_COMPARABLE")
        self.assertEqual(ev["observed"]["source_age_days"],33)
    def test_no_jurisdiction_auto_approved(self):
        d=get()["thread"]
        self.assertEqual(d["global_legal_coverage"],"NOT_ESTABLISHED")
        self.assertEqual(d["actual_regulatory_applicability"],"HUMAN_REVIEW_REQUIRED")
        self.assertEqual(len(d["regulatory_versions"]),4)
        self.assertTrue(all(x["legal_applicability"]=="HUMAN_REVIEW_REQUIRED" for x in d["regulatory_versions"]))
    def test_nydfs_proposal_does_not_replace_issued_2022_guidance(self):
        d=get()["thread"]
        s={x["id"]:x["state"] for x in d["regulatory_versions"]}
        self.assertEqual(s["nydfs-part-202-proposal-2026"],"UNAVAILABLE_PROPOSAL_NOT_A_CURRENT_RULE")
        self.assertIn("REVIEW",s["nydfs-usd-stablecoin-guidance-2022"])
    def test_occ_future_and_uk_future_not_current(self):
        d=get()["thread"]
        s={x["id"]:x["state"] for x in d["regulatory_versions"]}
        self.assertEqual(s["occ-final-genius-2026"],"PUBLISHED_FUTURE_EFFECTIVE_NOT_CURRENT")
        self.assertEqual(s["fca-crypto-regime-2027"],"PUBLISHED_FUTURE_EFFECTIVE_NOT_CURRENT")
    def test_graph_is_plain_jcs_hash_not_signed_merkle_or_scitt(self):
        d=get()["thread"]
        self.assertIsNone(d["signed_root"])
        self.assertIsNone(d["scitt_receipt"])
        self.assertIsNone(d["ots_receipt"])
        h=d.pop("graph_plain_jcs_sha256_not_merkle")
        from hashlib import sha256
        self.assertEqual(sha256(FABRIC.jcs(d)).hexdigest(),h)
    def test_graph_is_deterministic(self):
        self.assertEqual(get()["thread"],get()["thread"])
    def test_no_crypto_signature_or_unearned_grade(self):
        for ev in get()["events"]:
            self.assertIsNone(ev["signature"])
            self.assertEqual(ev["anchors"]["ots"],"none")
            self.assertIsNone(ev["value"])
            self.assertEqual(ev["negative_control"]["got"],"NOT_RUN")
    def test_failed_canonical_event_does_not_join(self):
        a=copy.deepcopy(ACCT);a["observed"]["ledger_index"]+=1
        with self.assertRaisesRegex(ValueError,"ACCOUNTROOT_EVENT_NOT_QUALIFIED"):
            get(acc=a)
    def test_changed_issuer_ledger_index_does_not_reuse_old_event(self):
        r=copy.deepcopy(RL);r["two_endpoint_comparison"]["ledger_index"]+=1
        with self.assertRaisesRegex(ValueError,"ACCOUNTROOT_EVENT_LEDGER_INDEX_MISMATCH"):
            get(rl=r)
    def test_changed_october_report_sha_does_not_join(self):
        r=copy.deepcopy(ATT);r["sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"UNPINNED_ORIGINAL_REPORT"):get(att=r)
    def test_forged_human_or_settlement_claim_not_in_graph(self):
        g=get()["thread"]
        self.assertIsNone(g["human_decision_receipt"])
        self.assertIsNone(g["institutional_effect_receipt"])
        self.assertFalse(g["asset_transfer"])
        self.assertFalse(g["customer_payment"])
    def test_source_pdf_is_not_refetched_by_graph_builder(self):
        d=get()
        self.assertFalse(d["report_join"]["issuer_source_report"]["pdf_bytes_independently_re_read"])
    def test_original_method_hash_is_present(self):
        ev=get()["events"][1]
        from hashlib import sha256
        self.assertEqual(ev["method"]["code_sha256"],sha256(METHOD).hexdigest())
    def test_forged_regulatory_current_status_refused(self):
        r=copy.deepcopy(LAW)
        r["sources"][2]["reported_effective_date"]="2026-10-23"
        with self.assertRaisesRegex(ValueError,"FUTURE_RULE_CLAIM_UNQUALIFIED"):get(law=r)
    def test_graph_file_exact_repro(self):
        d=json.loads((DIR/"rwa-rlusd-evidence-thread.json").read_text())
        self.assertEqual(d["thread"]["graph_plain_jcs_sha256_not_merkle"],
                         get()["thread"]["graph_plain_jcs_sha256_not_merkle"])
        self.assertEqual([x["event_id"] for x in d["events"]],[x["event_id"] for x in get()["events"]])

if __name__=="__main__":unittest.main(verbosity=2)
