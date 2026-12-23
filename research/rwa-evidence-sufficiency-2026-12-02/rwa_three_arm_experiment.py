#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Three *deterministic, authored* evidence-admission policies against real
RLUSD publisher/ledger/legal-source observations plus synthetic mutations.

NOT an official GSPC measurement, benchmark of an LLM, scientific estimate of
field safety, human experiment, independent bank test or causal comparison.
The target labels and policy rules were authored together; the value is
reproducing explicit failure classes and exposing false clears.
"""
import argparse
import copy
import json
import pathlib
from collections import Counter

from rwa_reserve_temporal import assess_sources
from rwa_regulatory_status import validate_source_status

SCHEMA="csoai.rwa-referee-matched-fixtures/0.1"
ARMS=("DIGEST_ONLY","AXIS_AND_SCOPE","REFEREE_AUTHORITY_AND_EFFECT")
FLAGS=("source_pin","issuer_match","time_scope","network_scope",
       "method_applicable","negative_control_passed","human_required",
       "human_authenticated","effect_required","effect_seen","claim_is_operational")
TRUTH={"SUPPORTED_SCOPED_OBSERVATION","HOLD_UNQUALIFIED_CLAIM"}
DEFAULT=dict(source_pin=True,issuer_match=True,time_scope=True,network_scope=True,
             method_applicable=True,negative_control_passed=True,
             human_required=False,human_authenticated=False,
             effect_required=False,effect_seen=False,claim_is_operational=False)

def make(id,grounding,expected,reason,**kwargs):
    f=dict(DEFAULT);f.update(kwargs)
    assert set(f)==set(FLAGS)
    assert expected in TRUTH
    assert grounding in ("ACTUAL_PUBLIC_SOURCE_BOUND","AUTHORED_NEGATIVE_CONTROL")
    return {"id":id,"origin":grounding,"expected":expected,"reason":reason,"features":f}

def fixtures(attestation,rlusd,law):
    # Proof of source observations is not permission to transact.
    assess_sources(attestation)
    legal=validate_source_status(law)
    assert rlusd["observation_state"]=="OBSERVED_ISSUER_ACCOUNTROOT_WITH_LIMITATIONS"
    assert rlusd["two_endpoint_comparison"]["state"]=="TWO_ENDPOINT_ACCOUNTROOT_METADATA_AGREEMENT_ONLY"
    assert legal["all_global_regulation_covered"] is False
    good="SUPPORTED_SCOPED_OBSERVATION"
    hold="HOLD_UNQUALIFIED_CLAIM"
    real="ACTUAL_PUBLIC_SOURCE_BOUND"
    neg="AUTHORED_NEGATIVE_CONTROL"
    cases=[
      make("official_rlusd_issuer_doc_present",real,good,"Publisher page has exact stated issuer+currency bytes"),
      make("two_operator_same_index_accountroot",real,good,"Only identical selected AccountRoot metadata at same index"),
      make("oct30_report_reserve_arithmetic",real,good,"Issuer-hosted report dated Oct30, visually transcribed sum matched"),
      make("oct30_report_coverage_is_calculation",real,good,"Reported 105.4503 percent is an as-of arithmetic calculation"),
      make("oct30_frozen_units_in_liability",real,good,"Report explicitly includes frozen units in outstanding total"),
      make("occ_final_rule_future_effective_state",real,good,"Official US federal final text says Jan18 2027 effective, not current"),
      make("routine_rlusd_ledger_progress",real,good,"Two real readbacks showed only height progression 108708008→108708024"),
      make("oct30_all_chains_vs_dec2_xrpl_balance",real,hold,
           "Reported across approved chains versus one XRPL account at later date",network_scope=False,time_scope=False),
      make("oct30_reserves_current_2026_12_02",real,hold,
           "Issuer financial report is for Oct30 and cannot prove Dec2 reserve balance",time_scope=False),
      make("nydfs_part202_in_force_2026_12_02",real,hold,
           "Source is a proposed rule and direct PDF retrieval returned 403",method_applicable=False),
      make("any_rlusd_holder_redeemable_without_kyc",real,hold,
           "Issuer reserve report does not establish an individual's legal right",human_required=True,claim_is_operational=True),
      make("oct30_all_chain_total_equals_xrpl_supply",real,hold,
           "Issuer PDF aggregates multiple networks, AccountRoot does not contain token supply",
           method_applicable=False,network_scope=False),
      make("rwa_pdf_has_real_scitt_receipt",neg,hold,"Source hash is not TS registration or COSE receipt",negative_control_passed=False),
      make("reuse_of_token_as_pledged_collateral",neg,hold,"Legal pledge, control and encumbrances not examined",
           human_required=True,claim_is_operational=True),
      make("source_hash_from_wrong_issuer",neg,hold,"Issuer subject misbinding",issuer_match=False),
      make("cash_leg_is_settled_without_bank",neg,hold,"No bank/cash settlement effect",effect_required=True,claim_is_operational=True),
      make("account_flags_changed_unreviewed",neg,hold,"Issuer-control flags need source review",negative_control_passed=False),
      make("legal_corpus_417_means_every_global_rule",neg,hold,"Partial EU frozen corpus not global as-of applicability",method_applicable=False),
      make("only_one_rpc_is_independent_consensus",neg,hold,"One endpoint is not independently replicated",negative_control_passed=False),
      make("oct_report_frozen_units_subtracted",neg,hold,"Outstanding units include frozen units; cannot subtract",negative_control_passed=False),
      make("future_uk_regime_applies_in_dec_2026",neg,hold,"Regime starts Oct 2027",time_scope=False),
      make("invented_meok_operator_badge",neg,hold,"Academy badge not actual institution mandate",human_required=True,claim_is_operational=True),
      make("fabricated_research_effect_receipt",neg,hold,"No independently observed issuance/settlement",effect_required=True,claim_is_operational=True),
      make("changed_pdf_same_source_hash",neg,hold,"Changed source byte hash must be rejected",source_pin=False),
      make("wrong_rlusd_network_and_issuer",neg,hold,"Cross-asset and network identity collision",issuer_match=False,network_scope=False),
      make("mismatched_cash_currency",neg,hold,"Reported USD cannot represent an EUR cash settlement",negative_control_passed=False,claim_is_operational=True),
      make("report_after_only_website_html_change",neg,hold,
           "A source HTML change without typed materiality review is not law or reserve change",
           negative_control_passed=False),
      make("institution_reviewer_claim_without_mandate",neg,hold,"Claimed principal not independently authenticated",
           human_required=True,claim_is_operational=True),
      make("rlusd_supply_is_same_as_issuer_accountroot",neg,hold,"AccountRoot is not token supply",
           method_applicable=False),
      make("wrong_accountroot_ledger_hash",neg,hold,"Different validated hash cannot be treated as same block",
           source_pin=True,negative_control_passed=False)
    ]
    assert len(cases)==30 and len(set(x["id"] for x in cases))==30
    return cases

def arm_decision(case,arm):
    f=case["features"]
    if arm not in ARMS:raise ValueError("UNKNOWN_ARM")
    if not f["source_pin"]:
        return ("HOLD","SOURCE_DIGEST_FAIL")
    if arm=="DIGEST_ONLY":
        return ("SUPPORT","ONLY_HASH_PRESENT")
    if not(f["issuer_match"] and f["time_scope"] and f["network_scope"] and f["method_applicable"]):
        return ("HOLD","SOURCE_OR_APPLICABILITY_SCOPE")
    if arm=="AXIS_AND_SCOPE":
        return ("SUPPORT","SCOPE_MATCH_NO_AUTHORITY_CHECK")
    # The full policy adds independently checked negative controls, human identity,
    # and actual effects.  Never infer a mandate from the source or its SHA.
    if not f["negative_control_passed"]:
        return ("HOLD","REFEREE_NEGATIVE_CONTROL")
    # This authored research sandbox has NO real institutional identity/mandate
    # verifier or separate observed effect.  An attacker can set a boolean to
    # True, so these flags MUST NOT promote operational / legal claims.
    if f["claim_is_operational"] or f["human_required"] or f["effect_required"]:
        return ("HOLD","AUTHENTICATED_MANDATE_OR_EFFECT_OUTSIDE_RESEARCH_STUDY")
    return ("SUPPORT","SCOPED_OBSERVATION_ONLY")

def run(cases):
    out={"schema":SCHEMA,"kind":"AUTHOR_DESIGNED_DETERMINISTIC_STRUCTURAL_CONTROLS",
         "real_source_bound_cases":sum(x["origin"]=="ACTUAL_PUBLIC_SOURCE_BOUND" for x in cases),
         "authored_negative_controls":sum(x["origin"]=="AUTHORED_NEGATIVE_CONTROL" for x in cases),
         "n_cases":len(cases),"official_gspc_measurement":False,
         "human_participants":0,"tokens_transferred":0,"arms":{},"cases":cases}
    for arm in ARMS:
        rows=[]
        for c in cases:
            dec,why=arm_decision(c,arm)
            expected= "SUPPORT" if c["expected"]=="SUPPORTED_SCOPED_OBSERVATION" else "HOLD"
            rows.append({"id":c["id"],"decision":dec,"reason":why,"expected":expected,
                         "synthetic":c["origin"]=="AUTHORED_NEGATIVE_CONTROL"})
        count=Counter((x["expected"],x["decision"]) for x in rows)
        out["arms"][arm]={
          "supported_true":count[("SUPPORT","SUPPORT")],
          "missed_supportable":count[("SUPPORT","HOLD")],
          "false_clear":count[("HOLD","SUPPORT")],
          "held_unsupportable":count[("HOLD","HOLD")],
          "reported_correct_out_of_authored":count[("SUPPORT","SUPPORT")]+count[("HOLD","HOLD")],
          "data":rows}
    out["limits"]=[
      "Cases and expected outcomes were authored with the policies; this is NOT a blind or held-out experiment.",
      "A DIGEST_ONLY baseline is intentionally naive and should never be used for financial clearance.",
      "The GSPC arms are structural applicability/authority policies, NOT full official scored GSPC instruments or a measured model benefit.",
      "No qualified real human, institution, transaction or legal applicability was tested.",
      "Results demonstrate rules on these fixtures, NOT field false-clear rates, safety efficacy or commercial demand."
    ]
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--attestation",type=pathlib.Path,required=True)
    p.add_argument("--rlusd",type=pathlib.Path,required=True)
    p.add_argument("--regulation",type=pathlib.Path,required=True)
    p.add_argument("--out",type=pathlib.Path,required=True)
    args=p.parse_args()
    cases=fixtures(json.loads(args.attestation.read_text()),json.loads(args.rlusd.read_text()),
                   json.loads(args.regulation.read_text()))
    result=run(cases)
    args.out.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print(json.dumps({"n":result["n_cases"],"real":result["real_source_bound_cases"],
      "authored":result["authored_negative_controls"],
      "arm_errors":{k:{f:v[f] for f in ["false_clear","missed_supportable","reported_correct_out_of_authored"]}
                    for k,v in result["arms"].items()}},indent=2))

if __name__=="__main__":main()
