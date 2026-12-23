#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""A read-only RWA evidence-sufficiency SIDE-CAR, not an asset, certificate,
regulatory opinion, financial settlement record, canonical measurement capsule,
SCITT signed statement or SCITT Transparency Service receipt.

It replays four public Council source objects at one immutable Git revision,
applies a typed trust/authority separation, and exposes exact missing-data
reasons for BUIDL, historic RWA figures and COBOL parity. No keys, signers,
transactions, writes to Council or external source other than GET.

Python 3.9+ stdlib only.  Run: python rwa_profile.py --live --out report.json
"""
import argparse
import copy
import datetime as dt
import hashlib
import json
import pathlib
import re
import urllib.request
from decimal import Decimal, InvalidOperation

SCHEMA = "csoai.rwa-evidence-sufficiency-sidecar/0.1"
SOURCE_MANIFEST_SCHEMA = "csoai.rwa-source-readiness/0.1"
FIXED_GIT_REV = "a85ec1b00948a20729d829c662a78632403668e0"
MAX_BYTES = 200000
SOURCE_PATHS = {
    "rwa_reconciliation": "public/interop/rwa-reconciliation-2026-09/reconciliation.json",
    "buidl_reader": "public/interop/cross-ledger-buidl-2026-09-25.json",
    "cobol_parity": "public/interop/cobol-bridge-iso20022-parity-evidence-v1.json",
    "gspc_axes": "council-os/axis-specialists/registry.json",
}
SOURCE_HASHES = {
    "rwa_reconciliation": "f1338dc22715314943765acbe4dd0b518197e103829e9d0658115096b357b864",
    "buidl_reader": "cf280c0b6c99359e86767c0f646a287835b33ee6c34bc2a46164c2c23034db56",
    "cobol_parity": "4e0bf8296a2f35e6d2e78116e24e3332944f5389151b51fe9cee99e1803ff739",
    "gspc_axes": "fc915e79716acf0fb5df638838e0bfcb47114920d0f0cdf5b6a7784257dbb8bc",
}
SOURCE_SCHEMAS = {
    "rwa_reconciliation": "csoai.rwa-reconciliation-table/0.1",
    "buidl_reader": "csoai.cross-ledger-supply/0.2",
    "cobol_parity": "csoai.cobol-bridge-iso20022-parity-evidence/1.0",
    "gspc_axes": "csoai.axis-specialist-registry/1.0",
}
RWA_AXES = (
    "provenance-controls", "reserve-attestation", "custody-disclosure",
    "regulatory-framework", "interop-conformance", "continuity",
    "claim-maintenance", "effect-binding", "measurer-integrity",
)
HEX64 = re.compile(r"^[0-9a-f]{64}$")
DECIMAL = re.compile(r"^(0|[1-9][0-9]*)(?:\.[0-9]+)?$")
ALLOWED_METRICS = {
    "xrpl_distributed_usd", "xrpl_represented_usd", "jmwh_represented_usd",
    "benji_asset_usd", "fobxx_fund_usd", "platform_usd",
}
STATUS = {"OBSERVED", "STALE", "UNMEASURED", "UNCHECKABLE"}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def json_bytes(obj):
    """A reproducible reporting encoding; NOT RFC8785/JCS or signing input."""
    return json.dumps(obj, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode("utf8")


def utc_now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def read_public_sources(rev=FIXED_GIT_REV, fetch=None):
    """Only four exact.githubusercontent.com addresses; no URL/user override."""
    if rev != FIXED_GIT_REV:
        raise ValueError("UNAPPROVED_REVISION")
    if fetch is None:
        def fetch(url):
            req = urllib.request.Request(url, headers={
                "User-Agent": "CSOAI-RWA-academic-independent-replay/0.1",
                "Accept": "application/json",
            })
            with urllib.request.urlopen(req, timeout=20) as res:
                if res.geturl() != url or res.status != 200:
                    raise ValueError("REDIRECT_OR_HTTP_UNQUALIFIED")
                return res.read(MAX_BYTES + 1)
    values = {}
    manifest = {}
    prefix = "https://raw.githubusercontent.com/CSOAI-ORG/councilof-ai/" + rev + "/"
    for name, path in SOURCE_PATHS.items():
        url = prefix + path
        raw = fetch(url)
        if not isinstance(raw, bytes) or len(raw) > MAX_BYTES:
            raise ValueError("SOURCE_MISSING_OR_TOO_LARGE:" + name)
        if sha(raw) != SOURCE_HASHES[name]:
            raise ValueError("SOURCE_DIGEST_DRIFT_HOLD:" + name)
        try:
            obj = json.loads(raw)
        except (UnicodeError, json.JSONDecodeError):
            raise ValueError("SOURCE_NOT_JSON:" + name)
        if not isinstance(obj, dict) or obj.get("schema") != SOURCE_SCHEMAS[name]:
            raise ValueError("SOURCE_SCHEMA_CHANGED_HOLD:" + name)
        values[name] = obj
        manifest[name] = {
            "url": url, "raw_sha256": sha(raw), "bytes": len(raw),
            "publisher": "CSOAI public repository readback",
            "source_role": "PUBLISHER_OR_DERIVED_SECONDARY_RECORD_NOT_INDEPENDENT_ISSUER_AUTHORITY",
            "snapshot_commit": rev,
            "source_date": obj.get("as_of", obj.get("generated_on", obj.get("generated_at"))),
        }
    return values, manifest


def validate_financial_sources(values):
    if set(values) != set(SOURCE_PATHS):
        raise ValueError("SOURCE_FAMILY_INCOMPLETE")
    for name, obj in values.items():
        if not isinstance(obj, dict) or obj.get("schema") != SOURCE_SCHEMAS[name]:
            raise ValueError("SOURCE_SCHEMA_INVALID:" + name)
    raw_rows = values["rwa_reconciliation"].get("rows")
    if not isinstance(raw_rows, list) or not raw_rows:
        raise ValueError("RWA_METRICS_MISSING")
    metrics = [x.get("metric") for x in raw_rows if isinstance(x, dict)]
    if set(metrics) != ALLOWED_METRICS or len(metrics) != len(ALLOWED_METRICS):
        raise ValueError("RWA_METRIC_SCOPE_DRIFT")
    if any(x.get("state") not in STATUS for x in raw_rows):
        raise ValueError("RWA_STATUS_UNQUALIFIED")
    buidl = values["buidl_reader"]
    if buidl.get("asset_key") != "buidl":
        raise ValueError("ASSET_ID_MISMATCH")
    if buidl.get("reconciliation_state") != "UNRECONCILED_WITH_TRANSFER_AGENT":
        raise ValueError("BUIDL_RECONCILIATION_CHANGED_REVIEW_REQUIRED")
    if buidl.get("issuer_list_evidence", {}).get("state") != "ISSUER_LIST_UNAVAILABLE":
        raise ValueError("ISSUER_IDENTITY_SOURCE_CHANGED_REVIEW_REQUIRED")
    if len(buidl.get("per_ledger", [])) != 0:
        raise ValueError("BUIDL_LEDGER_READER_SOURCE_CHANGED")
    parity = values["cobol_parity"]
    p = parity.get("sample_3kb_parity_capsule", {}).get("decimal_parity", {})
    if parity.get("summary", {}).get("n_valid") != 36 or not p.get("parity_holds"):
        raise ValueError("COBOL_SAMPLE_SCOPE_CHANGED")
    if p.get("currency") != "EUR" or p.get("expected_scale") != 2:
        raise ValueError("COBOL_MONEY_SCOPE_CHANGED")
    axes = values["gspc_axes"].get("specialists")
    if not isinstance(axes, list) or len(axes) != 34:
        raise ValueError("GSPC_ROSTER_CHANGED")
    known = [a.get("axis") for a in axes]
    if len(set(known)) != 34 or not set(RWA_AXES).issubset(known):
        raise ValueError("APPLICABLE_GSPC_AXIS_NOT_AVAILABLE")
    return True


def classify_amount(amount_str, iso_amount_str, currency, iso_currency, scale):
    """Only a mathematical parity observation. No bank settlement semantics."""
    if not all(isinstance(s, str) and DECIMAL.fullmatch(s) for s in (amount_str, iso_amount_str)):
        return "HOLD_NONCANONICAL_DECIMAL"
    if currency != iso_currency:
        return "HOLD_CURRENCY_MISMATCH"
    try:
        a, b = Decimal(amount_str), Decimal(iso_amount_str)
    except InvalidOperation:
        return "HOLD_INVALID_AMOUNT"
    if not isinstance(scale, int) or isinstance(scale, bool) or scale < 0 or scale > 18:
        return "HOLD_INVALID_SCALE"
    unit = Decimal(1).scaleb(-scale)
    if a.quantize(unit) != a or b.quantize(unit) != b:
        return "HOLD_DECIMAL_SCALE"
    if a != b:
        return "HOLD_AMOUNT_DISAGREEMENT"
    return "VALUE_PARITY_ONLY_NO_SETTLEMENT"


def figure_states(rows):
    """No cross-metric sum, no stale number promoted to a current price."""
    result = []
    for item in rows:
        state, metric = item["state"], item["metric"]
        result.append({
            "metric": metric,
            "source_state": state,
            "historical_value": None if state in ("STALE", "UNMEASURED", "UNCHECKABLE") else
                str(item["current_figure"]),
            "source_as_of": item.get("as_of"),
            "effective_current_value": None,
            "may_sum_with_other_metric": False,
            "claim_grade": "HISTORICAL_OBSERVATION_NOT_CURRENT_ASSET_OR_VALUE",
        })
    return result


def evaluate_claim(candidate, source_states):
    """Return a distinct review gate, never permit transfer/repo execution."""
    if not isinstance(candidate, dict):
        return {"state": "REJECT_BAD_SUBMISSION", "may_transfer": False}
    if set(candidate) != {
        "asset_key", "token_identity", "controlling_register", "cash_leg",
        "legal_rights", "regulatory_scope", "human_mandate",
        "effect_receipt", "scitt_receipt", "simulation_state",
    }:
        return {"state": "REJECT_BAD_SUBMISSION", "may_transfer": False}
    if candidate["asset_key"] != "buidl":
        return {"state": "HOLD_WRONG_ASSET", "may_transfer": False}
    if candidate["simulation_state"] not in ("REAL_PROPOSED", "SIMULATED"):
        return {"state": "HOLD_UNKNOWN_REALITY_STATE", "may_transfer": False}
    if candidate["simulation_state"] == "SIMULATED":
        return {"state": "HOLD_SIMULATION_NOT_SETTLEMENT", "may_transfer": False}
    if (source_states["issuer_addresses"] != "UNKNOWN" or
        source_states["controlling_register_match"] != "NOT_OBSERVED"):
        return {"state": "HOLD_SOURCE_STATE_CHANGED_RECHECK", "may_transfer": False}
    if candidate["token_identity"] is not None and not isinstance(candidate["token_identity"], str):
        return {"state": "REJECT_TOKEN_ID_FORMAT", "may_transfer": False}
    # Client strings are UNTRUSTED. Even if every field claims success we have
    # no issuer key, transfer-agent register, real financial settlement or
    # authenticated principal verification in this read-only study.
    missing = [
        "ISSUER_ATTESTED_DEPLOYMENT_IDENTITY",
        "AUTHORITATIVE_REGISTER_TO_LEDGER_RECONCILIATION",
        "BANK_OR_CASH_LEG_SETTLEMENT_EVIDENCE",
        "LEGAL_RIGHTS_AND_REPO_ELIGIBILITY_REVIEW",
        "AS_OF_JURISDICTION_AND_PROVISION_APPLICABILITY",
        "INSTITUTION_VERIFIED_PRINCIPAL_AND_MANDATE",
        "INDEPENDENT_EXECUTED_EFFECT",
    ]
    if candidate["scitt_receipt"] is not None:
        missing.append("SCITT_TRANSPARENCY_RECEIPT_NOT_INDEPENDENTLY_VERIFIED")
    return {
        "state": "HOLD_INSTITUTIONAL_EVIDENCE_INCOMPLETE",
        "may_transfer": False,
        "may_reuse_collateral": False,
        "review_reasons": missing,
        "human_review_case": "CANDIDATE_ONLY_NOT_SUBMITTED",
    }


def candidate_event():
    return {
        "asset_key": "buidl",
        "token_identity": None,
        "controlling_register": None,
        "cash_leg": None,
        "legal_rights": None,
        "regulatory_scope": None,
        "human_mandate": None,
        "effect_receipt": None,
        "scitt_receipt": None,
        "simulation_state": "REAL_PROPOSED",
    }


def build_report(values, manifest, observed_at=None):
    validate_financial_sources(values)
    source_states = {
        "issuer_addresses": "UNKNOWN",
        "issuer_list_source": "UNAVAILABLE_IN_HISTORICAL_PUBLIC_READER",
        "controlling_register_match": "NOT_OBSERVED",
        "onchain_ledger_reads": 0,
        "legal_title": "NOT_ASSESSED",
        "actual_repo_agreement": "NOT_OBSERVED",
        "settlement": "NOT_OBSERVED",
        "regulation_as_of": "NOT_REVIEWED",
    }
    eval_result = evaluate_claim(candidate_event(), source_states)
    parity = values["cobol_parity"]["sample_3kb_parity_capsule"]["decimal_parity"]
    amount_state = classify_amount(parity["cobol_decimal"], parity["iso_decimal"],
                                   parity["currency"], parity["currency"], parity["expected_scale"])
    if amount_state != "VALUE_PARITY_ONLY_NO_SETTLEMENT":
        raise ValueError("SAMPLE_PARITY_NOT_REPRODUCED")
    report = {
        "schema": SCHEMA,
        "observed_at": observed_at or utc_now(),
        "source_commit": FIXED_GIT_REV,
        "input_sources": manifest,
        "subject": {
            "asset_key": "buidl",
            "issuer_as_reported": "BlackRock",
            "transfer_agent_as_reported": "Securitize",
            "representation_kind": "UNQUALIFIED_FROM_THIS_READER",
            "legal_entity_id": None,
            "token_deployment_id": None,
        },
        "gspc": {
            "axis_roster_count": 34,
            "proposed_applicable_axes": list(RWA_AXES),
            "methodological_scope": "SOURCE_QUALIFICATION_AND_NEGATIVE_CONTROL_ONLY",
            "new_board_measurement": False,
            "sector_approval": False,
        },
        "research_reconciliations": {
            "buidl": source_states,
            "buidl_candidate": eval_result,
            "rwa_xyz_metrics": figure_states(values["rwa_reconciliation"]["rows"]),
            "rwa_xyz_scope_rule": "REPRESENTED_NOT_DISTRIBUTED_NO_CROSS_METRIC_SUM",
            "cobol_iso20022": {
                "source_model_reported_sample_n": 36,
                "observed_sample_money_comparison": amount_state,
                "currency": parity["currency"],
                "decimal_strings": {
                    "cobol": parity["cobol_decimal"], "iso": parity["iso_decimal"],
                },
                "bank_or_asset_settlement": "NOT_OBSERVED",
            },
        },
        "interoperability": {
            "profile_kind": "NON_AUTHORITATIVE_SIDECAR_NOT_NEW_CAPSULE_SCHEMA",
            "capsule_schema_referenced": "csoai.measurement-capsule/0.2",
            "capsule_schema_v03_regulatory_binding": "PROPOSED_OR_SEPARATELY_VERSIONED",
            "new_capsule_id": None,
            "canonical_jcs_envelope_issued": False,
            "finos_cdm_mapping": "RESEARCH_CANDIDATE_NOT_CDM_CONFORMANCE",
            "cdm_subject_join": ["asset_id", "token_protocol_and_identifier", "legal_register",
                                 "business_event_id", "settlement_asset_and_timing"],
            "scitt": {
                "architecture": "RFC9943",
                "receipt_format": "RFC9942",
                "individual_capsule_draft": "draft-templeman-scitt-measurement-capsule-01",
                "signed_statement": None,
                "transparency_service_registration": None,
                "transparency_service_receipt": None,
                "historical_ots_proof_for_this_sidecar": None,
            },
        },
        "temporal_regulation": {
            "global_article_coverage": "NOT_ESTABLISHED",
            "legal_finding": "NONE",
            "country_provision_effective_at": None,
            "applicability_review": "HUMAN_REQUIRED",
            "linked_frozen_corpus": "EXISTING_417_EU_ANCHORS_NOT_COMPLETE_GLOBAL_LAW",
        },
        "meok_layer_o": {
            "case_state": "REVIEW_ELIGIBLE_UNSUBMITTED",
            "actual_named_reviewer": None,
            "principal_credential_verified": False,
            "institutional_mandate": None,
            "execution_authority": False,
            "effect_witness": None,
        },
        "research_limitations": [
            "The four pinned CSOAI sources are historical and do not constitute a current issuer or transfer-agent attestation.",
            "BUIDL has zero approved deployment-list reads in this source; the controlling legal register has not been checked.",
            "RWA.xyz derived represented/distributed metrics are distinct and historic; no portfolio holdings/current NAV or pool sum is inferred.",
            "COBOL parity is a deterministic representation example; it is not an actual settled bank payment or DvP transfer.",
            "No Council or external SCITT registration, RFC9942 receipt, OTS anchor, issuer key, real reviewer or live transaction is issued.",
            "SHA-256 binds these sourced bytes, not the legal truth of the issuer or title. Report digest is not RFC8785/JCS or signed.",
        ],
    }
    report["report_sha256_plain_json_not_jcs"] = sha(json_bytes(report))
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true",
                        help="read only the four fixed historical public-source objects")
    parser.add_argument("--out", type=pathlib.Path,
                        help="store a new unsigned local research report")
    args=parser.parse_args()
    if not args.live:
        parser.error("Use --live for fixed read-only source capture; tests inject fixtures")
    values,manifest=read_public_sources()
    report=build_report(values,manifest)
    result=json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True,exist_ok=True)
        args.out.write_text(result,encoding="utf8")
    print(json.dumps({
        "state": report["research_reconciliations"]["buidl_candidate"]["state"],
        "source_count":len(manifest),
        "metrics":[(x["metric"],x["source_state"]) for x in report["research_reconciliations"]["rwa_xyz_metrics"]],
        "gspc_roster":report["gspc"]["axis_roster_count"],
        "representations":report["research_reconciliations"]["cobol_iso20022"]["observed_sample_money_comparison"],
        "new_capsule":False,"authorized_transfer":False,
        "report_digest":report["report_sha256_plain_json_not_jcs"],
        "out":str(args.out) if args.out else None,
    },indent=2))


if __name__=="__main__":
    main()
