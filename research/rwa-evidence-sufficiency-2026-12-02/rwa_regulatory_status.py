#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Point-in-time RWA regulatory source STATUS and reachability, not legal advice.

Neither source age nor publication status proves the rule applies to RLUSD, a
bank, an asset transfer, an insurer or a customer. Proposed law never becomes
effective merely from a PDF citation. URL/hash records are intentionally scoped
and closed; no global-corpus completeness inferred.
"""
import argparse
import datetime as dt
import hashlib
import json
import pathlib
import re
import urllib.error
import urllib.request

SCHEMA="csoai.rwa-regulatory-temporal-source-register/0.1"
REPORT_SCHEMA="csoai.rwa-regulatory-status-asof/0.1"
DATE="2026-12-02"
HEX=re.compile(r"^[0-9a-f]{64}$")
RULES={
"nydfs-usd-stablecoin-guidance-2022":("US-NY","ISSUED_AGENCY_GUIDANCE"),
"nydfs-part-202-proposal-2026":("US-NY","PROPOSED_RULE"),
"occ-final-genius-2026":("US-FEDERAL","PUBLISHED_FINAL_RULE_FUTURE_EFFECTIVE"),
"fca-crypto-regime-2027":("UK","OFFICIAL_PUBLISHED_FUTURE_REGULATORY_REGIME")
}
MAX_BYTES=2_000_000

def sha(raw):return hashlib.sha256(raw).hexdigest()

def _date(value):
    return dt.date.fromisoformat(value)

def validate_source_status(manifest,as_of=DATE):
    if not isinstance(manifest,dict) or manifest.get("schema")!=SCHEMA:
        raise ValueError("MANIFEST_SCHEMA_INVALID")
    if as_of!=DATE:raise ValueError("ADDITIONAL_ASOF_REQUIRES_VERSION_REVIEW")
    rows=manifest.get("sources")
    if not isinstance(rows,list) or len(rows)!=4:
        raise ValueError("FOUR_SCOPED_SOURCES_REQUIRED")
    ids=[v.get("id") for v in rows if isinstance(v,dict)]
    if set(ids)!=set(RULES) or len(ids)!=4:
        raise ValueError("SOURCE_SCOPE_OR_DUPLICATE")
    out=[]
    for row in rows:
        id=row["id"]
        if (row.get("jurisdiction"),row.get("source_type"))!=RULES[id]:
            raise ValueError("WRONG_JURISDICTION_OR_STATUS")
        if row.get("applicability") not in (
            "HUMAN_SCOPE_REVIEW_REQUIRED","ENTITY_ACTIVITY_HUMAN_SCOPE_REVIEW_REQUIRED",
            "ACTIVITY_JURISDICTION_HUMAN_REVIEW_REQUIRED"):
            raise ValueError("FALSE_APPLICABILITY_CONCLUSION")
        if not isinstance(row.get("source_url"),str) or not row["source_url"].startswith("https://"):
            raise ValueError("SOURCE_NOT_HTTPS")
        if row.get("raw_sha256") is not None and not HEX.fullmatch(row["raw_sha256"]):
            raise ValueError("INVALID_SOURCE_DIGEST")
        if row.get("publication_date") and _date(row["publication_date"])>_date(as_of):
            raise ValueError("FUTURE_PUBLICATION_IMPOSSIBLE")
        e=row.get("reported_effective_date")
        if e is not None and not isinstance(e,str):raise ValueError("INVALID_EFFECTIVE_DATE")
        if id=="nydfs-part-202-proposal-2026":
            if row.get("raw_sha256") is not None or row.get("seen_http_status")!=403:
                raise ValueError("PROPOSAL_NOT_INDEPENDENTLY_FETCHED")
            if row.get("active_at_observation")!="UNQUALIFIED_PROPOSAL_MUST_NOT_BE_TREATED_AS_ENACTED":
                raise ValueError("PROPOSAL_MISREPRESENTED_AS_LAW")
            state="UNAVAILABLE_PROPOSAL_NOT_A_CURRENT_RULE"
        elif id=="nydfs-usd-stablecoin-guidance-2022":
            if (row.get("reported_effective_date") is not None or
                row.get("active_at_observation")!="NOT_INDEPENDENTLY_DETERMINED"):
                raise ValueError("2022_GUIDANCE_CURRENTNESS_UNQUALIFIED")
            state="ISSUED_GUIDANCE_CURRENT_APPLICABILITY_NEEDS_LEGAL_REVIEW"
        else:
            if (not e or _date(e)<=_date(as_of) or
                row.get("active_at_observation")!="NOT_YET_EFFECTIVE_AS_OF_2026_12_02"):
                raise ValueError("FUTURE_RULE_CLAIM_UNQUALIFIED")
            state="PUBLISHED_FUTURE_EFFECTIVE_NOT_CURRENT"
        if row.get("seen_http_status")==200 and (not HEX.fullmatch(row.get("raw_sha256") or "") or not row.get("bytes")):
            raise ValueError("READABLE_SOURCE_DIGEST_MISSING")
        out.append({"id":id,"jurisdiction":row["jurisdiction"],
                    "source_type":row["source_type"],
                    "publication_date":row.get("publication_date"),
                    "reported_effective_date":e,
                    "captured_http_status":row.get("seen_http_status"),
                    "source_sha256":row.get("raw_sha256"),
                    "state":state,"legal_applicability":"HUMAN_REVIEW_REQUIRED"})
    if manifest.get("publication_status_is_not_legal_applicability") is not True:
        raise ValueError("INVALID_REGULATORY_BOUNDARY")
    return {"schema":REPORT_SCHEMA,"as_of":as_of,"source_count":4,
            "source_rows":out,"covered_jurisdictions":sorted(set(x["jurisdiction"] for x in out)),
            "all_global_regulation_covered":False,
            "individual_issuer_applicability_established":False,
            "legal_compliance_issued":False,
            "nydfs_proposal_source_qualified":False,
            "owner_review_required":True,
            "no_automatic_corrections":True}

def check_online_snapshot(manifest):
    rows=manifest["sources"]
    output=[]
    for r in rows:
        url=r["source_url"]
        req=urllib.request.Request(url,headers={"User-Agent":"CSOAI-RWA-official-status-source-readonly/0.1"})
        try:
            with urllib.request.urlopen(req,timeout=18) as response:
                if response.geturl()!=url or response.status!=200:raise ValueError("REDIRECT_OR_STATUS")
                raw=response.read(MAX_BYTES+1)
            if len(raw)>MAX_BYTES:raise ValueError("TOO_LARGE")
            digest=sha(raw)
            state="PINNED_SOURCE_BYTES_EQUAL" if digest==r.get("raw_sha256") else "SOURCE_DRIFT_REVIEW_REQUIRED"
            output.append({"id":r["id"],"http_status":200,"state":state,
                           "observed_sha256":digest,"bytes":len(raw)})
        except urllib.error.HTTPError as ex:
            output.append({"id":r["id"],"http_status":ex.code,
                           "state":"UNCHECKABLE_OFFICIAL_SOURCE_RESPONSE"})
        except Exception as ex:
            output.append({"id":r["id"],"state":"UNCHECKABLE_SOURCE",
                           "error_type":type(ex).__name__})
    return {"schema":"csoai.rwa-regulatory-source-readback/0.1","as_of":DATE,
            "sources":output,"global_compliance_established":False,
            "qualified_source_count":sum(x["state"]=="PINNED_SOURCE_BYTES_EQUAL" for x in output),
            "final_rule_applicability":"NOT_DETERMINED"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest",type=pathlib.Path,required=True)
    p.add_argument("--out",type=pathlib.Path,required=True)
    p.add_argument("--live",action="store_true")
    a=p.parse_args()
    m=json.loads(a.manifest.read_text())
    r=validate_source_status(m)
    if a.live:r["live_http_capture"]=check_online_snapshot(m)
    a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+"\n")
    print(json.dumps({"scope":"US-NY, US-Federal, UK; no legal applicability",
      "status":[(x["id"],x["state"]) for x in r["source_rows"]],
      "live_readiness":r.get("live_http_capture",{}).get("qualified_source_count")},
      indent=2))

if __name__=="__main__":main()
