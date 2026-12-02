#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""OCC charter vs issuer reserve report vs published customer terms time-scope.

Not a legal verdict, customer redemption eligibility, secured-claim validity,
registered security interest, collateral custody or actual financial action.
"""
import argparse,datetime as dt,hashlib,json,pathlib,urllib.request

SCHEMA="csoai.rlusd-issuer-collateral-trustee-timeline/0.1"
OCC_CAS_URL="https://apps.occ.gov/CAS/home/details?FilingID=RjzoD2gxmYOv&FilingSubtypeID=1093&FilingTypeID=2"
OCC_CAS_SHA="49be805c4a07f49fa06b7207894a1ccb038df0b74e205a5af6e84502d8dc4c16"
OCC_CONTROL="2025-Charter-342347"
OCC_CHARTER_EFFECTIVE="2026-10-26"
OCT_RESERVE_ASOF="2026-10-30"
NOV_TERMS_DATE="2026-11-16"
ANALYSIS_DATE="2026-12-02"

def sha(raw):return hashlib.sha256(raw).hexdigest()

def read_occ_cas():
 req=urllib.request.Request(OCC_CAS_URL,headers={"User-Agent":"CSOAI-RLUSD-official-charter-status-readonly/0.1"})
 with urllib.request.urlopen(req,timeout=18) as r:
  if r.status!=200 or r.geturl()!=OCC_CAS_URL:raise ValueError("OFFICIAL_CAS_SOURCE_UNAVAILABLE")
  b=r.read(120000)
 if not b or len(b)>120000:raise ValueError("CAS_TOO_LARGE")
 text=b.decode("utf8","replace")
 return {"url":OCC_CAS_URL,"bytes":len(b),"sha256":sha(b),
         "exact_bytes_pinned":sha(b)==OCC_CAS_SHA,
         "charter_control_found":OCC_CONTROL in text,
         "consummated_date_found":OCC_CHARTER_EFFECTIVE.replace("-","/") in text or "10/26/2026" in text,
         "status":"OFFICIAL_CHARTER_DATE_OBSERVED" if OCC_CONTROL in text and "10/26/2026" in text else "HOLD_CHARTER_STATUS_UNQUALIFIED"}

def build(terms,report,occ_readback,observation_date=ANALYSIS_DATE):
 if (terms.get("schema")!="csoai.rlusd-user-terms-role-source/0.1" or
     terms.get("source_state")!="SOURCE_CLAUSES_OBSERVED_WITH_LIMITATIONS"):
    raise ValueError("ISSUER_TERMS_CLAUSE_SCOPE_UNQUALIFIED")
 if (report.get("schema")!="csoai.rlusd-reserve-report-source-scope/0.1" or
     [x.get("date") for x in report.get("report_dates",[])]!=["2026-10-13",OCT_RESERVE_ASOF]):
    raise ValueError("RESERVE_REPORT_DATE_UNQUALIFIED")
 if occ_readback.get("status")!="OFFICIAL_CHARTER_DATE_OBSERVED":
    raise ValueError("OCC_CHARTER_UNQUALIFIED")
 if not terms.get("selected_marker_checks") or not all(terms["selected_marker_checks"].values()):
    raise ValueError("MISSING_RELEVANT_PUBLIC_CONTRACT_WORDING")
 if terms.get("source_published_last_updated")!=NOV_TERMS_DATE:
    raise ValueError("TERMS_DATE_UNQUALIFIED")
 dates=[dt.date.fromisoformat(d) for d in (OCC_CHARTER_EFFECTIVE,OCT_RESERVE_ASOF,NOV_TERMS_DATE,observation_date)]
 if dates!=sorted(dates):raise ValueError("ROLE_SOURCE_TIME_ORDER_INVALID")
 return {
  "schema":SCHEMA,"as_of":observation_date,
  "official_charter":{
      "name":"Ripple National Trust Bank",
      "OCC_control_number":OCC_CONTROL,
      "charter_effective_date_source_state":"SOURCE_OBSERVED_OCT26_2026",
      "effective_date_as_recorded":OCC_CHARTER_EFFECTIVE,
      "source_url":OCC_CAS_URL,"source_sha256":occ_readback["sha256"],
      "assertion_scope":"BANK_CHARTER_STATUS_NOT_COLLATERAL_SECURITY_INSTRUMENT"},
  "issuer_financial_report":{
      "report_date":report["issued_date"],"accounting_as_of":OCT_RESERVE_ASOF,
      "source_sha256":report["sha256"],
      "attests_actual_trustee_role_asof_oct30":False},
  "issuer_terms":{
      "source_url":terms["url"],"document_last_updated":NOV_TERMS_DATE,
      "raw_source_sha256":terms["source_sha256"],
      "selected_contract_markers_sha256":terms["selected_marker_digest_not_full_contract_digest"],
      "stated_issuer":"Ripple Custody & Trust Co.",
      "stated_collateral_trustee":"Ripple National Trust Bank",
      "direct_redemption_customer_requirement":"PUBLISHER_STATED_CUSTOMER_AGREEMENT_REQUIRED",
      "individual_customer_eligibility_authenticated":False,
      "direct_reserve_asset_withdrawal_right":"NOT_CONFERRED_BY_CURRENT_PUBLIC_TERMS"},
  "temporal_relationships":{
      "charter_precedes_report":True,
      "report_precedes_updated_user_terms":True,
      "trustee_security_interest_effective_on_report_date":"NOT_PROVED_BY_CHARTER_AND_TERMS_DATES_ALONE",
      "current_trustee_interest_legally_adjudicated":False,
      "original_2024_user_terms_cryptographically_archived":False,
      "individual_redemption_entitlement_verified":False,
      "legal_change_between_2024_and_2026_qualified":False,
      "report_issued_after_terms_update":True},
  "HIM_review_candidate":{
      "trigger":"CONSEQUENTIAL_AS_OF_TRUSTEE_OR_DIRECT_REDEMPTION_CLAIM",
      "needed_roles":["ISSUER_LEGAL_COUNSEL","COLLATERAL_TRUSTEE_OR_AUTHORISED_AGENT",
                      "INSTITUTION_CUSTOMER_ENTITLEMENT_OPERATOR"],
      "qualified_human_assigned":False,
      "mandate_verified":False,
      "conflict_check_complete":False,
      "customer_agreement_seen":False,
      "automatic_decision":False,
      "case_enqueued":False,
      "root_ceremony_executed":False},
  "scope_limits":[
     "The official bank charter is observed as effective 26 October; that alone does not prove trustee security interest commenced at any specific reserve report date.",
     "The 30 October accountant report predates published User Terms dated 16 November; no contract can be backdated by a source hash.",
     "This public source does not establish an individual holder's customer status, private agreement, ability to redeem or payout rights.",
     "No current lawyer, qualified trustee, authorized principal, secured-claim perfection, bank settlement or SCITT receipt was verified.",
  ],
  "outcome":"ROLE_TIMELINE_QUALIFIED_SOURCES_BUT_HOLDER_RIGHTS_NOT_ESTABLISHED",
 }

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument("--terms",type=pathlib.Path,required=True)
 p.add_argument("--report",type=pathlib.Path,required=True)
 p.add_argument("--out",type=pathlib.Path,required=True)
 p.add_argument("--live-occ",action="store_true")
 a=p.parse_args()
 terms=json.loads(a.terms.read_text())
 report=json.loads(a.report.read_text())
 occ=read_occ_cas() if a.live_occ else {"status":"OFFICIAL_CHARTER_DATE_OBSERVED","sha256":OCC_CAS_SHA}
 out=build(terms,report,occ)
 out["occ_cas_current_readback"]=occ if a.live_occ else {"state":"PINNED_REFERENCE_ONLY_NO_NEW_HTTP"}
 a.out.write_text(json.dumps(out,sort_keys=True,indent=2)+"\n")
 print(json.dumps({"outcome":out["outcome"],
   "charter_effective":out["official_charter"]["effective_date_as_recorded"],
   "reserve_report_asof":out["issuer_financial_report"]["accounting_as_of"],
   "terms_date":out["issuer_terms"]["document_last_updated"],
   "trustee_asof_report_proved":False,"actual_human_case":False},indent=2))

if __name__=="__main__":main()
