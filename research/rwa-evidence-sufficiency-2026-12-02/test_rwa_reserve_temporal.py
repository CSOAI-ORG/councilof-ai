#!/usr/bin/env python3
"""Tests for source-pinned *real* Oct 2026 RLUSD reserve report scope/temporal join."""
import copy
import json
import pathlib
import unittest
from rwa_reserve_temporal import (
    SHA256,SCOPE_SCHEMA,REPORT_SCHEMA,URL,
    assess_sources,qualify_period,join,fetch_official_pdf,number
)
HERE=pathlib.Path(__file__).resolve().parent
BASE=json.loads((HERE/"rlusd-oct2026-attestation-scope.json").read_text())
RLUSD=json.loads((HERE/"rlusd-actual-issuer-accountroot.json").read_text())
T="2026-12-02T04:40:00+00:00"
def c(x):return copy.deepcopy(x)

class RlusdAttestationScopeTest(unittest.TestCase):
    def test_two_real_pdf_report_dates_and_mathematics(self):
        p=assess_sources(c(BASE))
        self.assertEqual([x["as_of"] for x in p],["2026-10-13","2026-10-30"])
        self.assertEqual(p[0]["reported_reserve_usd"],"2524280492")
        self.assertEqual(p[0]["reported_outstanding_units_approved_networks"],"2395845163")
        self.assertEqual(p[0]["calculated_surplus_usd"],"128435329")
        self.assertEqual(p[0]["calculated_coverage_percent"],"105.3608")
        self.assertEqual(p[1]["reported_reserve_usd"],"2563810766")
        self.assertEqual(p[1]["reported_outstanding_units_approved_networks"],"2431297558")
        self.assertEqual(p[1]["calculated_surplus_usd"],"132513208")
        self.assertEqual(p[1]["calculated_coverage_percent"],"105.4503")

    def test_frozen_units_included_in_liabilities(self):
        p=assess_sources(BASE)
        self.assertEqual(p[1]["frozen_units_already_in_total"],"40845373")
        self.assertGreater(int(p[1]["reported_outstanding_units_approved_networks"]),40845373)
        self.assertNotEqual(int(p[1]["reported_outstanding_units_approved_networks"])-40845373,
                            int(p[1]["reported_outstanding_units_approved_networks"]))

    def test_tbill_money_market_deposit_sum(self):
        p=assess_sources(BASE)[1]
        self.assertEqual(sum(map(int,p["reserve_composition_usd"].values())),2563810766)

    def test_oct13_three_reserve_classes_sum(self):
        p=assess_sources(BASE)[0]
        self.assertEqual(sum(map(int,p["reserve_composition_usd"].values())),2524280492)

    def test_published_report_is_not_current_ledger_supply(self):
        r=join(BASE,RLUSD,T)
        self.assertEqual(r["schema"],REPORT_SCHEMA)
        self.assertEqual(r["temporal_join"]["state"],"HOLD_SCOPE_AND_TIME_NOT_COMPARABLE")
        self.assertFalse(r["temporal_join"]["liability_vs_xrpl_accountroot_reconciled"])
        self.assertFalse(r["temporal_join"]["scope_equivalent"])
        self.assertEqual(r["issuer_source_report"]["network_scope"],"AGGREGATE_APPROVED_NETWORKS")
        self.assertEqual(r["xrpl_observation"]["network"],"XRPL_ONLY")

    def test_real_report_asof_age_and_issue_lag(self):
        r=join(BASE,RLUSD,T)
        self.assertEqual(r["temporal_join"]["as_of_age_days_at_accountroot_capture"],33)
        self.assertEqual(r["temporal_join"]["report_issuance_lag_days"],24)
        self.assertEqual(r["issuer_source_report"]["issue_date"],"2026-11-23")

    def test_report_cannot_be_minted_as_signed_statement(self):
        r=join(BASE,RLUSD,T)
        self.assertFalse(r["authority"]["signed_report_as_csoai"])
        self.assertFalse(r["authority"]["scitt_receipt_issued"])
        self.assertFalse(r["authority"]["gspc_board_admitted"])
        self.assertFalse(r["gspc"]["new_measurement_or_capsule"])

    def test_no_approval_title_or_redemption(self):
        a=join(BASE,RLUSD,T)["authority"]
        for key in ["actual_bank_reserves_verified_from_underlying_records",
                    "actual_institutional_human_authenticated",
                    "regulatory_applicability_reviewed","legal_beneficial_ownership_proved",
                    "actual_redemption_or_settlement"]:
            self.assertFalse(a[key])

    def test_source_report_url_is_pinned(self):
        m=c(BASE);m["url"]="https://malicious.example/attestation.pdf"
        with self.assertRaisesRegex(ValueError,"UNPINNED_ORIGINAL_REPORT"):assess_sources(m)

    def test_source_pdf_hash_is_pinned(self):
        m=c(BASE);m["sha256"]="a"*64
        with self.assertRaisesRegex(ValueError,"UNPINNED_ORIGINAL_REPORT"):assess_sources(m)

    def test_wrong_network_scope_rejected(self):
        m=c(BASE);m["network_scope"]="XRPL_ONLY"
        with self.assertRaisesRegex(ValueError,"FALSE_AGGREGATE_SCOPE"):assess_sources(m)

    def test_unreviewed_accountant_signature_cannot_be_invented(self):
        m=c(BASE);m["authenticated_accountant_digital_signature"]="CRYPTO_VERIFIED"
        with self.assertRaisesRegex(ValueError,"SIGNATURE_AUTHENTICATION_OVERCLAIM"):assess_sources(m)

    def test_human_visual_table_must_be_qualified(self):
        m=c(BASE);m["transcription_provenance"]["composition_numbers"]="MACHINE_VERIFIED"
        with self.assertRaisesRegex(ValueError,"VISUAL_TABLE_PROVENANCE_OVERCLAIM"):assess_sources(m)

    def test_wrong_asof_date_rejected(self):
        m=c(BASE);m["report_dates"][1]["date"]="2026-11-26"
        with self.assertRaisesRegex(ValueError,"REPORT_DATES_CHANGED"):assess_sources(m)

    def test_added_or_removed_asset_class_rejected(self):
        m=c(BASE);m["report_dates"][1]["assets"]["gold"]="1000"
        with self.assertRaisesRegex(ValueError,"RESERVE_CLASSES_CHANGED"):assess_sources(m)

    def test_misadded_reserve_rejected(self):
        m=c(BASE);m["report_dates"][1]["assets"]["cash_usd_deposits"]="393335075"
        with self.assertRaisesRegex(ValueError,"RESERVE_TABLE_SUM_DISAGREES"):assess_sources(m)

    def test_false_reserve_coverage_value_refused(self):
        m=c(BASE);m["report_dates"][1]["reserve_usd"]="2563810767"
        with self.assertRaisesRegex(ValueError,"RESERVE_TABLE_SUM_DISAGREES"):assess_sources(m)

    def test_frozen_units_cannot_exceed_outstanding(self):
        m=c(BASE);m["report_dates"][1]["frozen_units_included"]="3000000000"
        with self.assertRaisesRegex(ValueError,"FROZEN_UNITS_EXCEED_LIABILITY"):assess_sources(m)

    def test_misleading_decimal_or_exponent_refused(self):
        for bad in ["2.0","2e9",-1,0.0,True]:
            with self.subTest(bad=bad):
                with self.assertRaisesRegex(ValueError,"NON_CANONICAL_INTEGER"):number(bad)

    def test_issuer_doc_cannot_convert_xrpl_to_all_networks(self):
        r=c(RLUSD);r["network"]="ALL_APPROVED_NETWORKS"
        with self.assertRaisesRegex(ValueError,"OBSERVED_ASSET_OR_NETWORK_MISMATCH"):join(BASE,r,T)

    def test_asset_swap_refused(self):
        r=c(RLUSD);r["issuer_product"]="BlackRock BUIDL"
        with self.assertRaisesRegex(ValueError,"OBSERVED_ASSET_OR_NETWORK_MISMATCH"):join(BASE,r,T)

    def test_future_accountroot_cannot_be_used_as_past_report(self):
        r=c(RLUSD);r["observation_at"]="2026-12-04T02:00:00+00:00"
        with self.assertRaisesRegex(ValueError,"TIME_NOT_ORDERED"):join(BASE,r,T)

    def test_prepublished_ledger_cannot_infer_report_exists(self):
        r=c(RLUSD);r["observation_at"]="2026-10-01T00:00:00+00:00"
        with self.assertRaisesRegex(ValueError,"ACCOUNTROOT_PREDATES_REPORT_DATE"):join(BASE,r,T)

    def test_unvalidated_issuer_ledger_refused(self):
        r=c(RLUSD);r["two_endpoint_comparison"]["state"]="HOLD_LEDGER_HASH_MISMATCH"
        with self.assertRaisesRegex(ValueError,"NO_PINNED_TWO_SOURCE_OBSERVATION"):join(BASE,r,T)

    def test_forged_transfer_authorisation_refused(self):
        r=c(RLUSD);r["may_transfer"]=True
        with self.assertRaisesRegex(ValueError,"SOURCE_OR_AUTHORITY_UNQUALIFIED"):join(BASE,r,T)

    def test_report_source_recheck_distinct(self):
        r=join(BASE,RLUSD,T,pdf_readback={
          "state":"PINNED_PUBLISHER_PDF_BYTES_REPRODUCED_ONLY",
          "sha256":SHA256,"bytes":662780
        })
        self.assertTrue(r["issuer_source_report"]["pdf_bytes_independently_re_read"])
        self.assertFalse(r["authority"]["actual_bank_reserves_verified_from_underlying_records"])

    def test_forged_pdf_recheck_denied(self):
        with self.assertRaisesRegex(ValueError,"SOURCE_PDF_READBACK_UNQUALIFIED"):
            join(BASE,RLUSD,T,pdf_readback={"sha256":"f"*64,"state":"VERIFIED"})

    def test_report_issue_date_must_not_be_future_or_earlier(self):
        m=c(BASE);m["issued_date"]="2026-10-29"
        with self.assertRaisesRegex(ValueError,"ISSUED_DATE_OR_PERIOD_CHANGED"):assess_sources(m)

    def test_url_loader_rejects_arbitrary_path_without_fetch(self):
        with self.assertRaisesRegex(ValueError,"UNAPPROVED_ORIGINAL_REPORT_URL"):
            fetch_official_pdf("https://example.org/secret.pdf")

if __name__=="__main__":unittest.main(verbosity=2)
