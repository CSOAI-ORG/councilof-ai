#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Source-qualified FINOS CDM 7.0.0 *candidate fieldmap* for Council RWA.

Not a valid CDM object, FINOS WG accepted schema extension, participant trade,
TokenisedAsset type, DTI, settlement, issuer title or any security transaction.
The CDM source files' exact hashes are pinned; actual business models remain
the domain of FINOS/CDM maintainers and receiving financial institutions.
"""
from __future__ import annotations
import argparse,hashlib,json,pathlib,urllib.request

SCHEMA="csoai.rwa-finos-cdm7-external-evidence-fieldmap/0.1"
REV="217bc3f5bbd8e7f6c889c442e9685c51cb32d83b"
ROOT="https://raw.githubusercontent.com/finos/common-domain-model/"+REV+"/"
FILES={
 "asset_model":("rosetta-source/src/main/rosetta/base-staticdata-asset-common-type.rosetta","083dbd053d759318a8fe5861c456304238e2240a8aa210247ae6ae18930860ca"),
 "event_model":("rosetta-source/src/main/rosetta/event-common-type.rosetta","f3139f23990e9a34497c3fbb6c2ac418b6c695a619d94eaa7fc17e66082c6d8c"),
 "token_working_group":("docs/CDM-Tokenized-Assets-WG.md","1bef66c97fd1d3deee33a4c819d68fa29ba5bbc7110f965e2d8f9995b8c81dd8"),
 "cdm_2026_roadmap":("ROADMAP26.md","f1e4d802687a6efca155ca74257922027d37511e94976245c96a92dd823c133c"),
}
GRAPH_ROOT="d9085520eb383f6ef6b1fd0fb923cf91e399f825eb6dea1eadf0c1b800361555"
UNSIGNED_ROOT="1b9c775b00ad34d9d76d3bc7d5ec5c0d7e54db18529e5552a4c3c614d1bc3c0e"

def sha(b):return hashlib.sha256(b).hexdigest()

def read_sources():
 out=[]
 for id,(path,expected) in FILES.items():
  url=ROOT+path
  req=urllib.request.Request(url,headers={"User-Agent":"CSOAI-CDM7-versioned-research/0.1"})
  with urllib.request.urlopen(req,timeout=18) as response:
   if response.status!=200 or response.geturl()!=url:
    raise ValueError("FINOS_SOURCE_HTTP_OR_REDIRECT")
   raw=response.read(120001)
  if len(raw)>120000 or sha(raw)!=expected:
   raise ValueError("FINOS_SOURCE_REVISION_DRIFT_HOLD:"+id)
  s=raw.decode("utf8","strict")
  if id=="asset_model" and ("choice Asset:" not in s or
      "DigitalAsset" not in s or "excludes the digital representation of other Assets" not in s):
   raise ValueError("CDM7_ASSET_SEMANTICS_MISSING")
  if id=="event_model" and "type TradeState:" not in s:
   raise ValueError("CDM7_TRADESTATE_MISSING")
  if id=="token_working_group" and "new attributes to the current Asset and Settlement structures" not in s:
   raise ValueError("CDM7_WORKING_GROUP_SCOPE_DRIFT")
  if id=="cdm_2026_roadmap" and ("DTI schema for tokenised assets and ledgers" not in s or "TokenisedAsset type" not in s):
   raise ValueError("CDM7_TOKEN_ROADMAP_DRIFT")
  out.append({"id":id,"source_url":url,"source_sha256":expected,
              "provenance":"ORIGINAL_FINOS_SOURCE_AT_IMMUTABLE_COMMIT",
              "rights":"SOURCE_REFERENCE_ONLY_NOT_COPIED_IN_SIDEcar"})
 return out

def build(graph,batch,role):
 if graph.get("thread",{}).get("graph_plain_jcs_sha256_not_merkle")!=GRAPH_ROOT:
  raise ValueError("WRONG_EVIDENCE_GRAPH")
 if [x.get("state") for x in graph.get("events",[])] != ["PARTIAL","PARTIAL","UNCHECKABLE"]:
  raise ValueError("EVIDENCE_EVENT_SCOPE_OVERCLAIM")
 if (batch.get("batch_unsigned_rfc6962_merkle_root")!=UNSIGNED_ROOT or
     batch.get("signer") is not None or batch.get("scitt") is not None or
     batch.get("admitted_to_gspc") is not False):
  raise ValueError("SIGNED_OR_OFFICIAL_CAPSULE_FALSE_CLAIM")
 if role.get("outcome")!="ROLE_TIMELINE_QUALIFIED_SOURCES_BUT_HOLDER_RIGHTS_NOT_ESTABLISHED":
  raise ValueError("LEGAL_ENTITLEMENT_FALSE_CLAIM")
 if role.get("HIM_review_candidate",{}).get("mandate_verified") is not False:
  raise ValueError("FALSE_HUMAN_AUTHORITY")
 ids=[e["event_id"] for e in graph["events"]]
 return {
  "schema":SCHEMA,
  "kind":"CANDIDATE_EXTERNAL_SIDECAR_NOT_VALID_CDM_INSTANCE",
  "cdm_model_version":"7.0.0",
  "cdm_source_commit":REV,
  "source_manifests":[
   {"id":id,"source_url":ROOT+f,"source_sha256":digest}
   for id,(f,digest) in FILES.items()
  ],
  "finos_tokenised_assets_wg":"WORKING_GROUP_MAPPING_NOT_ACCEPTED_SCHEMA_EXTENSION",
  "tokenised_asset_type":"ROADMAP_ITEM_NO_IMPLEMENTED_TYPE_CLAIM",
  "digital_token_identifier":"NOT_OBSERVED_OR_VALIDATED",
  "asset_choice_semantics":{
   "current_rosetta":"choice Asset: Cash | Commodity | DigitalAsset | Instrument",
   "important_limit":"CDM DigitalAsset excludes digitised representations of other Assets",
   "rlusd_classification":"UNDETERMINED_UNTIL_CDM7_MODEL_OWNER_AND_ISSUER_PRODUCT_REVIEW",
   "no_false_native_digital_asset_assignment":True,
  },
  "evidence_sidecar_links":{
   "issuer_ledger_event_id":ids[0],"issuer_reserve_report_event_id":ids[1],
   "cross_network_temporal_held_event_id":ids[2],
   "canonical_evidence_thread_sha256":GRAPH_ROOT,
   "unsigned_venturi_rfc6962_root":UNSIGNED_ROOT,
   "capsule_ids":[x["capsule_id"] for x in batch["capsules"]],
   "this_is_not_a_cdm_business_event":True,
  },
  "proposed_business_terms":{
   "issuer_as_published":role["issuer_terms"]["stated_issuer"],
   "collateral_trustee_as_published":role["issuer_terms"]["stated_collateral_trustee"],
   "direct_redemption_conditions":"INDIVIDUAL_CUSTOMER_AGREEMENT_AND_ELIGIBILITY_NOT_VERIFIED",
   "network_id":"XRPL_MAINNET_FOR_OBSERVED_ACCOUNTROOT_ONLY",
   "underlying_legal_asset_identity":"NOT_VERIFIED_BY_THIS_STUDY",
   "trade_state":None,"business_event":None,
   "settlement_event":None,"cash_leg":None,"asset_transfer_event":None,
   "control_register_reference":None,
   "relevant_regulatory_applicability":"QUALIFIED_HUMAN_REVIEW_REQUIRED",
  },
  "deliverable_gates":{
   "valid_cdm7_schema_validation":False,
   "accepted_finos_working_group_contribution":False,
   "verified_dti":False,
   "authenticated_issuer_contract":False,
   "qualified_legal_title":False,
   "money_settlement_observed":False,
   "institution_human_authenticated":False,
   "scitt_ts_receipt_issued":False,
   "gspc_measurement_officially_admitted":False,
  },
  "no_external_submission_or_sales_contact":True,
  "scope_limit":"The source items are pinned as FINOS evidence of development and the *candidate* semantic relationship; the Council has not built, validated or submitted an actual CDM object."
 }

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument("--root",type=pathlib.Path,default=pathlib.Path(__file__).resolve().parent)
 p.add_argument("--live-source-check",action="store_true")
 p.add_argument("--out",type=pathlib.Path,required=True)
 a=p.parse_args()
 root=a.root
 data=build(*[
  json.loads((root/f).read_text())
  for f in ("rwa-rlusd-evidence-thread.json","rwa-venturi-capsule-research.json","rlusd-role-timeline.json")
 ])
 if a.live_source_check:
  data["actual_finos_source_recheck"]=read_sources()
 a.out.write_text(json.dumps(data,sort_keys=True,indent=2)+"\n")
 print(json.dumps({"schema":data["schema"],"finos_version":data["cdm_model_version"],
    "source_files":len(data["source_manifests"]),
    "actual_type_conformance":False,
    "legal_and_settlement_authority":False,
    "live_sources_rechecked":a.live_source_check},indent=2))
if __name__=="__main__":main()
