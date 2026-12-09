#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Unpaid, fixed-path health/readiness probe for existing CSOAI RWA delivery.

Only GET of existing public endpoints; no X-PAYMENT, no signatures, no wallets,
no customer/participant data. A 402 challenge is NOT a paid order. Serves no API.
"""
import argparse
import datetime as dt
import hashlib
import json
import pathlib
import urllib.error
import urllib.request

BASE = "https://councilof.ai"
ROUTES = {
    "rwa_preview": "/api/rwa/evidence?preview=1&asset=RLUSD",
    "rwa_unpaid": "/api/rwa/evidence?asset=RLUSD",
    "gspc_board": "/api/gspc",
    "scitt_root_statement": "/interop/scitt-root-signed-statement.json",
}
MAX = 500000
SCHEMA = "csoai.rwa-public-product-readiness/0.1"

def sha(b): return hashlib.sha256(b).hexdigest()

def get_public(path):
    # No arbitrary outbound URL, token, body or transaction parameter accepted.
    if path not in ROUTES.values(): raise ValueError("NOT_A_FIXED_PUBLIC_ROUTE")
    req = urllib.request.Request(BASE + path, headers={
        "Accept":"application/json",
        "User-Agent":"CSOAI-unpaid-RWA-source-health/0.1",
    }, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=18) as r:
            raw = r.read(MAX + 1)
            code = r.status
            headers = dict(r.headers.items())
    except urllib.error.HTTPError as e:
        raw = e.read(MAX + 1)
        code = e.code
        headers = dict(e.headers.items())
    if len(raw) > MAX: raise ValueError("SOURCE_RESPONSE_TOO_LARGE")
    try: body = json.loads(raw)
    except (UnicodeError, json.JSONDecodeError): raise ValueError("SOURCE_NON_JSON")
    if not isinstance(body, dict): raise ValueError("SOURCE_NON_OBJECT")
    return (code, body, {k.lower():v for k,v in headers.items()}, sha(raw), len(raw))

def assess(values):
    errors = []
    def chk(ok,code):
        if not ok: errors.append(code)
    if set(values) != set(ROUTES):
        return {"schema":SCHEMA,"state":"RELEASE_BLOCKED","issues":["INCOMPLETE_ENDPOINT_READ"],"paid_service_verified":False}
    p_status,p,p_headers,p_sha,p_bytes = values["rwa_preview"]
    u_status,u,u_headers,u_sha,u_bytes = values["rwa_unpaid"]
    b_status,b,b_headers,b_sha,b_bytes = values["gspc_board"]
    s_status,s,s_headers,s_sha,s_bytes = values["scitt_root_statement"]
    chk(p_status==200,"PREVIEW_NOT_200")
    chk(p.get("schema")=="csoai.rwa-evidence/0.1" and p.get("kind")=="preview","PREVIEW_UNQUALIFIED")
    chk(p.get("card",{}).get("preview") is True,"NOT_AN_UNSIGNED_PREVIEW")
    chk(p.get("card",{}).get("signature") in (None,),"PREVIEW_ALREADY_SIGNED")
    regulatory=p.get("regulatory_context",{})
    chk(regulatory.get("global_coverage")=="UNESTABLISHED","FALSE_GLOBAL_REGULATION_COVERAGE")
    chk(regulatory.get("scope")=="EU_FROZEN_V1","WRONG_REGULATORY_COVERAGE_SCOPE")
    chk(regulatory.get("scoped_provisions")==417,"REGULATORY_SET_CHANGED_REVIEW")
    chk(u_status==402,"UNPAID_DOOR_NOT_402")
    chk("payment-required" in u_headers,"PAYMENT_CHALLENGE_HEADER_MISSING")
    chk(u.get("x402Version")==2,"X402_PROTOCOL_UNEXPECTED")
    chk(isinstance(u.get("accepts"),list) and len(u.get("accepts"))>=1,"NO_ACCEPTS_DECLARED")
    chk(b_status==200 and b.get("schema")=="csoai.gspc-axes/0.5","BOARD_UNAVAILABLE")
    chk(len(b.get("axes",[]))==34 and b.get("totals",{}).get("axes")==34,"BOARD_AXES_UNQUALIFIED")
    chk(s_status==200,"SCITT_SIDECAR_UNAVAILABLE")
    chk(s.get("signature") is None and s.get("registration") is None and s.get("receipt") is None,
        "SCITT_RECEIPT_OVERCLAIM")
    return {
        "schema":SCHEMA,
        "state":"RELEASE_BLOCKED" if errors else "PUBLIC_RWA_PREVIEW_AND_CHALLENGE_READABLE_ONLY",
        "issues":errors,
        "regulatory_scope":"EU_FROZEN_V1_NOT_GLOBAL_LEGAL_APPLICABILITY",
        "provisions_in_readable_regulatory_context":regulatory.get("scoped_provisions"),
        "gspc_axes_public":b.get("totals",{}).get("axes"),
        "no_council_scitt_registration":s.get("registration") is None,
        "http":{k:v[0] for k,v in values.items()},
        "raw_sha256":{k:v[3] for k,v in values.items()},
        "bytes":{k:v[4] for k,v in values.items()},
        "unpaid_only":True,
        "paid_service_verified":False,
        "settled_payment":False,
        "delivered_paid_artifact":False,
        "recipient_accepted_delivery":False,
        "asset_ownership_or_settlement_verified":False,
        "legal_applicability_established":False,
        "institutional_human_approval":False,
        "note":"HTTP 402 offers are not transactions; preview is not signed delivery or compliance.",
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--out",type=pathlib.Path)
    args=parser.parse_args()
    if not args.live: parser.error("Add --live to read four fixed public paths")
    raw={}
    for key,path in ROUTES.items():
        try: raw[key]=get_public(path)
        except Exception as e:
            print(json.dumps({"schema":SCHEMA,"state":"RELEASE_BLOCKED",
                              "endpoint":key,"error":type(e).__name__}))
            raise SystemExit(2)
    result=assess(raw)
    result["observed_at"]=dt.datetime.now(dt.timezone.utc).isoformat()
    if args.out:
        args.out.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n",encoding="utf8")
    print(json.dumps(result,indent=2))
    if result["issues"]: raise SystemExit(2)

if __name__=="__main__":main()
