#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Real source-bound RLUSD reserve and AccountRoot temporal scope comparison.

This does NOT verify the accountant's cryptographic signature, underlying bank
accounts, full on-chain multi-network supply, financial settlement, user rights
or applicability of law. The reserve table is an explicit VISUALLY TRANSCRIBED
source fixture, checked arithmetically against its issuer-hosted PDF hash.
"""
from __future__ import annotations
import argparse
import datetime as dt
import hashlib
import json
import pathlib
import re
import urllib.request
from decimal import Decimal

SCOPE_SCHEMA="csoai.rlusd-reserve-report-source-scope/0.1"
REPORT_SCHEMA="csoai.rwa-reserve-asset-temporal-join/0.1"
OBS_SCHEMA="csoai.rwa-rlusd-public-issuer-ledger-observation/0.1"
CURRENCY="USD"
INT_RE=re.compile(r"^(0|[1-9][0-9]*)$")
SHA_RE=re.compile(r"^[a-f0-9]{64}$")
ASSET_FIELDS=("us_treasury_bills","government_money_market_funds","cash_usd_deposits")
URL="https://cdn.sanity.io/files/ior4a5y3/production/cde668014d46ea16250f8eda81d4785b87f31105.pdf/RLUSD_Attestation_Report_-_October_2026%20Final.pdf"
SHA256="68f1d59b65a2c3d93e6bcf8c1c5c3731451d3854d25588f09384be7bd6d9fcc3"
MAX_BYTES=1000000

def sha(x:bytes)->str:return hashlib.sha256(x).hexdigest()

def fetch_official_pdf(url=URL):
    if url != URL:raise ValueError("UNAPPROVED_ORIGINAL_REPORT_URL")
    req=urllib.request.Request(URL,headers={"User-Agent":"CSOAI-RLUSD-issuer-hosted-PDF-digest-verifier/0.1"})
    with urllib.request.urlopen(req,timeout=25) as resp:
        if resp.status!=200 or resp.geturl()!=URL or not resp.headers.get("content-type","").lower().startswith("application/pdf"):
            raise ValueError("PDF_SOURCE_HTTP_OR_REDIRECT_UNQUALIFIED")
        raw=resp.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES or not raw.startswith(b"%PDF"):raise ValueError("NOT_SMALL_PDF")
    if sha(raw)!=SHA256:raise ValueError("ISSUER_HOSTED_PDF_DIGEST_CHANGED_HOLD")
    return {"url":URL,"sha256":sha(raw),"bytes":len(raw),"state":"PINNED_PUBLISHER_PDF_BYTES_REPRODUCED_ONLY"}

def number(s):
    if not isinstance(s,str) or not INT_RE.fullmatch(s):raise ValueError("NON_CANONICAL_INTEGER")
    return int(s)

def qualify_period(period):
    if not isinstance(period,dict) or set(period)!={"date","unit_total","reserve_usd","assets","frozen_units_included"}:
        raise ValueError("PERIOD_SHAPE_CHANGED")
    day=dt.date.fromisoformat(period["date"])
    if set(period["assets"])!=set(ASSET_FIELDS):
        raise ValueError("RESERVE_CLASSES_CHANGED")
    reserve=number(period["reserve_usd"])
    units=number(period["unit_total"])
    frozen=number(period["frozen_units_included"])
    assets={name:number(period["assets"][name]) for name in ASSET_FIELDS}
    if sum(assets.values())!=reserve:raise ValueError("RESERVE_TABLE_SUM_DISAGREES")
    if frozen>units:raise ValueError("FROZEN_UNITS_EXCEED_LIABILITY")
    if units==0:raise ValueError("ZERO_OUTSTANDING_UNIT_DENOMINATOR")
    return {
      "as_of":day.isoformat(),"source_observed_issuer_report":True,
      "reported_reserve_usd":str(reserve),
      "reported_outstanding_units_approved_networks":str(units),
      "reserve_composition_usd":{k:str(v) for k,v in assets.items()},
      "frozen_units_already_in_total":str(frozen),
      "calculated_surplus_usd":str(reserve-units),
      "calculated_coverage_percent":str((Decimal(reserve)/Decimal(units)*Decimal(100)).quantize(Decimal("0.0001"))),
      "accountant_report_independently_authenticated_by_this_experiment":False,
      "full_multi_chain_supply_queried_by_this_experiment":False,
    }

def assess_sources(manifest):
    if not isinstance(manifest,dict) or manifest.get("schema")!=SCOPE_SCHEMA:
        raise ValueError("SCOPE_SCHEMA_INVALID")
    if manifest.get("url")!=URL or manifest.get("sha256")!=SHA256 or manifest.get("bytes")!=662780:
        raise ValueError("UNPINNED_ORIGINAL_REPORT")
    if manifest.get("network_scope")!="AGGREGATE_APPROVED_CHAINS_NOT_SINGLE_XRPL":
        raise ValueError("FALSE_AGGREGATE_SCOPE")
    if manifest.get("token_identity")!="RLUSD":
        raise ValueError("WRONG_ASSET_ID")
    if manifest.get("authenticated_accountant_digital_signature")!="NOT_INDEPENDENTLY_VERIFIED":
        raise ValueError("SIGNATURE_AUTHENTICATION_OVERCLAIM")
    if manifest.get("transcription_provenance",{}).get("composition_numbers")!="PAGE_6_VISUAL_INSPECTION_AND_MANUAL_TRANSCRIPTION":
        raise ValueError("VISUAL_TABLE_PROVENANCE_OVERCLAIM")
    issue=dt.date.fromisoformat(manifest["issued_date"])
    if manifest.get("source_report_period")!="2026-10" or issue!=dt.date(2026,11,23):
        raise ValueError("ISSUED_DATE_OR_PERIOD_CHANGED")
    rows=manifest.get("report_dates")
    if not isinstance(rows,list) or len(rows)!=2 or [x.get("date") for x in rows]!=["2026-10-13","2026-10-30"]:
        raise ValueError("REPORT_DATES_CHANGED")
    periods=[qualify_period(p) for p in rows]
    for p in periods:
        if dt.date.fromisoformat(p["as_of"])>issue:raise ValueError("REPORT_ISSUED_BEFORE_ASOF")
    if periods[1]["reported_outstanding_units_approved_networks"]!="2431297558":
        raise ValueError("OCT30_VERIFIED_LIABILITIES_CHANGED")
    if periods[1]["reported_reserve_usd"]!="2563810766":
        raise ValueError("OCT30_VERIFIED_RESERVE_CHANGED")
    return periods

def join(report,rlusd,observed_at="2026-12-02T04:30:00+00:00",pdf_readback=None):
    periods=assess_sources(report)
    if not isinstance(rlusd,dict) or rlusd.get("schema")!=OBS_SCHEMA:
        raise ValueError("OBSERVATION_SCHEMA_CHANGED")
    if rlusd.get("issuer_product")!="Ripple USD (RLUSD)" or rlusd.get("network")!="XRPL Mainnet":
        raise ValueError("OBSERVED_ASSET_OR_NETWORK_MISMATCH")
    if rlusd.get("observation_state")!="OBSERVED_ISSUER_ACCOUNTROOT_WITH_LIMITATIONS" or rlusd.get("may_transfer") is not False:
        raise ValueError("SOURCE_OR_AUTHORITY_UNQUALIFIED")
    capture=dt.datetime.fromisoformat(rlusd["observation_at"].replace("Z","+00:00"))
    at=dt.datetime.fromisoformat(observed_at.replace("Z","+00:00"))
    if capture.tzinfo is None or at.tzinfo is None or at < capture:
        raise ValueError("TIME_NOT_ORDERED")
    if not isinstance(rlusd.get("two_endpoint_comparison"),dict) or rlusd["two_endpoint_comparison"].get("state")!="TWO_ENDPOINT_ACCOUNTROOT_METADATA_AGREEMENT_ONLY":
        raise ValueError("NO_PINNED_TWO_SOURCE_OBSERVATION")
    end_date=dt.date.fromisoformat(periods[1]["as_of"])
    coverage_age=(capture.date()-end_date).days
    if coverage_age<0:raise ValueError("ACCOUNTROOT_PREDATES_REPORT_DATE")
    publication_lag=(dt.date.fromisoformat(report["issued_date"])-end_date).days
    if pdf_readback is not None and (pdf_readback.get("sha256")!=SHA256 or pdf_readback.get("state")!="PINNED_PUBLISHER_PDF_BYTES_REPRODUCED_ONLY"):
        raise ValueError("SOURCE_PDF_READBACK_UNQUALIFIED")
    return {
      "schema":REPORT_SCHEMA,"observed_at":at.isoformat(),
      "issuer_source_report":{
        "pdf_url":URL,"pdf_sha256":SHA256,
        "bytes":report["bytes"],
        "issue_date":report["issued_date"],
        "report_period":"2026-10",
        "assertion_dates":[p["as_of"] for p in periods],
        "network_scope":"AGGREGATE_APPROVED_NETWORKS",
        "pdf_bytes_independently_re_read":pdf_readback is not None,
        "issuer_page_is_not_crypto_signature":True,
      },
      "reported_periods":periods,
      "xrpl_observation":{
        "observed_at":capture.isoformat(),
        "ledger_index":rlusd["two_endpoint_comparison"]["ledger_index"],
        "ledger_hash":rlusd["two_endpoint_comparison"]["ledger_hash"],
        "network":"XRPL_ONLY",
        "observed_data":"ACCOUNTROOT_METADATA_NOT_SUPPLY",
        "two_rpc_operators_agree":True,
        "independent_consensus_proof":False,
      },
      "temporal_join":{
        "as_of_age_days_at_accountroot_capture":coverage_age,
        "report_issuance_lag_days":publication_lag,
        "scope_equivalent":False,
        "dates_coincident":False,
        "liability_vs_xrpl_accountroot_reconciled":False,
        "reason":"MULTI_NETWORK_ISSUER_REPORT_VS_SINGLE_NETWORK_ACCOUNTROOT_METADATA_AT_DIFFERENT_TIME",
        "state":"HOLD_SCOPE_AND_TIME_NOT_COMPARABLE",
      },
      "gspc":{
        "candidate_axes":["provenance-controls","reserve-attestation","custody-disclosure","regulatory-framework",
                          "interop-conformance","continuity","measurer-integrity","claim-maintenance","effect-binding"],
        "new_measurement_or_capsule":False,
      },
      "authority":{
        "gspc_board_admitted":False,
        "actual_bank_reserves_verified_from_underlying_records":False,
        "actual_institutional_human_authenticated":False,
        "regulatory_applicability_reviewed":False,
        "legal_beneficial_ownership_proved":False,
        "actual_redemption_or_settlement":False,
        "signed_report_as_csoai":False,
        "scitt_receipt_issued":False,
      },
      "limits":[
        "Report values are from an issuer-hosted accountant opinion and visually transcribed table, not independent accountant signature validation.",
        "The report spans all approved networks and contains frozen units in outstanding; this XRPL AccountRoot observation is not multi-network supply.",
        "The later dashboard values cannot be added to or aligned with this report unless their exact dates, scopes and sources are separately qualified.",
        "A reported reserve surplus as of Oct 30 is not current reserve sufficiency, legal entitlement or a redemption promise to an arbitrary address.",
      ],
    }

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--scope",type=pathlib.Path,required=True)
    p.add_argument("--rlusd",type=pathlib.Path,required=True)
    p.add_argument("--out",type=pathlib.Path,required=True)
    p.add_argument("--fetch-pdf",action="store_true")
    a=p.parse_args()
    manifest=json.loads(a.scope.read_text())
    observation=json.loads(a.rlusd.read_text())
    pdf=fetch_official_pdf() if a.fetch_pdf else None
    result=join(manifest,observation,observed_at="2026-12-02T04:40:00+00:00",pdf_readback=pdf)
    a.out.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(json.dumps({"state":result["temporal_join"]["state"],
     "reserve_asof":result["reported_periods"][-1]["as_of"],
     "coverage_percent":result["reported_periods"][-1]["calculated_coverage_percent"],
     "source_age_days":result["temporal_join"]["as_of_age_days_at_accountroot_capture"],
     "reported_across_networks":True,
     "pdf_hash_repeated":result["issuer_source_report"]["pdf_bytes_independently_re_read"],
     "reconciled":False},indent=2))

if __name__=="__main__":main()
