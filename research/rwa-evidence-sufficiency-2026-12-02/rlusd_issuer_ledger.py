#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Actual RLUSD issuer-doc -> live XRPL AccountRoot bounded evidence sidecar.

Three exact public GET pages on Ripple-controlled domains and TWO fixed read-only
account_info RPC POST requests. NO transactions, wallets, on-chain writes, personal
data, payment, issuer authorisation, custody, or legal conclusions. A second RPC
does not prove consensus or independent ownership; source drift never clears law.
"""
from __future__ import annotations
import datetime as dt
import hashlib
import json
import pathlib
import re
import urllib.error
import urllib.request

DOC = "https://docs.ripple.com/products/stablecoin/developer-resources/rlusd-on-the-xrpl"
RESERVES = "https://ripple.com/products/stablecoin/transparency/"
TERMS = "https://ripple.com/legal/stablecoin/"
XRPL_CLUSTER = "https://xrplcluster.com/"
RIPPLE_RPC = "https://s1.ripple.com:51234/"
ISSUER = "rMxCKbEDwqr76QuheSUMdEGf4B9xJ8m5De"
CURRENCY_HEX = "524C555344000000000000000000000000000000"
SCHEMA = "csoai.rwa-rlusd-public-issuer-ledger-observation/0.1"
MAX_BYTES = 900000
SELECTED_ACCOUNT_KEYS = ("Account", "Flags", "Sequence", "OwnerCount", "Domain",
                         "TransferRate", "TickSize", "RegularKey")
UA = "CSOAI-RWA-public-issuer-ledger-qa/0.1"
HEX64 = re.compile(r"^[a-f0-9]{64}$")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def http_get_fixed(url: str):
    if url not in (DOC, RESERVES, TERMS):
        raise ValueError("DISALLOWED_SOURCE")
    request = urllib.request.Request(url, headers={"User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml"})
    with urllib.request.urlopen(request, timeout=22) as response:
        if response.status != 200 or response.geturl() != url:
            raise ValueError("REDIRECT_OR_HTTP")
        raw = response.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("SOURCE_TOO_LARGE")
    return raw


def classify_issuer_doc(raw: bytes):
    """A source claim is not verified registration or reserve sufficiency."""
    text = raw.decode("utf8", errors="replace")
    account_count = text.count(ISSUER)
    currency_count = text.count(CURRENCY_HEX)
    if account_count < 1 or currency_count < 1:
        return {"state": "HOLD_ISSUER_DETAILS_MISSING_OR_CHANGED",
                "account_address_present": account_count > 0,
                "currency_hex_present": currency_count > 0}
    return {"state": "ISSUER_DOC_ACCOUNT_AND_CURRENCY_OBSERVED",
            "account_address_present": True, "currency_hex_present": True,
            "declared_mainnet_account": ISSUER,
            "declared_currency_hex": CURRENCY_HEX,
            "claim_scope": "OFFICIAL_PUBLISHED_DOCUMENT_TEXT_NOT_AUTHENTICATED_ISSUER_SIGNATURE"}


def account_rpc(url: str, ledger_index):
    """Fixed public JSON-RPC read. No transaction method or arbitrary account."""
    if url not in (XRPL_CLUSTER, RIPPLE_RPC):
        raise ValueError("DISALLOWED_RPC")
    if ledger_index != "validated" and (not isinstance(ledger_index, int)
                                         or isinstance(ledger_index, bool)
                                         or ledger_index <= 0):
        raise ValueError("INVALID_LEDGER_SELECTOR")
    body = json.dumps({"method": "account_info", "params": [{
        "account": ISSUER, "ledger_index": ledger_index, "strict": True
    }]}, sort_keys=True, separators=(",", ":")).encode("ascii")
    request = urllib.request.Request(url, data=body, method="POST",
        headers={"content-type": "application/json",
                 "accept": "application/json", "user-agent": UA})
    with urllib.request.urlopen(request, timeout=22) as response:
        if response.status != 200 or response.geturl() != url:
            raise ValueError("RPC_HTTP_OR_REDIRECT")
        raw = response.read(240000)
    if len(raw) >= 240000:
        raise ValueError("RPC_RESPONSE_TOO_LARGE")
    try:
        parsed = json.loads(raw)
    except (UnicodeError, ValueError):
        raise ValueError("RPC_NON_JSON")
    return raw, parsed


def qualify_rpc(resp, url):
    if not isinstance(resp, dict) or not isinstance(resp.get("result"), dict):
        return {"state": "HOLD_RPC_INVALID"}
    row = resp["result"]
    if row.get("status") != "success" or row.get("validated") is not True:
        return {"state": "HOLD_NOT_VALIDATED_OR_ERROR",
                "provider_error": str(row.get("error") or "")[:90]}
    index = row.get("ledger_index")
    ac = row.get("account_data")
    if (not isinstance(index, int) or isinstance(index, bool) or index <= 0
            or not isinstance(ac, dict) or ac.get("Account") != ISSUER
            or not isinstance(ac.get("Flags"), int)
            or isinstance(ac.get("Flags"), bool)):
        return {"state": "HOLD_ACCOUNT_OR_LEDGER_MISMATCH"}
    ident = {k: ac.get(k) for k in SELECTED_ACCOUNT_KEYS if k in ac}
    h = row.get("ledger_hash")
    if h is not None and (not isinstance(h, str) or not HEX64.fullmatch(h.lower())):
        return {"state": "HOLD_BAD_LEDGER_HASH"}
    return {"state": "VALIDATED_ACCOUNTROOT_OPERATOR_REPORT",
            "source": url, "ledger_index": index,
            "ledger_hash": h.lower() if h else None,
            "account_data_selected": ident, "account_data_sha256":
                sha(json.dumps(ident, sort_keys=True, separators=(",", ":")).encode("ascii")),
            "observation_scope": "ACCOUNTROOT_METADATA_NOT_RLUSD_SUPPLY_OR_LEDGER_CONSENSUS_PROOF"}


def compare_two_operators(a, b):
    if a.get("state") != "VALIDATED_ACCOUNTROOT_OPERATOR_REPORT" or \
            b.get("state") != "VALIDATED_ACCOUNTROOT_OPERATOR_REPORT":
        return {"state": "HOLD_ONE_OR_MORE_RPC_UNQUALIFIED", "legal_title": False}
    if a.get("source") == b.get("source"):
        return {"state": "HOLD_NOT_TWO_DISTINCT_ENDPOINTS", "legal_title": False}
    if a["ledger_index"] != b["ledger_index"]:
        return {"state": "HOLD_LEDGER_HEIGHT_MISMATCH", "legal_title": False}
    if (a.get("ledger_hash") and b.get("ledger_hash")
            and a["ledger_hash"] != b["ledger_hash"]):
        return {"state": "HOLD_LEDGER_HASH_MISMATCH", "legal_title": False}
    if a["account_data_sha256"] != b["account_data_sha256"]:
        return {"state": "HOLD_ACCOUNTROOT_DISAGREEMENT", "legal_title": False}
    return {"state": "TWO_ENDPOINT_ACCOUNTROOT_METADATA_AGREEMENT_ONLY",
            "ledger_index": a["ledger_index"],
            "ledger_hash": a["ledger_hash"] or b["ledger_hash"],
            "source_count": 2, "legal_title": False,
            "independent_consensus_verification": False,
            "issuer_reserves_verified": False,
            "token_issuance_verified": False,
            "cash_settlement_verified": False,
            "institutional_human_decision": False}


def assemble(doc_raw, reserves_raw, terms_raw, account1, account2, obs_at):
    src = {}
    for name, url, content in (("ripple_developer_document", DOC, doc_raw),
        ("ripple_reserve_transparency", RESERVES, reserves_raw),
        ("ripple_rlusd_legal_terms", TERMS, terms_raw)):
        src[name] = {"url": url, "source_sha256": sha(content) if content else None,
            "bytes": len(content) if content else None,
            "read_state": "SOURCE_BYTES_FETCHED" if content else "UNCHECKABLE"}
    declared = classify_issuer_doc(doc_raw or b"")
    a = qualify_rpc(account1, XRPL_CLUSTER)
    b = qualify_rpc(account2, RIPPLE_RPC)
    comparison = compare_two_operators(a, b)
    if declared["state"] != "ISSUER_DOC_ACCOUNT_AND_CURRENCY_OBSERVED":
        state = "HOLD_PUBLISHED_ISSUER_ID_NOT_QUALIFIED"
    elif comparison["state"] != "TWO_ENDPOINT_ACCOUNTROOT_METADATA_AGREEMENT_ONLY":
        state = comparison["state"]
    else:
        state = "OBSERVED_ISSUER_ACCOUNTROOT_WITH_LIMITATIONS"
    return {
        "schema": SCHEMA, "observation_at": obs_at,
        "issuer_product": "Ripple USD (RLUSD)", "network": "XRPL Mainnet",
        "issuer_legal_entity": "REQUIRES_AUTHORISED_DOCUMENT_REVIEW",
        "published_declared_identity": declared,
        "public_sources": src, "rpc_operators": {
            "xrplcluster": a, "ripple_s1": b},
        "two_endpoint_comparison": comparison,
        "observation_state": state,
        "claim_scope": "OFFICIAL_PUBLIC_DOC_MATCH_TO_ACCOUNTROOT_METADATA_ONLY",
        "measured_by_gspc": False, "is_canonical_measurement_capsule": False,
        "signed_statement": None, "scitt_registration": None,
        "scitt_receipt": None, "ots_anchor": None,
        "regulatory_as_of_applicability": "UNASSESSED_REVIEW_REQUIRED",
        "source_content_change_status": "FIRST_OBSERVATION_NO_SIGNED_SUCCESSOR",
        "reserve_claim": "SOURCE_PAGE_READ_NOT_ACCOUNTANT_REPORT_VERIFIED",
        "rwa_asset_rights": "NOT_DETERMINED",
        "beneficial_ownership": "NOT_DETERMINED",
        "bank_cash_leg_or_redemption": "NOT_OBSERVED",
        "meok_human": {"identity_verified": False,
                       "mandate_verified": False,
                       "qualified_review_record": None},
        "may_transfer": False, "may_settle": False, "may_certify": False,
        "safe_followups": [
            "Pin official product, current reserve report edition and issuer legal terms separately",
            "Get independently checked transaction/currency issue-state if relevant, not just AccountRoot",
            "Join issuer-reported reserve month to exact as-of and policy, never current wallet balance",
            "Require qualified rights/settlement/legal reviewer and independent effect receipt",
            "Apply original Venturi/SCITT profile only after source and owner review"],
    }



def compare_revisions(prior, later):
    """Compare *captured evidence* not legal effect, then emit bounded review candidates.

    Source HTML changes may be publication formatting; ledger Sequence movement
    is merely an account metadata change. A correction is not automatically
    published and neither version becomes an approved issuer/legal claim.
    """
    if not isinstance(prior, dict) or not isinstance(later, dict) or \
       prior.get("schema") != SCHEMA or later.get("schema") != SCHEMA or \
       prior.get("network") != later.get("network") or \
       prior.get("issuer_product") != later.get("issuer_product"):
        return {"state":"HOLD_INCOMPARABLE_OBSERVATIONS", "correction_published":False}
    try:
        a=dt.datetime.fromisoformat(prior["observation_at"].replace("Z","+00:00"))
        b=dt.datetime.fromisoformat(later["observation_at"].replace("Z","+00:00"))
        if a.tzinfo is None or b.tzinfo is None or b<a:
            return {"state":"HOLD_NONMONOTONIC_OBSERVATION", "correction_published":False}
    except (ValueError, TypeError, KeyError):
        return {"state":"HOLD_INVALID_OBSERVATION_TIME", "correction_published":False}
    changes=[]
    monitoring=[]
    for name in ("ripple_developer_document","ripple_reserve_transparency","ripple_rlusd_legal_terms"):
        old=prior.get("public_sources",{}).get(name,{})
        new=later.get("public_sources",{}).get(name,{})
        if old.get("source_sha256") != new.get("source_sha256") or \
           old.get("read_state") != new.get("read_state"):
            changes.append({"kind":"PUBLIC_SOURCE_BYTES_OR_ACCESS_CHANGED", "source":name,
              "interpretation":"METHOD_AND_MATERIALITY_TRIAGE_NOT_AUTOMATIC_LEGAL_CHANGE"})
    pa=prior.get("rpc_operators",{}).get("xrplcluster",{})
    pb=later.get("rpc_operators",{}).get("xrplcluster",{})
    for key in ("Flags","Domain","TransferRate","RegularKey"):
        if pa.get("account_data_selected",{}).get(key)!=pb.get("account_data_selected",{}).get(key):
            changes.append({"kind":"XRPL_ACCOUNT_CONTROL_METADATA_CHANGE", "field":key,
              "interpretation":"REQUIRE_SCOPE_AND_AUTHORITY_REVIEW_NOT_AUTO_ASSET_CLEARANCE"})
    for key in ("Sequence","OwnerCount"):
        if pa.get("account_data_selected",{}).get(key)!=pb.get("account_data_selected",{}).get(key):
            monitoring.append({"kind":"ACCOUNT_ACTIVITY_METADATA_UPDATE", "field":key,
              "interpretation":"ACTIVITY_OBSERVED_NO_USER_REVIEW_UNLESS_POLICY_TRIGGER"})
    oldi=prior.get("two_endpoint_comparison",{}).get("ledger_index")
    newi=later.get("two_endpoint_comparison",{}).get("ledger_index")
    if oldi != newi:
        monitoring.append({"kind":"PINNED_LEDGER_INDEX_ADVANCED", "from":oldi,"to":newi,
          "interpretation":"ROUTINE_VALIDATED_LEDGER_PROGRESS_NOT_A_TRANSFER_EVENT"})
    state=("REVIEW_SOURCE_OR_CONTROL_CHANGE_CANDIDATE" if changes else
           "MONITOR_ROUTINE_LEDGER_PROGRESS_NO_REVIEW" if monitoring else
           "SAME_SCOPED_OBSERVATION")
    return {"state":state, "review_candidates":changes,"routine_monitoring":monitoring,
      "automatic_human_review_request":False,
      "legal_change_established":False,"reserve_sufficiency_established":False,
      "correction_published":False,"meok_human_approval":False,
      "current_provenance":"TWO_PUBLIC_RPC_ENDPOINTS_NOT_INDEPENDENT_CONSENSUS_PROOF"}


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--out", type=pathlib.Path)
    parser.add_argument("--baseline", type=pathlib.Path, help="Prior local result for source and account metadata diff")
    args = parser.parse_args()
    if not args.live:
        parser.error("Use --live for bounded, fixed-path public readback")
    captures = {}
    for name, url in (("doc", DOC), ("reserves", RESERVES), ("terms", TERMS)):
        try:
            captures[name] = http_get_fixed(url)
        except Exception:
            captures[name] = None
    a_raw, a_response = account_rpc(XRPL_CLUSTER, "validated")
    a_qual = qualify_rpc(a_response, XRPL_CLUSTER)
    if a_qual.get("state") != "VALIDATED_ACCOUNTROOT_OPERATOR_REPORT":
        b_response = {"result": {"status": "error", "error":"first_operator_unqualified"}}
    else:
        _, b_response = account_rpc(RIPPLE_RPC, a_qual["ledger_index"])
    out = assemble(captures["doc"], captures["reserves"], captures["terms"],
        a_response, b_response, dt.datetime.now(dt.timezone.utc).isoformat())
    if args.baseline:
        prior=json.loads(args.baseline.read_text(encoding="utf8"))
        out["frozen_to_fluid_comparison"]=compare_revisions(prior,out)
    if args.out:
        args.out.write_text(json.dumps(out, sort_keys=True, indent=2) + "\n",encoding="utf8")
    print(json.dumps({"observation_state":out["observation_state"],
        "identity":out["published_declared_identity"]["state"],
        "comparison":out["two_endpoint_comparison"]["state"],
        "ledger_index":out["two_endpoint_comparison"].get("ledger_index"),
        "source_states":{k:v["read_state"] for k,v in out["public_sources"].items()},
        "new_signed_capsule":False,"real_settlement":False,
        "report":str(args.out) if args.out else None},indent=2))

if __name__ == "__main__":
    main()
