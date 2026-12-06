#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Project a READ-ONLY RLUSD observation into the existing Council Evidence Spine.

Reuses source-pinned packages/evidence-fabric/event.py. Does not redefine
csoai.evidence-event/0.1, invent measurement, sign, anchor, register with SCITT,
authorise a payment/transfer, or write a GSPC board. A PARTIAL event is all
that the bounded public document/AccountRoot research justifies.
"""
import argparse
import hashlib
import importlib.util
import json
import pathlib

from rlusd_issuer_ledger import ISSUER, DOC, CURRENCY_HEX, SCHEMA as INPUT_SCHEMA

FABRIC_SHA256 = "144c6a36d462e21283ab9b34a6469bb32c75021da56133813d5a848412270533"
SCHEMA = "csoai.evidence-event/0.1"

def sha(b): return hashlib.sha256(b).hexdigest()

def load_fabric(path):
    path=pathlib.Path(path)
    raw=path.read_bytes()
    if sha(raw)!=FABRIC_SHA256:
        raise ValueError("PINNED_COUNCIL_EVIDENCE_FABRIC_SOURCE_CHANGED")
    spec=importlib.util.spec_from_file_location("csoai_existing_evidence_event",str(path))
    if spec is None or spec.loader is None: raise ValueError("FABRIC_IMPORT_FAILED")
    module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    if module.SCHEMA!=SCHEMA or module.jcs.__name__!="jcs":
        raise ValueError("EXISTING_FABRIC_API_CHANGED")
    return module

def build_event(report,report_bytes,fabric,method_bytes):
    if not isinstance(report,dict) or report.get("schema")!=INPUT_SCHEMA:
        raise ValueError("SOURCE_REPORT_SCHEMA_INVALID")
    pub=report.get("published_declared_identity",{})
    comp=report.get("two_endpoint_comparison",{})
    if (pub.get("state")!="ISSUER_DOC_ACCOUNT_AND_CURRENCY_OBSERVED" or
        pub.get("declared_mainnet_account")!=ISSUER or
        pub.get("declared_currency_hex")!=CURRENCY_HEX):
        raise ValueError("OFFICIAL_SOURCE_ACCOUNT_IDENTITY_UNQUALIFIED")
    if (comp.get("state")!="TWO_ENDPOINT_ACCOUNTROOT_METADATA_AGREEMENT_ONLY" or
        report.get("observation_state")!="OBSERVED_ISSUER_ACCOUNTROOT_WITH_LIMITATIONS" or
        comp.get("source_count")!=2 or comp.get("independent_consensus_verification") is not False):
        raise ValueError("TWO_SOURCE_ACCOUNT_OBSERVATION_UNQUALIFIED")
    if (report.get("may_transfer") is not False or
        report.get("may_settle") is not False or
        report.get("may_certify") is not False or
        report.get("scitt_receipt") is not None or
        report.get("signed_statement") is not None or
        report.get("is_canonical_measurement_capsule") is not False):
        raise ValueError("SOURCE_REPORT_INVALID_AUTHORITY_SCOPE")
    if report.get("meok_human",{}).get("mandate_verified") is not False:
        raise ValueError("HUMAN_MANDATE_NOT_BOUND")
    doc=report.get("public_sources",{}).get("ripple_developer_document",{})
    if doc.get("url")!=DOC or not isinstance(doc.get("source_sha256"),str):
        raise ValueError("SOURCE_PAGE_NOT_PINNED")
    c=report.get("rpc_operators",{})
    a=c.get("xrplcluster",{})
    b=c.get("ripple_s1",{})
    if (a.get("ledger_index")!=b.get("ledger_index") or
        a.get("ledger_hash")!=b.get("ledger_hash") or
        a.get("account_data_sha256")!=b.get("account_data_sha256")):
        raise ValueError("RPC_ACCOUNTROOT_MISMATCH")
    method_sha256=sha(method_bytes)
    ev=fabric.build(
      subject={"kind":"web_page","locator":DOC,"declared_by":"Ripple official developer documentation"},
      claim={
        "text":"The publisher's documented RLUSD XRPL issuer account matches the selected AccountRoot metadata returned by two public RPC endpoints at a pinned validated ledger index.",
        "source_url":DOC,"source_sha256":doc["source_sha256"],"read_at":report["observation_at"]
      },
      method={"id":"csoai.rwa-rlusd-issuer-accountroot/0.1","version":"0.1",
              "holder":"csoai","code_sha256":method_sha256},
      declared={"network":"XRPL Mainnet","issuer_account":ISSUER,"currency_hex":CURRENCY_HEX,
                "issuer_statement_cryptographically_signed":False},
      observed={
        "operator_count":2,"ledger_index":comp["ledger_index"],
        "ledger_hash":comp["ledger_hash"],
        "selected_account_data_sha256":a["account_data_sha256"],
        "rpc_read_state":comp["state"],"research_report_sha256":sha(report_bytes),
        "actual_token_supply":"UNMEASURED",
        "beneficial_ownership":"UNMEASURED",
        "cash_settlement":"UNMEASURED",
        "independent_issuer_signed_statement":"NOT_OBTAINED",
      },
      state="PARTIAL",value=None,
      negative_control={"id":None,"expected":None,"got":"NOT_RUN"},
      limits=[
        "AccountRoot metadata from two RPC endpoints is not independent consensus verification or token supply evidence.",
        "The issuer page, reserve page and legal terms have different factual and temporal scopes.",
        "The exact accountant report and controlling register were not independently examined in this experiment.",
        "Legal title, eligibility, applicable law, reserve backing and redemption settlement require separately authorised sources and review.",
        "No SCITT Transparency Service registration, COSE Receipt, OTS proof, human approval or action effect exists for this event.",
        "This research event is an unsigned PARTIAL observation, not a canonical measurement capsule, GSPC board score or accepted institutional evidence.",
      ],
      supersedes=None,maintenance=None
    )
    if fabric.validate(ev):
        raise ValueError("EXISTING_CANONICAL_EVIDENCE_VALIDATION_REJECTED")
    if ev["state"]!="PARTIAL" or ev["value"] is not None or ev["signature"] is not None:
        raise ValueError("EVENT_ROLE_UNSAFE")
    if not ev["event_id"].startswith("sha256:"):
        raise ValueError("EVENT_ID_NOT_CANONICAL")
    return ev

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report",type=pathlib.Path,required=True)
    parser.add_argument("--method",type=pathlib.Path,
                        default=pathlib.Path(__file__).with_name("rlusd_issuer_ledger.py"))
    parser.add_argument("--fabric",type=pathlib.Path,required=True)
    parser.add_argument("--out",type=pathlib.Path,required=True)
    parser.add_argument("--jsonl-out",type=pathlib.Path,help="Optional one-event JSONL for the existing Council validator")
    args=parser.parse_args()
    raw=args.report.read_bytes()
    report=json.loads(raw)
    module=load_fabric(args.fabric)
    result=build_event(report,raw,module,args.method.read_bytes())
    args.out.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n",encoding="utf8")
    if args.jsonl_out:
        args.jsonl_out.write_text(json.dumps(result,sort_keys=True,separators=(",",":"))+"\n",encoding="utf8")
    print(json.dumps({
      "event_id":result["event_id"],"state":result["state"],
      "source_schema":report["schema"],"spine_schema":result["schema"],
      "negative_control":result["negative_control"]["got"],
      "unsigned":result["signature"] is None,
      "no_execution_authority":True,
      "report_file":str(args.out)},indent=2))

if __name__=="__main__": main()
