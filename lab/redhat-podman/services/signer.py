"""Signed-card pipeline, TEST key only.

Wraps each engine receipt into a GSPC signed card atom in the shape harness/gspc-top100/verify_card.py
checks: {body, id = sha256(canonical body), preimage_rule, did, signature (Ed25519 hex)}.
The key is generated locally, lives only in the lab data volume, and is labelled TEST under the
reserved did:web:lab.invalid. Real CSOAI signing happens only after Measure's gates, never here.
"""
from __future__ import annotations

import base64
import json
import sys
import time

sys.path.insert(0, "/opt/lab/verify")
from verify_card import canonical_js_body_bytes  # noqa: E402

from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402

from common import DATA, TEST_DID, TEST_KID, TEST_LABEL, log, now, sha256_bytes, write_json  # noqa: E402

KEYS = DATA / "keys"
PRIV = KEYS / "TEST-lab-ed25519.pem"
DID_DOC = KEYS / "did-TEST.json"
CARD_FIELDS = ["run_id", "receipt_sha256", "model", "model_revision", "bank", "bank_revision", "bank_sha256",
               "grader_sha256", "source_revision", "timestamp", "accuracy", "accuracy_denominator", "hits",
               "n_graded", "n_attempted", "n_unparsed", "parse_rate", "items_window", "protocol", "runtime"]


def load_key() -> Ed25519PrivateKey:
    KEYS.mkdir(parents=True, exist_ok=True)
    if not PRIV.exists():
        k = Ed25519PrivateKey.generate()
        PRIV.write_bytes(k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                         serialization.NoEncryption()))
        PRIV.chmod(0o600)
        log("signer", "generated new TEST key (lab only)")
    k = serialization.load_pem_private_key(PRIV.read_bytes(), password=None)
    pub = k.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    x = base64.urlsafe_b64encode(pub).rstrip(b"=").decode()
    write_json(DID_DOC, {"id": TEST_DID, "note": TEST_LABEL, "verificationMethod": [{
        "id": TEST_KID, "type": "JsonWebKey2020", "controller": TEST_DID,
        "publicKeyJwk": {"kty": "OKP", "crv": "Ed25519", "x": x}}]})
    return k


def sign(key, result: dict) -> dict:
    body = {"kind": "gspc-lab-measurement-card", "test_only": True, "label": TEST_LABEL,
            "establishes": "measurement record of one frozen-bank window; not a grade, not a certification",
            **{f: result.get(f) for f in CARD_FIELDS}}
    pre = canonical_js_body_bytes(body)
    return {"id": sha256_bytes(pre), "preimage_rule": "sha256(canonical body)", "did": TEST_KID,
            "signature": key.sign(pre).hex(), "signed_at": now(), "test_only": True, "body": body}


def main():
    key = load_key()
    log("signer", f"ready kid={TEST_KID}")
    while True:
        for p in sorted((DATA / "results").glob("*.json")):
            out = DATA / "cards" / (p.stem + ".card.json")
            if out.exists() and out.stat().st_mtime >= p.stat().st_mtime:
                continue
            card = sign(key, json.loads(p.read_text()))
            write_json(out, card)
            log("signer", f"card {card['id'][:16]} for run {p.stem[:16]} signed with TEST key")
        time.sleep(3)


if __name__ == "__main__":
    main()
