#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Issuer-published RLUSD terms: source-bound role and conditions extraction.

Not a legal opinion, signed agreement, proof the user is a Customer, custody
record, reserve property interest determination, or issuer endorsement.
The official 2026 page differs from an old indexed 2024 snapshot; no legally
meaningful amendment may be auto-declared without authentic historic editions.
"""
import argparse,datetime as dt,hashlib,html,json,pathlib,re,urllib.request
from html.parser import HTMLParser

URL="https://ripple.com/legal/stablecoin/"
SCHEMA="csoai.rlusd-user-terms-role-source/0.1"
CAP=350000
MARKERS={
  "issuer_name":"Ripple Custody & Trust Co.",
  "collateral_trustee":"Ripple National Trust Bank",
  "secured_claimant_role":"collateral trustee and secured party for the benefit of all RLUSD holders",
  "redemption_requires_customer":"to purchase RLUSD from or redeem RLUSD with Ripple, you must be a Customer",
  "customer_agreement":"RLUSD Customer Agreement",
  "no_direct_reserve_withdrawal":"does not convey any right to withdraw any assets held in the Reserve",
  "conditional_transferred_redemption":"so long as the holder of such RLUSD is eligible to, and does, become a Customer",
  "conflicts_disclosed":"potential conflicts of interest",
}
DATE_MARKER="Last updated: November 16, 2026"

def sha(b):return hashlib.sha256(b).hexdigest()

class TextOnly(HTMLParser):
 def __init__(self):
  super().__init__();self.stack=[];self.parts=[]
 def handle_starttag(self,tag,attrs):
  self.stack.append(tag.lower())
 def handle_endtag(self,tag):
  tag=tag.lower()
  for i in range(len(self.stack)-1,-1,-1):
   if self.stack[i]==tag:
    del self.stack[i:];break
 def handle_data(self,data):
  if not any(tag in ("script","style","noscript","svg") for tag in self.stack):
   self.parts.append(data)

def parsed_text(raw):
 if not isinstance(raw,bytes) or len(raw)>CAP:raise ValueError("SOURCE_TOO_LARGE_OR_BAD_TYPE")
 p=TextOnly();p.feed(raw.decode("utf8","replace"))
 return re.sub(r"\s+"," ",html.unescape(" ".join(p.parts))).strip()

def inspect_terms(raw,observed_at="2026-12-02T04:48:00+00:00"):
 text=parsed_text(raw)
 observations={key:(phrase.lower() in text.lower()) for key,phrase in MARKERS.items()}
 date_match=DATE_MARKER.lower() in text.lower()
 selected_provenance={
  "last_updated_marker":DATE_MARKER if date_match else None,
  "matched_markers":sorted(x for x,v in observations.items() if v),
 }
 fingerprint=sha(json.dumps(selected_provenance,sort_keys=True,separators=(",",":")).encode())
 state="SOURCE_CLAUSES_OBSERVED_WITH_LIMITATIONS" if all(observations.values()) and date_match else \
       "HOLD_PUBLISHER_LEGAL_CLAUSES_CHANGED_OR_MISSING"
 return {
  "schema":SCHEMA,"observed_at":observed_at,"url":URL,
  "source_sha256":sha(raw),"source_bytes":len(raw),
  "source_published_last_updated":"2026-11-16" if date_match else None,
  "provenance":"ISSUER_PUBLISHED_UNAUTHENTICATED_HTML_SOURCE",
  "source_state":state,
  "selected_marker_checks":observations,
  "selected_marker_digest_not_full_contract_digest":fingerprint,
  "issuer_role_as_described":"Ripple Custody & Trust Co.",
  "collateral_trustee_as_described":"Ripple National Trust Bank",
  "beneficiary_class_as_described":"RLUSD holders (as specified in applicable terms)",
  "direct_redemption":"CUSTOMER_AGREEMENT_AND_CUSTOMER_ELIGIBILITY_REQUIRED_IF_MARKERS_OBSERVED",
  "reserve_withdrawal_claim":"NO_DIRECT_RIGHT_TO_WITHDRAW_RESERVE_ASSETS_IN_PUBLISHED_TERMS",
  "customer_identity_authenticated":False,
  "lawful_redemption_order_executed":False,
  "legal_rights_adjudicated":False,
  "trustee_interest_validity_independently_proved":False,
  "current_issuer_operating_licence_verified_by_this_read":False,
  "actual_bank_reserve_register_produced":False,
  "commercial_or_standards_partnership":False,
  "meok_human_mandate_verified":False,
  "verified_historical_document_comparison":False,
  "claim_limits":[
   "The terms date/role/eligibility markers are the issuer's public wording, not an independently signed legal opinion.",
   "Customer identity and the separate RLUSD Customer Agreement were not obtained in this source-only study.",
   "A described collateral security interest does not prove the particular holder's enforceable or timely payout.",
   "The selected markers do not cover all legal terms, future amendments, jurisdictional exceptions or conflicts.",
   "The full HTML source may drift due page software; matching selected markers do not prove the legal terms are unchanged.",
  ]
 }

def fetch():
 req=urllib.request.Request(URL,headers={"User-Agent":"CSOAI-publisher-terms-public-source-monitor/0.1"})
 with urllib.request.urlopen(req,timeout=20) as r:
  if r.status!=200 or r.geturl()!=URL:raise ValueError("BAD_HTTP_OR_REDIRECT")
  b=r.read(CAP+1)
 if len(b)>CAP:raise ValueError("SOURCE_TOO_LARGE")
 return b

def compare(prior,current):
 if prior.get("schema")!=SCHEMA or current.get("schema")!=SCHEMA or prior.get("url")!=current.get("url"):
  raise ValueError("NOT_COMPARABLE_PUBLISHER_TERMS")
 semantic_diff=prior.get("selected_marker_digest_not_full_contract_digest")!=current.get("selected_marker_digest_not_full_contract_digest")
 raw_diff=prior.get("source_sha256")!=current.get("source_sha256")
 return {
  "schema":"csoai.rlusd-terms-typed-change-candidate/0.1",
  "raw_source_changed":raw_diff,
  "selected_markers_changed":semantic_diff,
  "state":("HOLD_SELECTED_CLAUSE_CHANGE_HUMAN_REVIEW" if semantic_diff else
           "BYTE_DRIFT_SELECTED_MARKERS_SAME_REVIEW_OTHER_CLAUSES" if raw_diff else
           "IDENTICAL_SOURCE_BYTES"),
  "current_legal_effect_determined":False,
  "actual_amendment_comparison_completed":False,
  "real_person_or_reviewer_authenticated":False,
  "correction_published":False
 }

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument("--live",action="store_true")
 p.add_argument("--out",type=pathlib.Path,required=True)
 p.add_argument("--compare-with",type=pathlib.Path)
 args=p.parse_args()
 if not args.live:p.error("Use --live to GET only the fixed official issuer page")
 b=fetch()
 r=inspect_terms(b,dt.datetime.now(dt.timezone.utc).isoformat())
 if args.compare_with:
  prior=json.loads(args.compare_with.read_text())
  r["comparison_to_prior"]=compare(prior,r)
 args.out.write_text(json.dumps(r,sort_keys=True,indent=2)+"\n",encoding="utf8")
 print(json.dumps({"status":r["source_state"],"last_updated":r["source_published_last_updated"],
                   "selected_marker_count":sum(r["selected_marker_checks"].values()),
                   "raw_sha":r["source_sha256"],"selected_marker_sha":r["selected_marker_digest_not_full_contract_digest"],
                   "changes":r.get("comparison_to_prior",{})},indent=2))

if __name__=="__main__":main()
