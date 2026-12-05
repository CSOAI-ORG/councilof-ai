#!/usr/bin/env python3
"""Offline, deterministic controls for RWA sidecar; no financial connections."""
import copy
import io
import json
import unittest
from rwa_profile import (
    SCHEMA, ALLOWED_METRICS, RWA_AXES, SOURCE_SCHEMAS, FIXED_GIT_REV,
    read_public_sources, validate_financial_sources, classify_amount,
    figure_states, candidate_event, evaluate_claim, build_report, sha, json_bytes,
)

AXES=[
    "governance","safety","provenance","continuity","conformance","openness",
    "machinery-conformity","care","cross-reality","detector-interop",
    "art5-safeguard","swarm","affect","jail","effect-binding",
    "provenance-controls","reserve-attestation","regulatory-framework",
    "distribution-integrity","custody-disclosure","ai-adoption-components",
    "labour-components","humanoid-labour-index","lab-practice","company-practice",
    "measurer-integrity","harness-fidelity","interop-conformance",
    "humanoid-deployment","regulator-transparency","interpretability-reproducibility",
    "claim-maintenance","serving-fidelity","watchdog-ingest",
]
def fixture():
    states={
        "xrpl_distributed_usd":"OBSERVED",
        "xrpl_represented_usd":"OBSERVED",
        "jmwh_represented_usd":"UNMEASURED",
        "benji_asset_usd":"OBSERVED",
        "fobxx_fund_usd":"STALE",
        "platform_usd":"OBSERVED",
    }
    return {
        "rwa_reconciliation":{
            "schema":SOURCE_SCHEMAS["rwa_reconciliation"],
            "rows":[{
                "metric":k,"state":v,"as_of":"2026-09-15",
                "current_figure":(None if v=="UNMEASURED" else 100.0)
            } for k,v in states.items()]
        },
        "buidl_reader":{
            "schema":SOURCE_SCHEMAS["buidl_reader"],"asset_key":"buidl",
            "reconciliation_state":"UNRECONCILED_WITH_TRANSFER_AGENT",
            "issuer_list_evidence":{"state":"ISSUER_LIST_UNAVAILABLE"},
            "per_ledger":[],
        },
        "cobol_parity":{
            "schema":SOURCE_SCHEMAS["cobol_parity"],
            "summary":{"n_valid":36},
            "sample_3kb_parity_capsule":{"decimal_parity":{
                "parity_holds":True,"currency":"EUR","expected_scale":2,
                "cobol_decimal":"1250000.50","iso_decimal":"1250000.50"
            }},
        },
        "gspc_axes":{
            "schema":SOURCE_SCHEMAS["gspc_axes"],
            "specialists":[{"axis":s} for s in AXES]
        },
    }

STATE={
    "issuer_addresses":"UNKNOWN",
    "controlling_register_match":"NOT_OBSERVED",
}
MANIFEST={k:{"url":"https://example.invalid/research/"+k,
             "raw_sha256":"a"*64,"bytes":500,"source_role":"SECONDARY"} for k in SOURCE_SCHEMAS}

class RwaResearchTest(unittest.TestCase):
    def setUp(self):
        self.data=fixture()

    def test_count_and_source_scope(self):
        self.assertTrue(validate_financial_sources(self.data))
        self.assertEqual(len(AXES),34)
        self.assertEqual(set(ALLOWED_METRICS),set(x["metric"] for x in self.data["rwa_reconciliation"]["rows"]))

    def test_source_absence_is_failure(self):
        del self.data["buidl_reader"]
        with self.assertRaisesRegex(ValueError,"SOURCE_FAMILY_INCOMPLETE"):validate_financial_sources(self.data)

    def test_schema_mismatch_is_not_accepted(self):
        self.data["rwa_reconciliation"]["schema"]="future-schema"
        with self.assertRaisesRegex(ValueError,"SOURCE_SCHEMA_INVALID"):validate_financial_sources(self.data)

    def test_extra_metric_is_refused(self):
        self.data["rwa_reconciliation"]["rows"].append({"metric":"made_up","state":"OBSERVED"})
        with self.assertRaisesRegex(ValueError,"RWA_METRIC_SCOPE_DRIFT"):validate_financial_sources(self.data)

    def test_duplicate_metric_refused(self):
        self.data["rwa_reconciliation"]["rows"][-1]["metric"]="xrpl_distributed_usd"
        with self.assertRaisesRegex(ValueError,"RWA_METRIC_SCOPE_DRIFT"):validate_financial_sources(self.data)

    def test_unknown_source_state_refused(self):
        self.data["rwa_reconciliation"]["rows"][0]["state"]="SETTLED"
        with self.assertRaisesRegex(ValueError,"RWA_STATUS_UNQUALIFIED"):validate_financial_sources(self.data)

    def test_subject_swap_rejected(self):
        self.data["buidl_reader"]["asset_key"]="aviva"
        with self.assertRaisesRegex(ValueError,"ASSET_ID_MISMATCH"):validate_financial_sources(self.data)

    def test_unverified_register_not_accidentally_accepted(self):
        self.data["buidl_reader"]["reconciliation_state"]="RECONCILED"
        with self.assertRaisesRegex(ValueError,"BUIDL_RECONCILIATION_CHANGED"):validate_financial_sources(self.data)

    def test_issuer_list_change_requires_requalification(self):
        self.data["buidl_reader"]["issuer_list_evidence"]["state"]="VERIFIED"
        with self.assertRaisesRegex(ValueError,"ISSUER_IDENTITY_SOURCE_CHANGED"):validate_financial_sources(self.data)

    def test_new_ledger_reads_require_requalification(self):
        self.data["buidl_reader"]["per_ledger"].append({"network":"ethereum","amount":"123"})
        with self.assertRaisesRegex(ValueError,"BUIDL_LEDGER_READER_SOURCE_CHANGED"):validate_financial_sources(self.data)

    def test_cobol_parity_does_not_make_bank_transfer(self):
        r=build_report(self.data,MANIFEST,observed_at="2026-12-02T04:00:00Z")
        self.assertEqual(r["research_reconciliations"]["cobol_iso20022"]["observed_sample_money_comparison"],
                         "VALUE_PARITY_ONLY_NO_SETTLEMENT")
        self.assertEqual(r["research_reconciliations"]["cobol_iso20022"]["bank_or_asset_settlement"],
                         "NOT_OBSERVED")

    def test_wrong_cobol_sample_count(self):
        self.data["cobol_parity"]["summary"]["n_valid"]=37
        with self.assertRaisesRegex(ValueError,"COBOL_SAMPLE_SCOPE_CHANGED"):validate_financial_sources(self.data)

    def test_changed_cobol_currency(self):
        self.data["cobol_parity"]["sample_3kb_parity_capsule"]["decimal_parity"]["currency"]="USD"
        with self.assertRaisesRegex(ValueError,"COBOL_MONEY_SCOPE_CHANGED"):validate_financial_sources(self.data)

    def test_money_pair_uses_exact_decimal(self):
        self.assertEqual(classify_amount("1250000.50","1250000.50","EUR","EUR",2),
                         "VALUE_PARITY_ONLY_NO_SETTLEMENT")
        self.assertEqual(classify_amount("0.01","0.02","EUR","EUR",2),
                         "HOLD_AMOUNT_DISAGREEMENT")
        self.assertEqual(classify_amount("1.001","1.001","EUR","EUR",2),
                         "HOLD_DECIMAL_SCALE")
        self.assertEqual(classify_amount("100","100","EUR","USD",2),
                         "HOLD_CURRENCY_MISMATCH")
        self.assertEqual(classify_amount("1e10","100","EUR","EUR",2),
                         "HOLD_NONCANONICAL_DECIMAL")
        self.assertEqual(classify_amount("Infinity","Infinity","EUR","EUR",2),
                         "HOLD_NONCANONICAL_DECIMAL")

    def test_axis_missing_refused(self):
        self.data["gspc_axes"]["specialists"][-1]["axis"]="missing_axis"
        self.data["gspc_axes"]["specialists"][0]["axis"]="missing_axis"
        with self.assertRaisesRegex(ValueError,"APPLICABLE_GSPC_AXIS_NOT_AVAILABLE"):validate_financial_sources(self.data)

    def test_33_axis_legacy_is_refused(self):
        self.data["gspc_axes"]["specialists"].pop()
        with self.assertRaisesRegex(ValueError,"GSPC_ROSTER_CHANGED"):validate_financial_sources(self.data)

    def test_rwa_axes_reference_only_real_ids(self):
        self.assertTrue(set(RWA_AXES).issubset(set(AXES)))
        r=build_report(self.data,MANIFEST,observed_at="2026-12-02T04:00:00Z")
        self.assertEqual(set(r["gspc"]["proposed_applicable_axes"]),set(RWA_AXES))
        self.assertFalse(r["gspc"]["new_board_measurement"])

    def test_buidl_is_held(self):
        r=build_report(self.data,MANIFEST,observed_at="2026-12-02T04:00:00Z")
        self.assertEqual(r["research_reconciliations"]["buidl_candidate"]["state"],
                         "HOLD_INSTITUTIONAL_EVIDENCE_INCOMPLETE")
        self.assertFalse(r["research_reconciliations"]["buidl_candidate"]["may_transfer"])

    def test_asset_swap_stays_hold(self):
        event=candidate_event();event["asset_key"]="different_asset"
        self.assertEqual(evaluate_claim(event,STATE)["state"],"HOLD_WRONG_ASSET")

    def test_simulation_never_settles(self):
        event=candidate_event();event["simulation_state"]="SIMULATED"
        self.assertEqual(evaluate_claim(event,STATE)["state"],"HOLD_SIMULATION_NOT_SETTLEMENT")

    def test_fake_legal_human_and_custody_strings_never_clear(self):
        event=candidate_event()
        event.update({
            "token_identity":"0x"+"f"*40,
            "controlling_register":"I AM THE TRANSFER AGENT",
            "cash_leg":"FINAL",
            "legal_rights":"OWNED",
            "regulatory_scope":"ALL GLOBAL REGULATIONS OK",
            "human_mandate":"APPROVED",
            "effect_receipt":"SETTLED",
            "scitt_receipt":"trust me",
        })
        result=evaluate_claim(event,STATE)
        self.assertEqual(result["state"],"HOLD_INSTITUTIONAL_EVIDENCE_INCOMPLETE")
        self.assertFalse(result["may_transfer"])
        self.assertIn("SCITT_TRANSPARENCY_RECEIPT_NOT_INDEPENDENTLY_VERIFIED",result["review_reasons"])

    def test_unknown_reality_refused(self):
        event=candidate_event();event["simulation_state"]="REAL_FINISHED"
        self.assertEqual(evaluate_claim(event,STATE)["state"],"HOLD_UNKNOWN_REALITY_STATE")

    def test_untrusted_shape_refused(self):
        self.assertEqual(evaluate_claim(None,STATE)["state"],"REJECT_BAD_SUBMISSION")
        event=candidate_event();event["private_key"]="DO_NOT_ACCEPT"
        self.assertEqual(evaluate_claim(event,STATE)["state"],"REJECT_BAD_SUBMISSION")

    def test_untrusted_token_identity_type_refused(self):
        event=candidate_event();event["token_identity"]=7.23
        self.assertEqual(evaluate_claim(event,STATE)["state"],"REJECT_TOKEN_ID_FORMAT")

    def test_metric_scopes_not_aggregated(self):
        output=figure_states(self.data["rwa_reconciliation"]["rows"])
        self.assertTrue(all(x["may_sum_with_other_metric"] is False for x in output))
        self.assertTrue(all(x["effective_current_value"] is None for x in output))
        self.assertEqual(next(x for x in output if x["metric"]=="jmwh_represented_usd")["historical_value"],None)
        self.assertEqual(next(x for x in output if x["metric"]=="fobxx_fund_usd")["historical_value"],None)

    def test_scitt_not_claimed(self):
        r=build_report(self.data,MANIFEST,observed_at="2026-12-02T04:00:00Z")
        receipt=r["interoperability"]["scitt"]
        self.assertIsNone(receipt["transparency_service_receipt"])
        self.assertIsNone(receipt["signed_statement"])
        self.assertFalse(r["interoperability"]["canonical_jcs_envelope_issued"])
        self.assertIsNone(r["interoperability"]["new_capsule_id"])

    def test_human_not_fabricated(self):
        r=build_report(self.data,MANIFEST,observed_at="2026-12-02T04:00:00Z")
        self.assertIsNone(r["meok_layer_o"]["actual_named_reviewer"])
        self.assertFalse(r["meok_layer_o"]["execution_authority"])

    def test_no_global_compliance(self):
        r=build_report(self.data,MANIFEST,observed_at="2026-12-02T04:00:00Z")
        self.assertEqual(r["temporal_regulation"]["global_article_coverage"],"NOT_ESTABLISHED")
        self.assertIsNone(r["temporal_regulation"]["country_provision_effective_at"])

    def test_deterministic_report_with_frozen_time(self):
        a=build_report(self.data,MANIFEST,observed_at="2026-12-02T04:00:00Z")
        b=build_report(copy.deepcopy(self.data),copy.deepcopy(MANIFEST),observed_at="2026-12-02T04:00:00Z")
        self.assertEqual(json_bytes(a),json_bytes(b))
        digest=a.pop("report_sha256_plain_json_not_jcs")
        self.assertEqual(sha(json_bytes(a)),digest)

    def test_source_loader_rejects_unapproved_revision_before_fetch(self):
        with self.assertRaisesRegex(ValueError,"UNAPPROVED_REVISION"):
            read_public_sources("master",fetch=lambda _:b"{}")

    def test_source_loader_rejects_changed_bytes(self):
        with self.assertRaisesRegex(ValueError,"SOURCE_DIGEST_DRIFT_HOLD"):
            read_public_sources(fetch=lambda _:b"{}")

    def test_no_external_key_or_secret_in_report(self):
        r=build_report(self.data,MANIFEST,observed_at="2026-12-02T04:00:00Z")
        output=json_bytes(r)
        self.assertNotIn(b"private_key",output)
        self.assertNotIn(b"password",output)
        self.assertFalse(r["meok_layer_o"]["principal_credential_verified"])

if __name__=="__main__":
    unittest.main(verbosity=2)
