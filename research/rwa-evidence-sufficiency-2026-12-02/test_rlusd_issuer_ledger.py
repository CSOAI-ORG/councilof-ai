#!/usr/bin/env python3
"""Negative controls for real issuer account/ledger observation and bounded change."""
import copy
import datetime as dt
import json
import pathlib
import unittest
from unittest.mock import patch

from rlusd_issuer_ledger import (
    DOC, RESERVES, TERMS, ISSUER, CURRENCY_HEX,
    XRPL_CLUSTER, RIPPLE_RPC,
    classify_issuer_doc, qualify_rpc, compare_two_operators, assemble,
    http_get_fixed, account_rpc, compare_revisions
)

DIRECTORY=pathlib.Path(__file__).resolve().parent
PINNED=json.loads((DIRECTORY/"rlusd-actual-issuer-accountroot.json").read_text())
TIME1="2026-12-02T04:15:00+00:00"
TIME2="2026-12-02T04:16:00+00:00"


def rpc_record(qualified,source="xrplcluster"):
    return {"result":{
        "status":"success", "validated":True,
        "ledger_index":qualified["ledger_index"],
        "ledger_hash":qualified["ledger_hash"],
        "account_data":copy.deepcopy(qualified["account_data_selected"])
    }}

def approved_reads():
    return (rpc_record(PINNED["rpc_operators"]["xrplcluster"]),
            rpc_record(PINNED["rpc_operators"]["ripple_s1"]))

def report():
    return copy.deepcopy(PINNED)

class RlusdSourceAndLedgerTest(unittest.TestCase):
    def test_real_source_is_pinned_to_official_issuer(self):
        r=PINNED["published_declared_identity"]
        self.assertEqual(r["declared_mainnet_account"],ISSUER)
        self.assertEqual(r["declared_currency_hex"],CURRENCY_HEX)
        self.assertEqual(r["state"],"ISSUER_DOC_ACCOUNT_AND_CURRENCY_OBSERVED")

    def test_wrong_issuer_document_held(self):
        self.assertEqual(classify_issuer_doc(b"Some other issuer "+CURRENCY_HEX.encode())["state"],
                         "HOLD_ISSUER_DETAILS_MISSING_OR_CHANGED")

    def test_wrong_currency_document_held(self):
        self.assertEqual(classify_issuer_doc(b"Account: "+ISSUER.encode())["state"],
                         "HOLD_ISSUER_DETAILS_MISSING_OR_CHANGED")

    def test_declared_details_both_present_only_narrow_claim(self):
        r=classify_issuer_doc(ISSUER.encode()+b" "+CURRENCY_HEX.encode())
        self.assertEqual(r["state"],"ISSUER_DOC_ACCOUNT_AND_CURRENCY_OBSERVED")
        self.assertIn("NOT_AUTHENTICATED_ISSUER_SIGNATURE",r["claim_scope"])

    def test_source_allowlist_refuses_unknown_request(self):
        with self.assertRaisesRegex(ValueError,"DISALLOWED_SOURCE"):
            http_get_fixed("https://example.org/private/issuer")

    def test_rpc_allowlist_refuses_unapproved_endpoint(self):
        with self.assertRaisesRegex(ValueError,"DISALLOWED_RPC"):
            account_rpc("https://private-network.example/","validated")

    def test_rpc_bad_height_and_bool_refused(self):
        for value in (0,-10,True,"latest",None):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError,"INVALID_LEDGER_SELECTOR"):
                    account_rpc(XRPL_CLUSTER,value)

    def test_rpc_request_only_reads_one_issuer_account(self):
        class Response:
            status=200
            def __init__(self,url):self.url=url
            def geturl(self):return self.url
            def read(self,n):return json.dumps({"result":{"status":"error"}}).encode()
            def __enter__(self):return self
            def __exit__(self,*args):return False
        called=[]
        def fake(req,timeout):
            called.append(req)
            return Response(XRPL_CLUSTER)
        with patch("urllib.request.urlopen",side_effect=fake):
            raw,v=account_rpc(XRPL_CLUSTER,"validated")
        self.assertEqual(len(called),1)
        obj=json.loads(called[0].data)
        self.assertEqual(obj["method"],"account_info")
        self.assertEqual(obj["params"][0]["account"],ISSUER)
        self.assertEqual(obj["params"][0]["ledger_index"],"validated")
        self.assertTrue(obj["params"][0]["strict"])

    def test_rpc_validated_real_account_metadata(self):
        a,b=approved_reads()
        self.assertEqual(qualify_rpc(a,XRPL_CLUSTER)["state"],"VALIDATED_ACCOUNTROOT_OPERATOR_REPORT")
        self.assertEqual(qualify_rpc(b,RIPPLE_RPC)["state"],"VALIDATED_ACCOUNTROOT_OPERATOR_REPORT")

    def test_rpc_other_account_cannot_be_accepted(self):
        a,_=approved_reads()
        a["result"]["account_data"]["Account"]="other-issuer"
        self.assertEqual(qualify_rpc(a,XRPL_CLUSTER)["state"],"HOLD_ACCOUNT_OR_LEDGER_MISMATCH")

    def test_unvalidated_response_refused(self):
        a,_=approved_reads()
        a["result"]["validated"]=False
        self.assertEqual(qualify_rpc(a,XRPL_CLUSTER)["state"],"HOLD_NOT_VALIDATED_OR_ERROR")

    def test_rpc_error_refused(self):
        a,_=approved_reads()
        a["result"]["status"]="error"
        self.assertEqual(qualify_rpc(a,XRPL_CLUSTER)["state"],"HOLD_NOT_VALIDATED_OR_ERROR")

    def test_rpc_schema_or_bad_index_refused(self):
        a,_=approved_reads()
        a["result"]["ledger_index"]=False
        self.assertEqual(qualify_rpc(a,XRPL_CLUSTER)["state"],"HOLD_ACCOUNT_OR_LEDGER_MISMATCH")

    def test_rpc_hash_format_refused(self):
        a,_=approved_reads()
        a["result"]["ledger_hash"]="misleading"
        self.assertEqual(qualify_rpc(a,XRPL_CLUSTER)["state"],"HOLD_BAD_LEDGER_HASH")

    def test_rpc_invalid_flags_refused(self):
        a,_=approved_reads()
        a["result"]["account_data"]["Flags"]="not-integer"
        self.assertEqual(qualify_rpc(a,XRPL_CLUSTER)["state"],"HOLD_ACCOUNT_OR_LEDGER_MISMATCH")

    def test_two_distinct_rpc_endpoints_agree_but_not_consensus(self):
        a,b=approved_reads()
        result=compare_two_operators(qualify_rpc(a,XRPL_CLUSTER),
                                     qualify_rpc(b,RIPPLE_RPC))
        self.assertEqual(result["state"],"TWO_ENDPOINT_ACCOUNTROOT_METADATA_AGREEMENT_ONLY")
        for f in ("legal_title","independent_consensus_verification","issuer_reserves_verified",
                  "token_issuance_verified","cash_settlement_verified","institutional_human_decision"):
            self.assertFalse(result[f])

    def test_duplicate_operator_is_not_independent(self):
        a,b=approved_reads()
        first=qualify_rpc(a,XRPL_CLUSTER)
        second=qualify_rpc(b,XRPL_CLUSTER)
        self.assertEqual(compare_two_operators(first,second)["state"],"HOLD_NOT_TWO_DISTINCT_ENDPOINTS")

    def test_mismatched_ledger_height_must_hold(self):
        a,b=approved_reads()
        b["result"]["ledger_index"]+=1
        self.assertEqual(compare_two_operators(qualify_rpc(a,XRPL_CLUSTER),
                          qualify_rpc(b,RIPPLE_RPC))["state"],"HOLD_LEDGER_HEIGHT_MISMATCH")

    def test_mismatched_ledger_hash_must_hold(self):
        a,b=approved_reads()
        b["result"]["ledger_hash"]="f"*64
        self.assertEqual(compare_two_operators(qualify_rpc(a,XRPL_CLUSTER),
                          qualify_rpc(b,RIPPLE_RPC))["state"],"HOLD_LEDGER_HASH_MISMATCH")

    def test_account_flags_conflict_must_hold(self):
        a,b=approved_reads()
        b["result"]["account_data"]["Flags"]^=8
        self.assertEqual(compare_two_operators(qualify_rpc(a,XRPL_CLUSTER),
                          qualify_rpc(b,RIPPLE_RPC))["state"],"HOLD_ACCOUNTROOT_DISAGREEMENT")

    def test_sequence_conflict_must_hold(self):
        a,b=approved_reads()
        b["result"]["account_data"]["Sequence"]+=1
        self.assertEqual(compare_two_operators(qualify_rpc(a,XRPL_CLUSTER),
                          qualify_rpc(b,RIPPLE_RPC))["state"],"HOLD_ACCOUNTROOT_DISAGREEMENT")

    def test_failed_endpoint_must_hold(self):
        a,b=approved_reads()
        b["result"]["validated"]=False
        self.assertEqual(compare_two_operators(qualify_rpc(a,XRPL_CLUSTER),
                          qualify_rpc(b,RIPPLE_RPC))["state"],"HOLD_ONE_OR_MORE_RPC_UNQUALIFIED")

    def test_report_never_promotes_source_claim_to_signature(self):
        r=report()
        self.assertIsNone(r["signed_statement"])
        self.assertIsNone(r["scitt_receipt"])
        self.assertIsNone(r["ots_anchor"])
        self.assertFalse(r["measured_by_gspc"])
        self.assertFalse(r["is_canonical_measurement_capsule"])

    def test_report_never_authorises_transfer_or_payment(self):
        r=report()
        self.assertFalse(r["may_transfer"])
        self.assertFalse(r["may_settle"])
        self.assertFalse(r["may_certify"])
        self.assertFalse(r["meok_human"]["mandate_verified"])

    def test_report_distinguishes_document_and_real_reserve_proof(self):
        r=report()
        self.assertEqual(r["reserve_claim"],"SOURCE_PAGE_READ_NOT_ACCOUNTANT_REPORT_VERIFIED")
        self.assertEqual(r["beneficial_ownership"],"NOT_DETERMINED")
        self.assertEqual(r["bank_cash_leg_or_redemption"],"NOT_OBSERVED")

    def test_assembly_keeps_account_info_without_reserve_rights(self):
        a,b=approved_reads()
        doc=(ISSUER+" "+CURRENCY_HEX).encode()
        r=assemble(doc,b"<html>reserve page</html>",b"<html>terms page</html>",
                   a,b,TIME2)
        self.assertEqual(r["observation_state"],"OBSERVED_ISSUER_ACCOUNTROOT_WITH_LIMITATIONS")
        self.assertFalse(r["may_transfer"])
        self.assertEqual(r["regulatory_as_of_applicability"],"UNASSESSED_REVIEW_REQUIRED")

    def test_empty_official_document_holds(self):
        a,b=approved_reads()
        r=assemble(b"",b"reserve",b"terms",a,b,TIME2)
        self.assertEqual(r["observation_state"],"HOLD_PUBLISHED_ISSUER_ID_NOT_QUALIFIED")

    def test_missing_reserve_source_is_visible_not_fabricated(self):
        a,b=approved_reads()
        r=assemble((ISSUER+CURRENCY_HEX).encode(),None,None,a,b,TIME2)
        self.assertEqual(r["public_sources"]["ripple_reserve_transparency"]["read_state"],"UNCHECKABLE")
        self.assertEqual(r["public_sources"]["ripple_rlusd_legal_terms"]["read_state"],"UNCHECKABLE")
        self.assertFalse(r["may_transfer"])

    def test_revision_diff_no_change_equal_evidence(self):
        old=report();old["observation_at"]=TIME1
        new=copy.deepcopy(old);new["observation_at"]=TIME2
        result=compare_revisions(old,new)
        self.assertEqual(result["state"],"SAME_SCOPED_OBSERVATION")
        self.assertFalse(result["correction_published"])

    def test_revision_diff_official_terms_changed_not_inferred_new_law(self):
        old=report();old["observation_at"]=TIME1
        new=copy.deepcopy(old);new["observation_at"]=TIME2
        new["public_sources"]["ripple_rlusd_legal_terms"]["source_sha256"]="f"*64
        result=compare_revisions(old,new)
        self.assertEqual(result["state"],"REVIEW_SOURCE_OR_CONTROL_CHANGE_CANDIDATE")
        self.assertTrue(any(x.get("source")=="ripple_rlusd_legal_terms" for x in result["review_candidates"]))
        self.assertFalse(result["legal_change_established"])

    def test_revision_diff_account_flags_needs_scoped_review(self):
        old=report();old["observation_at"]=TIME1
        new=copy.deepcopy(old);new["observation_at"]=TIME2
        new["rpc_operators"]["xrplcluster"]["account_data_selected"]["Flags"]^=8
        result=compare_revisions(old,new)
        self.assertTrue(any(x.get("field")=="Flags" for x in result["review_candidates"]))
        self.assertFalse(result["meok_human_approval"])

    def test_revision_diff_new_height_not_asset_transfer(self):
        old=report();old["observation_at"]=TIME1
        new=copy.deepcopy(old);new["observation_at"]=TIME2
        new["two_endpoint_comparison"]["ledger_index"]+=1
        result=compare_revisions(old,new)
        self.assertIn("PINNED_LEDGER_INDEX_ADVANCED",[x["kind"] for x in result["routine_monitoring"]])
        self.assertEqual(result["state"],"MONITOR_ROUTINE_LEDGER_PROGRESS_NO_REVIEW")
        self.assertFalse(result["automatic_human_review_request"])
        self.assertFalse(result["reserve_sufficiency_established"])

    def test_revision_diff_subject_swap_rejected(self):
        old=report();old["observation_at"]=TIME1
        new=copy.deepcopy(old);new["observation_at"]=TIME2
        new["issuer_product"]="a different asset"
        self.assertEqual(compare_revisions(old,new)["state"],"HOLD_INCOMPARABLE_OBSERVATIONS")

    def test_revision_diff_retrograde_time_refused(self):
        old=report();old["observation_at"]=TIME2
        new=copy.deepcopy(old);new["observation_at"]=TIME1
        self.assertEqual(compare_revisions(old,new)["state"],"HOLD_NONMONOTONIC_OBSERVATION")

    def test_revision_diff_bad_time_refused(self):
        old=report();old["observation_at"]="not-a-date"
        self.assertEqual(compare_revisions(old,report())["state"],"HOLD_INVALID_OBSERVATION_TIME")

    def test_ledger_read_is_readonly_transaction_not_signed_transaction(self):
        self.assertEqual(PINNED["two_endpoint_comparison"]["state"],
                         "TWO_ENDPOINT_ACCOUNTROOT_METADATA_AGREEMENT_ONLY")
        self.assertFalse(PINNED["two_endpoint_comparison"]["token_issuance_verified"])
        self.assertFalse(PINNED["may_transfer"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
