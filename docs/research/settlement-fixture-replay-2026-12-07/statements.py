"""Interpret the bounded, offline research vocabulary. This module has no effect interface."""
import base64
import hashlib
import json
import re
from datetime import datetime
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.serialization import load_der_public_key

ROLES = {"submitted":"payer", "settled":"facilitator", "ack":"seller", "sent":"seller",
         "correction":"seller", "received":"buyer", "accepted":"buyer",
         "mandate":"mandator", "revocation":"mandator"}
REQUIRES = {"correction":"sent", "accepted":"received", "revocation":"mandate"}
DIGEST = re.compile(r"[0-9a-f]{64}")
def instant(value):
    if not isinstance(value,str) or not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", value):
        raise ValueError("timestamp")
    return datetime.fromisoformat(value.replace("Z", "+00:00"))

def read_event(envelope, keys, binding, at):
    raw = base64.b64decode(envelope["bytes_b64"], validate=True)
    if hashlib.sha256(raw).hexdigest() != envelope["sha256"]:
        return None,"digest-mismatch"
    event = json.loads(raw)
    kind, issuer = event["kind"], event["issuer"]
    if kind not in ROLES or ROLES[kind] != issuer:
        return None,"issuer-mismatch"
    key = load_der_public_key(base64.b64decode(keys[issuer], validate=True))
    try:
        key.verify(base64.b64decode(envelope["signature_b64"],validate=True), raw)
    except InvalidSignature:
        return None,"signature-invalid"
    if event["context"] != "council-settlement-lab-v1" or event["binding"] != binding:
        return None,"binding-mismatch"
    if instant(event["observed_at"]) > at or not isinstance(event["id"],str) or not event["id"]:
        return None,"malformed"
    if kind in ("sent","received","accepted","correction") and not DIGEST.fullmatch(event.get("digest","")):
        return None,"malformed"
    if kind in ("submitted","sent") and not isinstance(event.get("idempotency"),str):
        return None,"malformed"
    if kind == "mandate":
        instant(event["expires"])
        if not DIGEST.fullmatch(event.get("subject_digest","")):
            return None,"malformed"
    return event,None

def evaluate(row, keys, binding, action_at):
    at = instant(action_at)
    observed = {}
    key_use = {}
    seen_kinds = {}
    duplicate = 0
    error = None
    correction = "none"
    sent_digest = None
    for envelope in row["events"]:
        try:
            event, error = read_event(envelope,keys,binding,at)
            if error:
                break
            kind, event_id = event["kind"],event["id"]
            if event_id in observed:
                if observed[event_id] != event:
                    error = "identity-conflict"
                    break
                duplicate += 1
                continue
            if kind in ("sent","submitted"):
                key = (event["issuer"],kind,event["idempotency"])
                semantics = {k:v for k,v in event.items() if k!="id"}
                if key in key_use:
                    if key_use[key] != semantics:
                        error = "identity-conflict"
                        break
                    duplicate += 1
                    continue
                key_use[key] = semantics
            if kind in REQUIRES:
                prior = observed.get(event.get("predecessor"))
                if not prior or prior["kind"] != REQUIRES[kind] or prior["issuer"] != event["issuer"]:
                    error = "relation-mismatch"
                    break
                if kind == "accepted" and (prior["digest"] != event["digest"] or event.get("predicate") != "fixture:review-v1"):
                    error = "relation-mismatch"
                    break
            if kind in ("sent","correction"):
                sent_digest = event["digest"]
            if kind in ("correction","revocation"):
                correction = "supersedes" if kind == "correction" else "revokes"
            observed[event_id] = event
            seen_kinds[kind] = event
        except (KeyError, TypeError, ValueError):
            error = "malformed"
            break
    authority = "absent"
    if m := seen_kinds.get("mandate"):
        if seen_kinds.get("revocation",{}).get("predecessor") == m["id"]:
            authority = "revoked"
        elif instant(m["expires"]) <= at:
            authority = "expired"
        elif m["subject_digest"] != row["current_digest"]:
            authority = "changed-subject"
        else:
            authority = "valid"
    payment = "settled-observed" if "settled" in seen_kinds else "submitted" if "submitted" in seen_kinds else "unmeasured"
    delivery = "sent-claimed" if sent_digest else "unknown"
    if received := seen_kinds.get("received"):
        if sent_digest and received["digest"] != sent_digest:
            delivery = "digest-mismatch"
        elif sent_digest:
            delivery = "buyer-received"
            if seen_kinds.get("accepted",{}).get("predecessor") == received["id"]:
                delivery = "buyer-accepted"
    complete = all(k in seen_kinds for k in ("submitted","settled","ack","sent","received","accepted")) and delivery == "buyer-accepted"
    integrity = error or ("conflict" if delivery=="digest-mismatch" else "complete" if complete else "partial")
    return {"payment":payment,"delivery":delivery,"integrity":integrity,"authority":authority,"correction":correction,"duplicates":duplicate,
            "retained":[[v["id"],v["issuer"],v["kind"],v.get("predecessor")] for v in observed.values()]}
