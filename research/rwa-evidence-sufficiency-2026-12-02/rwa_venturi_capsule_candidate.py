#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Three real-source RESEARCH ONLY Measurement Capsules in Council Venturi 0.2.

Uses original pinned venturi_capsule.capsule_id + RFC6962 merkle_root, and
the existing Evidence Fabric's independent RFC8785 JCS encoder.  No new
official GSPC measurement, signer, receipt, daily index, root ceremony,
institutional claim, transfer, payment or globally-applicable law.
"""
import argparse,hashlib,importlib.util,json,pathlib,sys
from rlusd_evidence_event import load_fabric
from rwa_reserve_temporal import assess_sources,SHA256 as REPORT_SHA
from rwa_regulatory_status import validate_source_status

SCHEMA="csoai.measurement-capsule/0.2"
BATCH_SCHEMA="csoai.rwa-research-capsule-list/0.1"
AUTHORITY="NONE: measurement only; this capsule grants and records no execution authority"
VENTURI_SHA="c25a98ff38b68c6080f652ce6e5648551852917a5af794f6fdd12872148d49eb"
ISSUER="rMxCKbEDwqr76QuheSUMdEGf4B9xJ8m5De"
SOURCE_DATE="2026-12-02T04:40:00Z"
MAX_CAPSULE_BYTES=3072
PDF_URL="https://cdn.sanity.io/files/ior4a5y3/production/cde668014d46ea16250f8eda81d4785b87f31105.pdf/RLUSD_Attestation_Report_-_October_2026%20Final.pdf"

def sha(b):return hashlib.sha256(b).hexdigest()

def load_venturi(path):
 path=pathlib.Path(path)
 if sha(path.read_bytes())!=VENTURI_SHA:
  raise ValueError("SOURCE_VENTURI_REFERENCE_CHANGED")
 if str(path.parent) not in sys.path:sys.path.insert(0,str(path.parent))
 sp=importlib.util.spec_from_file_location("csoai_existing_venturi_reference",str(path))
 module=importlib.util.module_from_spec(sp);sp.loader.exec_module(module)
 if module.SCHEMA!=SCHEMA:raise ValueError("VENTURI_REFERENCE_SCHEMA_CHANGED")
 return module

def payload(*,kind,subject_id,claim,declared,observed,differential,sources,state,limitations):
 return {
  "schema":SCHEMA,"kind":kind,"subject_id":subject_id,
  "claim":claim,"declared":declared,"observed":observed,"differential":differential,
  "sources":sources,"measurement_state":state,
  "authority_state":AUTHORITY,"effect_reference":None,
  "observed_at":SOURCE_DATE,"correction_pointer":None,
  "limitations":limitations,
 }

def build(thread,legal,scope,terms,venturi,fabric,method_bytes):
 if thread.get("thread",{}).get("schema")!="csoai.rwa-evidence-thread/0.1":
  raise ValueError("NOT_THE_EXISTING_THREE_EVENT_GRAPH")
 legal=validate_source_status(legal)
 if legal["all_global_regulation_covered"] is not False:
  raise ValueError("LEGAL_COVERAGE_OVERCLAIM")
 reports=assess_sources(scope)
 if terms.get("source_state")!="SOURCE_CLAUSES_OBSERVED_WITH_LIMITATIONS":
  raise ValueError("UNQUALIFIED_ISSUER_CUSTOMER_TERMS")
 if terms.get("source_published_last_updated")!="2026-11-16":
  raise ValueError("LEGAL_ASOF_UNQUALIFIED")
 if [x["state"] for x in thread["events"]] !=["PARTIAL","PARTIAL","UNCHECKABLE"]:
  raise ValueError("SOURCE_EVENT_SCOPE_UNQUALIFIED")
 root=thread["thread"]["graph_plain_jcs_sha256_not_merkle"]
 if not isinstance(root,str) or len(root)!=64:
  raise ValueError("GRAPH_DIGEST_UNQUALIFIED")
 events=thread["events"]
 oc=reports[-1]
 source_common={"evidence_fabric_graph_jcs_sha256":root,
                "research_method_sha256":sha(method_bytes)}
 caps=[
  payload(
   kind="measurement.rwa-issuer-accountroot-source",subject_id="RLUSD:XRPL:"+ISSUER,
   claim={"dimension":"ISSUER_ACCOUNTROOT_METADATA","statement":"Compare publisher-stated XRPL RLUSD issuer ID with two same-ledger public AccountRoot responses, within observed scope"},
   declared={"issuer_account":ISSUER,"network":"XRPL Mainnet","issuer_document":events[0]["claim"]["source_url"]},
   observed={"two_endpoint_status":"AGREEMENT_ON_SELECTED_ACCOUNTROOT_METADATA_ONLY",
             "ledger_index":events[0]["observed"]["ledger_index"],
             "accountroot_source_event_id":events[0]["event_id"],
             "network_consensus_independently_verified":False},
   differential={"token_supply":"UNMEASURED","legal_owner":"UNMEASURED","bank_settlement":"UNMEASURED"},
   sources={**source_common,"issuer_document_sha256":events[0]["claim"]["source_sha256"]},
   state="PARTIAL",
   limitations=["Same-index two-RPC selected AccountRoot is not outstanding token supply or independent network consensus",
                "Issuer document is publisher source, not an authenticated signed bank/custodian instruction",
                "No real human mandate or action authority"]),
  payload(
   kind="measurement.rwa-reported-reserve-source",subject_id="RLUSD:issuer-report:2026-10-30",
   claim={"dimension":"ISSUER_REPORTED_RESERVE_ARITHMETIC","statement":"Check the October issuer-hosted financial report's three reserve classes against its date-scoped total"},
   declared={"date":"2026-10-30","networks":"ALL_APPROVED_NETWORKS",
             "reported_outstanding_units":oc["reported_outstanding_units_approved_networks"],
             "reported_reserves_usd":oc["reported_reserve_usd"]},
   observed={"treasury_usd":oc["reserve_composition_usd"]["us_treasury_bills"],
             "money_market_usd":oc["reserve_composition_usd"]["government_money_market_funds"],
             "cash_deposits_usd":oc["reserve_composition_usd"]["cash_usd_deposits"],
             "calculated_surplus_usd":oc["calculated_surplus_usd"],
             "calculated_coverage_percent":oc["calculated_coverage_percent"],
             "issuer_report_event_id":events[1]["event_id"]},
   differential={"underlying_bank_records":"NOT_OBSERVED",
                 "accountant_signature_verified":"NOT_OBSERVED",
                 "current_dec2_reserve":"NOT_OBSERVED"},
   sources={**source_common,"official_issuer_pdf_sha256":REPORT_SHA,"url":PDF_URL},
   state="PARTIAL",
   limitations=["Numbers transcribed from a visually inspected issuer-hosted PDF, not independent bank-account proof",
                "Issuer report observation was Oct 30; issued Nov 23; not present-day reserves",
                "Frozen units are already part of outstanding liabilities, not a deductible balance"]),
  payload(
   kind="measurement.rwa-cross-network-temporal-join",subject_id="RLUSD:Oct30-all-chain-vs-Dec2-XRPL",
   claim={"dimension":"RECONCILIATION_SCOPE","statement":"Does the Oct30 all-network issuer reserve report reconcile to the Dec2 single-XRPL AccountRoot observation"},
   declared={"reserve_report_asof":"2026-10-30","source_network_scope":"ALL_APPROVED_NETWORKS",
             "ledger_network_scope":"XRPL_ACCOUNTROOT_ONLY","issuer_user_terms_last_updated":"2026-11-16"},
   observed={"comparison_state":"HOLD_SCOPE_AND_TIME_NOT_COMPARABLE",
             "source_time_gap_days":33,"reported_liabilities":oc["reported_outstanding_units_approved_networks"],
             "qualifying_ledger_supply":"UNMEASURED",
             "source_graph_comparison_event_id":events[2]["event_id"]},
   differential={"network_and_date_equivalence":False,
                 "legal_user_entitlement":"REVIEW_REQUIRED",
                 "issuer_to_trustee_rights_asof_report":"NOT_ESTABLISHED",
                 "real_human_authority":"NONE"},
   sources={**source_common,"reserve_pdf_sha256":REPORT_SHA,
            "issuer_terms_selected_marker_sha256":terms["selected_marker_digest_not_full_contract_digest"]},
   state="UNCHECKABLE",
   limitations=["All-network Oct30 liabilities cannot be inferred from single XRPL AccountRoot metadata at Dec2",
                "Charter effective Oct26 does not prove trustee legal collateral interest as of Oct30",
                "Future/proposed regulation and customer eligibility remain qualified human review",
                "No signed capsule, finance settlement, SCITT receipt or customer-owned transfer rights"])
 ]
 final=[]
 for raw in caps:
  c=dict(raw)
  c["capsule_id"]=venturi.capsule_id(c)
  if c["capsule_id"]!=sha(fabric.jcs({k:v for k,v in c.items() if k!="capsule_id"})):
   raise ValueError("VENTURI_AND_EVIDENCE_FABRIC_CANONICAL_BYTES_DISAGREE")
  encoded=venturi.canon(c)
  if encoded!=fabric.jcs(c) or len(encoded)>MAX_CAPSULE_BYTES:
   raise ValueError("CAPSULE_JCS_OR_SIZE_VIOLATION")
  if c["measurement_state"] not in ("PARTIAL","UNCHECKABLE") or c["authority_state"]!=AUTHORITY:
   raise ValueError("RESEARCH_CAPSULE_CLAIM_TOO_STRONG")
  final.append(c)
 ids=[c["capsule_id"] for c in final]
 root_hash=venturi.merkle_root(ids)
 return {
  "schema":BATCH_SCHEMA,"title":"RESEARCH_ONLY_UNSIGNED_RWA_REPORT_AND_ACCOUNTROOT_CAPSULES",
  "capsules":final,"capsule_count":len(final),
  "batch_unsigned_rfc6962_merkle_root":root_hash,
  "reference_venturi_sha256":VENTURI_SHA,
  "canonical_fabric_schema":fabric.SCHEMA,
  "receipt":None,"signer":None,"ots":None,"scitt":None,
  "admitted_to_gspc":False,"official_measurement":False,
  "published_signed_index":False,"execution_authority":False,
  "historic_a2a_33_batch_unchanged":True,
  "historic_bft_33_roles_unrelated":True,
  "gspc_34_axes_not_an_asset_score":True,
  "provision_binding":None,
  "provision_binding_omission":"FROZEN_EU_CELEX_417_NOT_JURISDICTIONAL_PROOF_FOR_US_ISSUER",
  "readback_claim":"SOURCE_DATA_AND_METHOD_ONLY_NOT_LEGAL_OWNERSHIP_OR_SETTLEMENT",
  "capsule_source_graph_sha256":root,
  "no_customer_membership_accepted":True
 }

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument("--thread",type=pathlib.Path,required=True)
 p.add_argument("--regulation",type=pathlib.Path,required=True)
 p.add_argument("--attestation",type=pathlib.Path,required=True)
 p.add_argument("--terms",type=pathlib.Path,required=True)
 p.add_argument("--venturi",type=pathlib.Path,required=True)
 p.add_argument("--fabric",type=pathlib.Path,required=True)
 p.add_argument("--out",type=pathlib.Path,required=True)
 args=p.parse_args()
 out=build(json.loads(args.thread.read_text()),json.loads(args.regulation.read_text()),
   json.loads(args.attestation.read_text()),json.loads(args.terms.read_text()),
   load_venturi(args.venturi),load_fabric(args.fabric),pathlib.Path(__file__).read_bytes())
 args.out.write_text(json.dumps(out,sort_keys=True,indent=2)+"\n")
 print(json.dumps({"states":[x["measurement_state"] for x in out["capsules"]],
    "capsule_ids":[x["capsule_id"] for x in out["capsules"]],
    "rfc6962_root_unsigned":out["batch_unsigned_rfc6962_merkle_root"],
    "production_admission":False,"max_capsule_bytes":
       max(len(json.dumps(c,sort_keys=True,separators=(",",":")).encode()) for c in out["capsules"])},
       indent=2))
if __name__=="__main__":main()
