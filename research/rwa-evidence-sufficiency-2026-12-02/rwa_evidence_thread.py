#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Unsigned, provenance-linked RWA Evidence Spine *thread* for RLUSD source and
an out-of-scope reconciliation. Uses the exact existing Council Evidence Fabric.
NOT a signed capsule, legal owner, issuer attestation, SCITT registration,
Merkle/OTS root, public GSPC measurement or independent real-world settlement.
"""
import argparse
import datetime as dt
import hashlib
import json
import pathlib
from rwa_reserve_temporal import join,assess_sources,SHA256 as PDF_SHA256
from rwa_regulatory_status import validate_source_status
from rlusd_evidence_event import load_fabric

EVENT_SCHEMA="csoai.evidence-event/0.1"
GRAPH_SCHEMA="csoai.rwa-evidence-thread/0.1"
URL="https://cdn.sanity.io/files/ior4a5y3/production/cde668014d46ea16250f8eda81d4785b87f31105.pdf/RLUSD_Attestation_Report_-_October_2026%20Final.pdf"
PERIOD="2026-10-30"
RLUSD_EVENT_ID="sha256:ea83c3eca9923ad0b3c114acc143a4b7b35bdca2e87d292d062cdaeaf42f1c11"

def sha(x):return hashlib.sha256(x).hexdigest()

def check_event_doc(ev,fabric):
    if ev.get("schema")!=EVENT_SCHEMA or fabric.validate(ev):
        raise ValueError("UNQUALIFIED_EVIDENCE_FABRIC_EVENT")
    if ev.get("signature") is not None or ev.get("anchors",{}).get("ots")!="none":
        raise ValueError("SIGNED_SOURCE_UNSUPPORTED")
    if ev.get("state") not in ("PARTIAL","UNCHECKABLE") or ev.get("value") is not None:
        raise ValueError("UNSUPPORTED_GSPC_MEASUREMENT")
    return True

def build_thread(scope,rlusd,law,accountroot_event,producer_bytes,fabric,observation_at):
    # The source report is pinned from an earlier independently executed
    # PDF fetch.  This graph builder does NOT fetch it, so don't fabricate
    # a fresh independent source readback here.
    src=join(scope,rlusd,observed_at=observation_at,pdf_readback=None)
    legal=validate_source_status(law,as_of="2026-12-02")
    if (legal["all_global_regulation_covered"] is not False or
        any(x["legal_applicability"]!="HUMAN_REVIEW_REQUIRED" for x in legal["source_rows"])):
        raise ValueError("REGULATORY_SCOPE_FALSE_CLEAR")
    if accountroot_event.get("event_id")!=RLUSD_EVENT_ID or fabric.validate(accountroot_event):
        raise ValueError("ACCOUNTROOT_EVENT_NOT_QUALIFIED")
    if accountroot_event["observed"]["ledger_index"]!=rlusd["two_endpoint_comparison"]["ledger_index"]:
        raise ValueError("ACCOUNTROOT_EVENT_LEDGER_INDEX_MISMATCH")
    if src["temporal_join"]["state"]!="HOLD_SCOPE_AND_TIME_NOT_COMPARABLE":
        raise ValueError("TEMPORAL_SOURCE_OVERCLAIM")
    report_oct=src["reported_periods"][-1]
    mhash=sha(producer_bytes)
    reserve=fabric.build(
      subject={"kind":"web_page","locator":URL,"declared_by":"Issuer-hosted independent accountant report (PDF)"},
      claim={"text":"The issuer-hosted October report presents dated reserves and outstanding stablecoin units for its approved network aggregate.",
             "source_url":URL,"source_sha256":PDF_SHA256,
             "read_at":observation_at},
      method={"id":"csoai.rwa-reserve-period-source-readback/0.1","version":"0.1","holder":"csoai","code_sha256":mhash},
      declared={
        "asset":"RLUSD","issuer_report_date":"2026-11-23",
        "as_of":"2026-10-30","network_scope":"ALL_APPROVED_NETWORKS_AS_REPORTED",
        "liabilities_reported_units":report_oct["reported_outstanding_units_approved_networks"],
        "reported_reserve_usd":report_oct["reported_reserve_usd"],
        "frozen_units_included_in_reported_liabilities":report_oct["frozen_units_already_in_total"]},
      observed={
        "pdf_original_sha256":PDF_SHA256,
        "source_total_reserve_by_class":report_oct["reserve_composition_usd"],
        "summed_from_reported_classes_usd":report_oct["reported_reserve_usd"],
        "calculated_report_date_surplus_usd":report_oct["calculated_surplus_usd"],
        "calculated_report_date_coverage_percent":report_oct["calculated_coverage_percent"],
        "verification_tier":"ISSUER_HOSTED_DOCUMENT_HASH_PLUS_EXPLICIT_VISUAL_TRANSCRIPTION",
        "underlying_custodian_bank_accounts_read":"NOT_OBTAINED",
        "accountant_signing_key_authenticated":"NOT_OBTAINED"},
      state="PARTIAL",value=None,
      negative_control={"id":None,"expected":None,"got":"NOT_RUN"},
      limits=[
         "The reserve table was transcribed from the issuer-hosted PDF and arithmetically checked; underlying bank balances were not independently read.",
         "Reported outstanding units cover approved networks, not the one XRPL AccountRoot observed separately.",
         "As-of 30 October and issued 23 November; it cannot establish reserve sufficiency on 2 December.",
         "No qualified holder redemption right, fund title, legal compliance finding or financial transaction is asserted.",
         "No signer identity, COSE/SCITT receipt, OTS, professional approval or Council official measurement is issued here."],
      maintenance=None,supersedes=None
    )
    check_event_doc(reserve,fabric)
    comparison=fabric.build(
      subject={"kind":"model_run","locator":"RLUSD::report-2026-10-30-vs-XRPL-AccountRoot-2026-12-02",
               "declared_by":"CSOAI independent RWA research comparison"},
      claim={"text":"A multi-network October issuer reserve report and a later single-network XRPL AccountRoot observation cannot establish current token liability-to-reserve reconciliation.",
             "source_url":URL,"source_sha256":PDF_SHA256,
             "read_at":observation_at},
      method={"id":"csoai.rwa-attestation-to-ledger-temporal-join/0.1","version":"0.1",
              "holder":"csoai","code_sha256":mhash},
      declared={
         "report_as_of":PERIOD,"issuer_document_date":scope["issued_date"],
         "report_network_scope":"ALL_APPROVED_NETWORKS",
         "xrpl_observation_network_scope":"XRPL_ACCOUNTROOT_ONLY",
         "issuer_claimed_title_or_ownership":False},
      observed={
         "reserve_event_id":reserve["event_id"],
         "accountroot_event_id":accountroot_event["event_id"],
         "reported_reserve_usd":report_oct["reported_reserve_usd"],
         "reported_outstanding_multi_network_units":report_oct["reported_outstanding_units_approved_networks"],
         "xrpl_observation_index":src["xrpl_observation"]["ledger_index"],
         "comparison_state":"HOLD_SCOPE_AND_TIME_NOT_COMPARABLE",
         "source_age_days":src["temporal_join"]["as_of_age_days_at_accountroot_capture"],
         "regulatory_source_count":legal["source_count"],
         "regulatory_applicability":"HUMAN_REVIEW_REQUIRED",
         "network_total_supply_from_rpc":"UNMEASURED",
         "actual_asset_holder_eligibility":"NOT_OBSERVED"},
      state="UNCHECKABLE",value=None,
      negative_control={"id":None,"expected":None,"got":"NOT_RUN"},
      limits=[
        "At-report-date reserve and liability figures are an aggregate issuer publication, while the later XRPL AccountRoot contains metadata, not the supply across chains.",
        "An event or receipt alone does not convey beneficial ownership, loan collateral eligibility, custody or bank settlement.",
        "Official publication of a proposed or future regulation is not proof that it is currently applicable to this instrument or entity.",
        "Institution-appointed human review is needed for any consequential legal, redemption or transfer decision.",
        "No GSPC score, external academic review, SCITT receipt, root ceremony, crypto signature or automatic correction is claimed."],
      supersedes=None,maintenance=None
    )
    check_event_doc(comparison,fabric)
    nodes=[
      {"event_id":accountroot_event["event_id"],"kind":"ISSUER_XRPL_ACCOUNTROOT_METADATA",
       "state":accountroot_event["state"]},
      {"event_id":reserve["event_id"],"kind":"ISSUER_HOSTED_RESERVE_REPORT_DATE",
       "state":reserve["state"]},
      {"event_id":comparison["event_id"],"kind":"CROSS_SYSTEM_RECONCILIATION_SCOPE_GATE",
       "state":comparison["state"]}
    ]
    edges=[
      {"from":accountroot_event["event_id"],"to":comparison["event_id"],
       "relation":"COMPARE_AS_INCOMPARABLE_SCOPE_NOT_SUPERSEDE"},
      {"from":reserve["event_id"],"to":comparison["event_id"],
       "relation":"COMPARE_AS_INCOMPARABLE_SCOPE_NOT_SUPERSEDE"}
    ]
    graph={
      "schema":GRAPH_SCHEMA,"issuer_subject":"RLUSD::XRPL::Ripple-public-doc",
      "events":nodes,"dependencies":edges,
      "regulatory_versions":legal["source_rows"],
      "global_legal_coverage":"NOT_ESTABLISHED",
      "actual_regulatory_applicability":"HUMAN_REVIEW_REQUIRED",
      "human_decision_receipt":None,"institutional_effect_receipt":None,
      "signed_root":None,"scitt_receipt":None,"ots_receipt":None,
      "asset_transfer":False,"customer_payment":False,
      "source_relation":"DID_NOT_SUPERSEDE_OR_CERTIFY_ORIGINAL_DOCUMENT",
      "scope_limit":"PUBLISHER_SOURCE_AND_SAME_LEDGER_PUBLIC_ACCOUNTROOT_NOT_LEGAL_ASSET_RECONCILIATION"}
    graph["graph_plain_jcs_sha256_not_merkle"]=sha(fabric.jcs(graph))
    return {"events":[accountroot_event,reserve,comparison],"thread":graph,
            "report_join":src,"source_legality":legal}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--attestation",type=pathlib.Path,required=True)
    p.add_argument("--rlusd",type=pathlib.Path,required=True)
    p.add_argument("--regulation",type=pathlib.Path,required=True)
    p.add_argument("--accountroot-event",type=pathlib.Path,required=True)
    p.add_argument("--fabric",type=pathlib.Path,required=True)
    p.add_argument("--out",type=pathlib.Path,required=True)
    args=p.parse_args()
    data=build_thread(
      json.loads(args.attestation.read_text()),json.loads(args.rlusd.read_text()),
      json.loads(args.regulation.read_text()),json.loads(args.accountroot_event.read_text()),
      pathlib.Path(__file__).read_bytes(),load_fabric(args.fabric),"2026-12-02T04:40:00+00:00")
    args.out.write_text(json.dumps(data,indent=2,sort_keys=True)+"\n")
    print(json.dumps({"event_ids":[x["event_id"] for x in data["events"]],
      "states":[x["state"] for x in data["events"]],
      "graph_sha256_plain_jcs":data["thread"]["graph_plain_jcs_sha256_not_merkle"],
      "signed":False,"scitt_registered":False,"owner_legal_clearance":False},indent=2))

if __name__=="__main__":main()
