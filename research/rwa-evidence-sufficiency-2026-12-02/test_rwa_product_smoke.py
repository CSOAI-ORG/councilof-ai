import copy
import unittest
from rwa_product_smoke import SCHEMA, assess, get_public

def fixture():
    return {
        "rwa_preview":(200,{
            "schema":"csoai.rwa-evidence/0.1","kind":"preview",
            "card":{"preview":True},
            "regulatory_context":{"global_coverage":"UNESTABLISHED",
                                  "scope":"EU_FROZEN_V1","scoped_provisions":417}
        },{},"a"*64,12500),
        "rwa_unpaid":(402,{"x402Version":2,"accepts":[{"network":"eip155","price":"redacted"}]},
                      {"payment-required":"redacted-challenge"},"b"*64,5600),
        "gspc_board":(200,{"schema":"csoai.gspc-axes/0.5",
                           "axes":[{"axis":str(i)} for i in range(34)],
                           "totals":{"axes":34}},{},"c"*64,170000),
        "scitt_root_statement":(200,{"schema":"csoai.scitt-root-signed-statement/0.1",
                                      "signature":None,"registration":None,"receipt":None},
                                 {},"d"*64,2000),
    }
class RwaProductSmokeTest(unittest.TestCase):
    def setUp(self): self.data=fixture()
    def check(self,mutation,error):
        data=copy.deepcopy(self.data)
        mutation(data)
        v=assess(data)
        self.assertEqual(v["state"],"RELEASE_BLOCKED")
        self.assertIn(error,v["issues"])
    def test_actual_contract_was_readable_not_paid(self):
        out=assess(self.data)
        self.assertEqual(out["schema"],SCHEMA)
        self.assertEqual(out["state"],"PUBLIC_RWA_PREVIEW_AND_CHALLENGE_READABLE_ONLY")
        self.assertFalse(out["paid_service_verified"])
        self.assertFalse(out["settled_payment"])
        self.assertFalse(out["recipient_accepted_delivery"])
        self.assertFalse(out["asset_ownership_or_settlement_verified"])
        self.assertFalse(out["legal_applicability_established"])
    def test_missing_endpoint_blocks(self):
        self.check(lambda d:d.pop("gspc_board"),"INCOMPLETE_ENDPOINT_READ")
    def test_402_is_expected_not_settlement(self):
        self.check(lambda d:d.__setitem__("rwa_unpaid",(200,*d["rwa_unpaid"][1:])),"UNPAID_DOOR_NOT_402")
    def test_x402_version_is_protocol_typed(self):
        self.check(lambda d:d["rwa_unpaid"][1].update(x402Version=3),"X402_PROTOCOL_UNEXPECTED")
    def test_payment_challenge_header_required(self):
        self.check(lambda d:d["rwa_unpaid"][2].clear(),"PAYMENT_CHALLENGE_HEADER_MISSING")
    def test_accepts_missing(self):
        self.check(lambda d:d["rwa_unpaid"][1].update(accepts=[]),"NO_ACCEPTS_DECLARED")
    def test_preview_is_not_signed_asset_result(self):
        self.check(lambda d:d["rwa_preview"][1]["card"].update(signature="forged"),"PREVIEW_ALREADY_SIGNED")
    def test_preview_must_remain_unpaid(self):
        self.check(lambda d:d["rwa_preview"][1].update(kind="paid"),"PREVIEW_UNQUALIFIED")
    def test_global_claim_refused(self):
        self.check(lambda d:d["rwa_preview"][1]["regulatory_context"].update(global_coverage="ALL_WORLD"),"FALSE_GLOBAL_REGULATION_COVERAGE")
    def test_frozen_provision_count_cannot_silently_become_full_law(self):
        self.check(lambda d:d["rwa_preview"][1]["regulatory_context"].update(scoped_provisions=1000000),"REGULATORY_SET_CHANGED_REVIEW")
    def test_legal_scope_mismatch_refused(self):
        self.check(lambda d:d["rwa_preview"][1]["regulatory_context"].update(scope="GLOBAL_LIVE"),"WRONG_REGULATORY_COVERAGE_SCOPE")
    def test_board_count_refused(self):
        self.check(lambda d:d["gspc_board"][1]["totals"].update(axes=33),"BOARD_AXES_UNQUALIFIED")
    def test_scitt_registration_is_not_inferred_from_body(self):
        self.check(lambda d:d["scitt_root_statement"][1].update(receipt={"fake":True}),"SCITT_RECEIPT_OVERCLAIM")
    def test_scitt_signature_is_not_constructed_here(self):
        self.check(lambda d:d["scitt_root_statement"][1].update(signature="not_verified"),"SCITT_RECEIPT_OVERCLAIM")
    def test_unapproved_endpoint_is_rejected(self):
        with self.assertRaisesRegex(ValueError,"NOT_A_FIXED_PUBLIC_ROUTE"):
            get_public("https://example.com/private")
if __name__=="__main__":unittest.main(verbosity=2)
