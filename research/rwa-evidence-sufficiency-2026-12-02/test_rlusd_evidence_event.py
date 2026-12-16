#!/usr/bin/env python3
"""Canonical Council Evidence Spine integration proof. No new signing/root."""
import copy
import json
import pathlib
import unittest

from rlusd_evidence_event import build_event, load_fabric, SCHEMA, FABRIC_SHA256
from rlusd_issuer_ledger import DOC

DIR=pathlib.Path(__file__).resolve().parent
REPO_FABRIC=DIR.parents[1] / "packages" / "evidence-fabric" / "event.py"
FABRIC_PATH=REPO_FABRIC if REPO_FABRIC.is_file() else DIR/"pinned_evidence_event.py"
MODULE=load_fabric(FABRIC_PATH)
RAW=(DIR/"rlusd-actual-issuer-accountroot.json").read_bytes()
REPORT=json.loads(RAW)
METHOD=(DIR/"rlusd_issuer_ledger.py").read_bytes()

class SpineTest(unittest.TestCase):
    def event(self,r=None,raw=RAW,code=METHOD):
        return build_event(r if r is not None else copy.deepcopy(REPORT),raw,MODULE,code)

    def test_valid_event_is_existing_schema(self):
        ev=self.event()
        self.assertEqual(ev["schema"],"csoai.evidence-event/0.1")
        self.assertEqual(MODULE.validate(ev),[])
        self.assertEqual(ev["state"],"PARTIAL")
        self.assertIsNone(ev["value"])

    def test_event_id_uses_canonical_real_council_jcs(self):
        ev=self.event()
        self.assertEqual(ev["event_id"],MODULE.compute_event_id(ev))
        self.assertEqual(ev["event_id"],"sha256:ea83c3eca9923ad0b3c114acc143a4b7b35bdca2e87d292d062cdaeaf42f1c11")

    def test_event_has_no_unearned_consistent(self):
        ev=self.event()
        self.assertEqual(ev["negative_control"]["got"],"NOT_RUN")
        ev["state"]="CONSISTENT";ev["event_id"]=MODULE.compute_event_id(ev)
        errors=MODULE.validate(ev)
        self.assertTrue(any("CONSISTENT needs" in x for x in errors))

    def test_event_cannot_be_silently_mutated(self):
        ev=self.event()
        ev["observed"]["ledger_index"]+=1
        self.assertIn("event_id does not match the canonical bytes",MODULE.validate(ev))

    def test_no_crypto_signature_or_anchor(self):
        ev=self.event()
        self.assertIsNone(ev["signature"])
        self.assertEqual(ev["anchors"]["ots"],"none")
        self.assertIsNone(ev["anchors"]["rekor"]["log_index"])

    def test_no_claimed_asset_rights_or_payment(self):
        ev=self.event()
        self.assertEqual(ev["observed"]["actual_token_supply"],"UNMEASURED")
        self.assertEqual(ev["observed"]["cash_settlement"],"UNMEASURED")
        self.assertEqual(ev["observed"]["beneficial_ownership"],"UNMEASURED")
        self.assertIsNone(ev["supersedes"])

    def test_method_is_bound_to_executed_code(self):
        ev=self.event()
        self.assertEqual(ev["method"]["holder"],"csoai")
        self.assertEqual(ev["method"]["version"],"0.1")
        self.assertEqual(ev["method"]["code_sha256"],MODULE.sha256_hex(METHOD))

    def test_subject_is_publisher_web_document_not_asset_issuer_key(self):
        ev=self.event()
        self.assertEqual(ev["subject"]["kind"],"web_page")
        self.assertEqual(ev["subject"]["locator"],DOC)
        self.assertEqual(ev["declared"]["issuer_statement_cryptographically_signed"],False)

    def test_false_issuer_report_does_not_create_event(self):
        report=copy.deepcopy(REPORT)
        report["published_declared_identity"]["declared_mainnet_account"]="fake"
        with self.assertRaisesRegex(ValueError,"OFFICIAL_SOURCE_ACCOUNT_IDENTITY_UNQUALIFIED"):
            self.event(report)

    def test_unqualified_rpc_does_not_create_event(self):
        report=copy.deepcopy(REPORT)
        report["two_endpoint_comparison"]["state"]="HOLD_MISMATCH"
        with self.assertRaisesRegex(ValueError,"TWO_SOURCE_ACCOUNT_OBSERVATION_UNQUALIFIED"):
            self.event(report)

    def test_forged_transfer_authority_does_not_create_event(self):
        report=copy.deepcopy(REPORT);report["may_transfer"]=True
        with self.assertRaisesRegex(ValueError,"SOURCE_REPORT_INVALID_AUTHORITY_SCOPE"):
            self.event(report)

    def test_forged_human_mandate_does_not_create_event(self):
        report=copy.deepcopy(REPORT);report["meok_human"]["mandate_verified"]=True
        with self.assertRaisesRegex(ValueError,"HUMAN_MANDATE_NOT_BOUND"):
            self.event(report)

    def test_unmatched_operator_records_cannot_be_event(self):
        report=copy.deepcopy(REPORT);report["rpc_operators"]["ripple_s1"]["ledger_index"]+=1
        with self.assertRaisesRegex(ValueError,"RPC_ACCOUNTROOT_MISMATCH"):
            self.event(report)

    def test_schema_change_refused(self):
        report=copy.deepcopy(REPORT);report["schema"]="csoai.future/10"
        with self.assertRaisesRegex(ValueError,"SOURCE_REPORT_SCHEMA_INVALID"):self.event(report)

    def test_pinned_fabric_source_cannot_drift(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path=pathlib.Path(tmp)/"event.py"
            path.write_bytes(FABRIC_PATH.read_bytes()+b"\n# changed")
            with self.assertRaisesRegex(ValueError,"PINNED_COUNCIL_EVIDENCE_FABRIC_SOURCE_CHANGED"):
                load_fabric(path)

    def test_protected_doctrine_rejects_illicit_promotional_words(self):
        ev=self.event()
        ev["claim"]["text"]="This asset is certified safe."
        ev["event_id"]=MODULE.compute_event_id(ev)
        self.assertTrue(any("doctrine word" in x for x in MODULE.validate(ev)))

    def test_pretty_and_jsonl_readbacks_have_identical_identity(self):
        pretty=json.loads((DIR/"rlusd-spine-partial-evidence-event.json").read_text())
        line=json.loads((DIR/"rlusd-spine-partial-evidence-event.jsonl").read_text())
        self.assertEqual(pretty,line)
        self.assertEqual(pretty["event_id"],MODULE.compute_event_id(line))

if __name__=="__main__":unittest.main(verbosity=2)
