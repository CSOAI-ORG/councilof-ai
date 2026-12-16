#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""RWA evidence dependency -> bounded *prospective* review/referee handoff.

This script is a READ ONLY research view of pinned public Council RLUSD source
reports.  It never posts a challenge to /api/hitl, uses a shared token, invents
a professional reviewer, publishes a correction, changes GSPC, signs a capsule,
calls a real asset service or sends correspondence.

The existing H.I.M. MCP adapter's framework allowlist does not contain RWA
and it refuses agent-driven approval: do not route US finance cases through a
pretend DORA/EU AI Act framework.  Rather than inventing one, produce a strict
candidate ledger for institution/manual technical and legal review *after* owner
approval. Existing Reaction/Claim Maintenance remains the actual work owner.
"""
from __future__ import annotations
import argparse
import datetime as dt
import hashlib
import json
import pathlib
import re
from rlusd_evidence_event import load_fabric
from rwa_venturi_capsule_candidate import load_venturi

HERE=pathlib.Path(__file__).resolve().parent
REPO=HERE.parents[1]
FABRIC_FILE=(REPO/"packages"/"evidence-fabric"/"event.py")
if not FABRIC_FILE.is_file():
    FABRIC_FILE=HERE/"pinned_evidence_event.py"
VENTURI_FILE=(REPO/"packages"/"venturi-capsule"/"venturi_capsule.py")
if not VENTURI_FILE.is_file():
    VENTURI_FILE=HERE/"venturi_ref"/"venturi_capsule.py"

SCHEMA = "csoai.rwa-him-source-change-review-candidates/0.1"
CASE_SCHEMA = "csoai.rwa-unassigned-review-candidate/0.1"
SUBJECT = "RLUSD::XRPL::Ripple-public-source-study"
GRAPH_ROOT = "d9085520eb383f6ef6b1fd0fb923cf91e399f825eb6dea1eadf0c1b800361555"
CAPSULE_ROOT = "1b9c775b00ad34d9d76d3bc7d5ec5c0d7e54db18529e5552a4c3c614d1bc3c0e"
CAP_IDS = (
    "d8f0057e74e1933176fd50b3804bd402da36f5fa31ace6cd4d3f371470892d2c",
    "5c6ae32706631a1106215a618accdfe5889a6a5384081ec67e3a4c132d3109be",
    "e480f8ae6f93800e576fcff8b4894303d23a81a10808527b17fc44c272fba611",
)
REVIEW_ROLES = (
    "ISSUER_LEGAL_COUNSEL",
    "COLLATERAL_TRUSTEE_OR_AUTHORISED_AGENT",
    "INSTITUTION_CUSTOMER_ENTITLEMENT_OPERATOR",
)
NONE = "NOT_AUTHENTICATED_NOT_ENROLLED"
REG_FAMILY = {
    "nydfs-usd-stablecoin-guidance-2022",
    "nydfs-part-202-proposal-2026",
    "occ-final-genius-2026",
    "fca-crypto-regime-2027",
}
CONSEQUENTIAL_ACTIONS = ("REDEEM_REVIEW_SIMULATION", "PLEDGE_REVIEW_SIMULATION")
VALID_MODES = ("PUBLIC_RESEARCH_ONLY",) + CONSEQUENTIAL_ACTIONS


def jbytes(o):
    return json.dumps(o,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode("utf8")


def sha(raw): return hashlib.sha256(raw).hexdigest()


def source_controls(graph,capsules,change,terms,roles,regulation):
    if graph.get("thread",{}).get("schema")!="csoai.rwa-evidence-thread/0.1" or \
            graph["thread"].get("graph_plain_jcs_sha256_not_merkle")!=GRAPH_ROOT:
        raise ValueError("PINNED_EVIDENCE_GRAPH_UNQUALIFIED")
    if [x.get("state") for x in graph.get("events",[])]!=["PARTIAL","PARTIAL","UNCHECKABLE"]:
        raise ValueError("CANONICAL_EVIDENCE_STATES_CHANGED")
    if capsules.get("schema")!="csoai.rwa-research-capsule-list/0.1" or \
            capsules.get("batch_unsigned_rfc6962_merkle_root")!=CAPSULE_ROOT or \
            [x.get("capsule_id") for x in capsules.get("capsules",[])]!=list(CAP_IDS):
        raise ValueError("CAPSULE_SOURCE_AND_ROOT_MISMATCH")
    if [x["measurement_state"] for x in capsules["capsules"]] != ["PARTIAL","PARTIAL","UNCHECKABLE"] or \
            capsules.get("signer") is not None or capsules.get("scitt") is not None or \
            capsules.get("execution_authority") is not False:
        raise ValueError("UNSUPPORTED_CAPSULE_AUTHORISATION")
    # Recompute canonical source graph and native capsule identity rather than
    # trusting the caller's self-reported Merkle and JCS digest strings.
    fabric=load_fabric(FABRIC_FILE)
    venturi=load_venturi(VENTURI_FILE)
    graph_data=dict(graph["thread"])
    graph_digest=graph_data.pop("graph_plain_jcs_sha256_not_merkle")
    if sha(fabric.jcs(graph_data))!=graph_digest:
        raise ValueError("GRAPH_JCS_REPLAY_MISMATCH")
    if len(graph["events"])!=3:
        raise ValueError("GRAPH_EVENT_COUNT_WRONG")
    for e in graph["events"]:
        if fabric.validate(e):
            raise ValueError("EVIDENCE_EVENT_ID_AND_SCHEMA_UNQUALIFIED")
        if e.get("signature") is not None or e.get("value") is not None:
            raise ValueError("UNSUPPORTED_MEASUREMENT_OR_SIGNED_EVENT")
    for capsule in capsules["capsules"]:
        if venturi.capsule_id(capsule)!=capsule.get("capsule_id"):
            raise ValueError("VENTURI_CAPSULE_JCS_REPLAY_MISMATCH")
        if capsule.get("authority_state")!="NONE: measurement only; this capsule grants and records no execution authority":
            raise ValueError("AUTHORITY_STATE_CHANGED")
        if capsule.get("sources",{}).get("evidence_fabric_graph_jcs_sha256")!=graph_digest:
            raise ValueError("CAPSULE_GRAPH_BINDING_MISMATCH")
    if venturi.merkle_root([x["capsule_id"] for x in capsules["capsules"]])!=CAPSULE_ROOT:
        raise ValueError("VENTURI_RFC6962_REPLAY_MISMATCH")
    if capsules.get("provision_binding") is not None or capsules.get("admitted_to_gspc") is not False:
        raise ValueError("UNSUPPORTED_GLOBAL_REGULATORY_OR_GSPC_ADMISSION")
    c=change.get("frozen_to_fluid_comparison",{})
    if (c.get("state")!="MONITOR_ROUTINE_LEDGER_PROGRESS_NO_REVIEW"
            or c.get("review_candidates")!=[]
            or c.get("automatic_human_review_request") is not False
            or c.get("correction_published") is not False):
        raise ValueError("ACTUAL_ROUTINE_LEDGER_STATE_NOT_REPRODUCED")
    if len(c.get("routine_monitoring",[]))!=1 or \
            c["routine_monitoring"][0].get("kind")!="PINNED_LEDGER_INDEX_ADVANCED":
        raise ValueError("ROUTINE_MONITORING_NOT_PINNED")
    old,new=c["routine_monitoring"][0].get("from"),c["routine_monitoring"][0].get("to")
    if (old,new)!=(108708008,108708024):
        raise ValueError("WRONG_TWO_OBSERVED_LEDGER_HEIGHTS")
    changed_terms=terms.get("comparison_to_prior",{})
    if terms.get("source_published_last_updated")!="2026-11-16" or \
            changed_terms.get("state")!="IDENTICAL_SOURCE_BYTES" or \
            changed_terms.get("correction_published") is not False:
        raise ValueError("TERMS_HAVE_CHANGED_OR_NOT_PINNED")
    if roles.get("schema")!="csoai.rlusd-issuer-collateral-trustee-timeline/0.1" or \
            roles.get("temporal_relationships",{}).get("trustee_security_interest_effective_on_report_date") != "NOT_PROVED_BY_CHARTER_AND_TERMS_DATES_ALONE" or \
            roles.get("HIM_review_candidate",{}).get("mandate_verified") is not False or \
            tuple(roles["HIM_review_candidate"].get("needed_roles",[]))!=REVIEW_ROLES:
        raise ValueError("HOLDER_LEGAL_AUTHORITY_UNQUALIFIED")
    if regulation.get("schema")!="csoai.rwa-regulatory-status-asof/0.1" or \
            regulation.get("all_global_regulation_covered") is not False or \
            regulation.get("individual_issuer_applicability_established") is not False:
        raise ValueError("REGULATORY_SCOPE_UNQUALIFIED")
    refs=regulation.get("source_rows",[])
    if len(refs)!=4 or set(x.get("id") for x in refs)!=REG_FAMILY:
        raise ValueError("REGULATORY_SOURCE_INVENTORY_MISMATCH")
    pdf_scope=graph["report_join"].get("temporal_join",{})
    if pdf_scope.get("state")!="HOLD_SCOPE_AND_TIME_NOT_COMPARABLE" or \
            pdf_scope.get("liability_vs_xrpl_accountroot_reconciled") is not False:
        raise ValueError("RECONCILIATION_SCOPE_FALSE_CLEAR")
    return refs


def case(category,topic,source_revision,kind,role,issue,evidence_ids,why,signals=None):
    if not isinstance(topic,str) or not re.fullmatch(r"[a-z0-9_-]{3,65}",topic):
        raise ValueError("INVALID_TOPIC")
    if source_revision is not None and (not isinstance(source_revision,str) or
            not re.fullmatch(r"[a-f0-9]{64}",source_revision)):
        raise ValueError("UNQUALIFIED_SOURCE_DIGEST")
    key="|".join((SUBJECT,topic,source_revision or "SOURCE_UNAVAILABLE",kind))
    return {
        "schema":CASE_SCHEMA,
        "case_id":"rwa-"+sha(key.encode())[:24],
        "subject":SUBJECT,
        "routing_class":category,
        "issue_kind":kind,
        "topic":topic,
        "scope":"HISTORICAL_PUBLIC_RESEARCH_ONLY",
        "proposed_owner_role":role,
        "reason":issue,
        "source_bytes_sha256":source_revision,
        "source_bytes_verified_available":source_revision is not None,
        "source_evidence_event_ids":evidence_ids,
        "proposed_next_check":why,
        "signals":signals or [],
        "assigned_reviewer_identity":None,
        "authenticated_institutional_mandate":False,
        "professional_competence_evaluated":False,
        "real_HIM_case_created":False,
        "correction_published":False,
        "actual_asset_or_money_effect":False,
        "formal_signing_or_transparency_receipt":False
    }


def build(graph,capsules,change,terms,roles,regulation,mode="PUBLIC_RESEARCH_ONLY"):
    if mode not in VALID_MODES:raise ValueError("REAL_EFFECTS_NOT_AN_AVAILABLE_MODE")
    refs=source_controls(graph,capsules,change,terms,roles,regulation)
    refbyid={x["id"]:x for x in refs}
    event_ids=[e["event_id"] for e in graph["events"]]
    review_candidates=[]
    monitoring=[]
    recoveries=[]
    future=[]

    monitor=change["frozen_to_fluid_comparison"]["routine_monitoring"][0]
    monitoring.append({
        "topic":"ledger_index_progress",
        "state":"MONITOR_RATHER_THAN_HUMAN_CASE",
        "from":monitor["from"],"to":monitor["to"],
        "new_professional_review_tasks":0,
        "source_revision":event_ids[0],
    })
    monitoring.append({
        "topic":"current_published_terms_identity",
        "state":"NO_TYPED_SOURCE_CHANGE",
        "document_last_updated":"2026-11-16",
        "new_professional_review_tasks":0,
        "source_revision":terms["source_sha256"]
    })
    # Confirmed *publisher text* and a comparison may be usable; claimant
    # identity/legal rights and off-chain reserve register are missing.
    if mode in CONSEQUENTIAL_ACTIONS:
        review_candidates.append(case(
            "PROPOSED_FINANCIAL_DATA_REVIEW","multinetwork_reserve_supply_join",graph["events"][1]["claim"]["source_sha256"],
            "BANK_DATA_REQUIRED","FINANCIAL_RISK_ANALYST",
            "Oct30 approved-network issuer liabilities and Dec2 XRPL AccountRoot are not the same field or date",
            [event_ids[0],event_ids[1],event_ids[2]],
            "Issuer-authorised all-network supply at identical report as-of, bank reserve/custodian statement, independent receiver",
            ["REPORT_DATE_DIFF_33_DAYS","ACCOUNTROOT_METADATA_NOT_SUPPLY"]))
        review_candidates.append(case(
            "PROPOSED_LEGAL_AND_ENTITLEMENT_REVIEW","trustee_customer_rights_asof_report",terms["source_sha256"],
            "CONSEQUENTIAL_LEGAL_RIGHTS","ISSUER_LEGAL_COUNSEL_OR_CUSTOMER_ENTITLEMENT_OWNER",
            "OCC charter effective Oct26, Oct30 reserve measurement, and Nov16 terms cannot by themselves date trustee's operative security interest",
            [event_ids[1],event_ids[2]],
            "Review effective security instrument, customer agreement/eligibility, issuer/trustee mandate with competent counsel",
            ["PUBLIC_CHARTER_STATUS_NOT_TRUST_INSTRUMENT","CUSTOMER_IDENTITY_UNVERIFIED"]))

    live_rows=regulation.get("live_http_capture",{}).get("sources",[])
    for row in live_rows:
        id=row.get("id")
        if id not in REG_FAMILY:raise ValueError("UNAPPROVED_REGULATOR_ID")
        if row.get("state")=="UNCHECKABLE_OFFICIAL_SOURCE_RESPONSE":
            recoveries.append(case("SOURCE_RECOVERY_NOT_LEGAL_CLEARANCE",
                "nydfs_proposed_document_retrieval",None,
                "UNAVAILABLE_PUBLIC_SOURCE","REGULATORY_SOURCE_OPERATOR",
                "The proposed NYDFS Part202 document was inaccessible at the observed source, not known operative law",
                [event_ids[2]],
                "Independent permitted source retry or official agency publication; no automated legal effect"))
        elif row.get("state")=="SOURCE_DRIFT_REVIEW_REQUIRED":
            review_candidates.append(case("PROPOSED_SOURCE_NORMALISER_TRIAGE",
                id.replace("-","_"),row.get("observed_sha256"),
                "HTML_BYTE_DRIFT_UNQUALIFIED","REGULATORY_SOURCE_METHOD_OWNER",
                "Official source page bytes differ; no typed provision or effective-date change established",
                [event_ids[2]],
                "Pin both source revisions, typed extract applicable clause if rights permit; only then ask legal reviewer"))
    for id in ("occ-final-genius-2026","fca-crypto-regime-2027"):
        row=refbyid[id]
        if row["state"]!="PUBLISHED_FUTURE_EFFECTIVE_NOT_CURRENT":
            raise ValueError("FUTURE_RULE_MISCLASSIFIED")
        future.append({"source_id":id,"effective_date":row["reported_effective_date"],
                       "state":"FUTURE_EFFECTIVE_MONITOR_ONLY",
                       "institution_applicability":"NOT_ESTABLISHED",
                       "human_review_request_now":False})
    allcases=review_candidates+recoveries
    if len({x["case_id"] for x in allcases})!=len(allcases):
        raise ValueError("DUPLICATE_CASE_OR_SIGNAL")
    return {
        "schema":SCHEMA,
        "kind":"READ_ONLY_CANDIDATE_QUEUE_NOT_ENROLLED_HUMAN_PROCESS",
        "mode":mode,
        "original_evidence_graph_sha256":GRAPH_ROOT,
        "original_unsigned_research_merkle_root":CAPSULE_ROOT,
        "source_capsule_ids":list(CAP_IDS),
        "observed_reporting_day":"2026-12-02",
        "monitoring":monitoring,
        "regulatory_future":future,
        "review_candidates":review_candidates,
        "source_recoveries":recoveries,
        "human_candidate_count":sum(x["routing_class"] in ("PROPOSED_LEGAL_AND_ENTITLEMENT_REVIEW","PROPOSED_FINANCIAL_DATA_REVIEW") for x in allcases),
        "technical_source_triage_count":sum(x["routing_class"]=="PROPOSED_SOURCE_NORMALISER_TRIAGE" for x in allcases),
        "cases_submitted_to_him":0,
        "qualified_human_decisions":0,
        "cross_source_reconciliation_accepted":False,
        "known_unsignable_authority":NONE,
        "legacy_him_rwa_framework_supported":False,
        "production_authority":False,
        "signed_or_scitt_registered":False,
        "gspc_board_updated":False,
        "asset_trade_or_customer_redemption_performed":False,
        "corrected_historical_capsules":False,
        "privacy_scope":"PUBLIC_NONPERSONAL_RESEARCH_SOURCES_ONLY",
        "limitations":[
            "These are offline proposals and source operator work items, not actual H.I.M. cases, credentialled humans or formal amendments.",
            "Routine ledger progress and unchanged public terms did not create a paid human review task.",
            "The source-normaliser cases may be innocuous HTML changes rather than substantive legal amendments.",
            "The NYDFS proposal source was unavailable; unavailable is not the same as withdrawn, adopted or in force.",
            "A human decision needs independent identity, institution-issued mandate, conflict/expiry check and separate observed effect.",
            "This draft cannot use one of the existing H.I.M. framework aliases to manufacture a US financial-law approval."
        ]
    }


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=pathlib.Path,default=pathlib.Path(__file__).resolve().parent)
    p.add_argument("--mode",choices=VALID_MODES,default="PUBLIC_RESEARCH_ONLY")
    p.add_argument("--out",type=pathlib.Path,required=True)
    x=p.parse_args()
    root=x.root
    names=("rwa-rlusd-evidence-thread.json","rwa-venturi-capsule-research.json",
           "rlusd-followup-source-diff.json","rlusd-terms-followup-source-readback.json",
           "rlusd-role-timeline.json","rwa-regulatory-scope-report.json")
    args=[json.loads((root/name).read_text()) for name in names]
    out=build(*args,mode=x.mode)
    x.out.write_text(json.dumps(out,indent=2,sort_keys=True)+"\n")
    print(json.dumps({"mode":out["mode"],"read_only":True,
        "monitoring":len(out["monitoring"]),
        "proposed_cases":len(out["review_candidates"]),
        "source_recoveries":len(out["source_recoveries"]),
        "actual_him_submissions":out["cases_submitted_to_him"],
        "qualified_humans":out["qualified_human_decisions"],
        "correction_published":False},indent=2))

if __name__=="__main__":main()
