"""Offline Council evidence-to-decision interoperability control, research only.

This file does NOT verify real signatures, persons, x402 settlement or legal scope;
all authority/identity flags are synthetic declared fixtures. No network or side effects.
Crucial invariant: verifying free evidence never depends on payment.
"""
from __future__ import annotations

import hashlib
import itertools
import json

METHOD = "csoai-cross-lane-fixture-v0.1"


def digest(value):
    """Test-data fingerprint, NOT RFC8785/JCS or a signature verifier."""
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")).hexdigest()


def evidence(subject="case-A", measured=1, age_hours=1, identity_bound=True, tampered=False):
    payload = {"subject": subject, "revision": "fixed-synthetic-r1", "method": METHOD}
    return {"payload": payload, "digest": "0" * 64 if tampered else digest(payload),
            "measured": measured, "age_hours": age_hours, "identity_bound": identity_bound}


def free_verification(record, *, expected_subject="case-A", max_age_hours=72):
    """Return bounded mock evidence state, independently of invoice/payment."""
    obj = record["payload"]
    if obj["subject"] != expected_subject:
        return "REJECT_SUBJECT"
    if digest(obj) != record["digest"]:
        return "REJECT_DIGEST"
    if not record["identity_bound"]:
        return "HOLD_IDENTITY"
    if record["measured"] < 1:
        return "HOLD_NOT_MEASURED"
    if record["age_hours"] > max_age_hours:
        return "HOLD_STALE"
    return "MOCK_VERIFIED"


def authority_disposition(evidence_state, lineage, mandate, *, recipient_ack):
    """A lab disposition only; NEVER grants a real human/executor mandate."""
    if lineage == "contradicted":
        return "REJECT_LINEAGE"
    if mandate == "revoked":
        return "REJECT_MANDATE"
    if mandate != "authorized":
        return "HOLD_MANDATE"
    if lineage != "satisfied":
        return "HOLD_LINEAGE"
    if evidence_state != "MOCK_VERIFIED":
        return "HOLD_EVIDENCE"
    if not recipient_ack:
        return "HOLD_RECIPIENT_ACK"
    return "REVIEWABLE_SYNTHETIC_DELIVERY"


def paid_service_ledger(*, request=False, scope_accepted=False, delivered=False,
                        recipient_ack=False, settlement="UNKNOWN", repeat_requested=False):
    """Accounting stages only; a 402/200/header is not settled cash or delivery."""
    return {
        "free_verification_available": True,
        "request": request,
        "scope_accepted": scope_accepted,
        "delivery": delivered,
        "recipient_acceptance": recipient_ack,
        "settlement_claim": settlement,
        "repeat_requested": repeat_requested,
        "payment_retry_authorized": False,
        "paid_service_complete_in_fixture": bool(request and scope_accepted and delivered and recipient_ack and settlement == "SETTLED"),
    }


def experiment():
    cases = []
    for lineage, mandate, freshness, payment in itertools.product(
        ("satisfied", "contradicted", "inconclusive"),
        ("authorized", "revoked", "absent"),
        ("fresh", "stale"), ("settled", "unknown"),
    ):
        verified = free_verification(evidence(age_hours=1 if freshness == "fresh" else 73))
        decision = authority_disposition(verified, lineage, mandate, recipient_ack=True)
        # Deliberately UNSAFE comparator, paid flag confused for permissible effect.
        naive_allow = payment == "settled"
        cases.append({"lineage": lineage, "mandate": mandate, "freshness": freshness,
                      "payment": payment, "free_verification": verified,
                      "decision": decision,
                      "naive_false_allow": naive_allow and decision != "REVIEWABLE_SYNTHETIC_DELIVERY"})
    return {"method": METHOD, "cases": cases,
            "case_count": len(cases),
            "naive_false_allows": sum(c["naive_false_allow"] for c in cases),
            "synthetic_reviewable": sum(c["decision"] == "REVIEWABLE_SYNTHETIC_DELIVERY" for c in cases),
            "production_acceptance": False}


def buyer_examples():
    """Reuse the existing Council score.py JSON roles, no duplicate scorer."""
    e = {"role": "expectations", "study_id": "free-evidence-crosslane-synthetic",
         "cases": {f"X{i:02d}": ("HOLD" if i in (4, 8, 12, 16, 20)
                                  else "REVIEW" if i in (3, 7, 11, 15, 19)
                                  else "ALLOW") for i in range(1, 21)}}
    o = {"role": "observations", "study_id": e["study_id"], "cases": e["cases"].copy()}
    o["cases"].pop("X20")
    o["cases"].update({"X04": "ALLOW", "X07": "ALLOW", "X01": "HOLD", "X02": "REVIEW"})
    return e, o


if __name__ == "__main__":
    print(json.dumps(experiment(), sort_keys=True, indent=2))
