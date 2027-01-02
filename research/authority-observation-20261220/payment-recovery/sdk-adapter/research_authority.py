"""Experimental detached two-role evidence verification, never authorization.

The caller must pin both public keys and the exact expected challenge SHA-256
from a trusted channel. A successful check is not a payment or release proof.
Requires the optional cryptography package; no network calls.
"""
import base64
import hashlib
import json
from typing import Any, Mapping

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat, load_pem_public_key


def verify_research_receipt(
    receipt: Mapping[str, Any],
    *,
    operator_pem: bytes,
    reviewer_pem: bytes,
    expected_challenge_sha256: str,
    verification_time_ms: int,
) -> bool:
    """Verify the signed research challenge with external pins and explicit time.

    A historical check may use a historical time. Do not use this as an action
    gate; it has no live revocation, payment finality, replay or consensus check.
    """
    try:
        challenge, review = receipt["challenge"], receipt["review"]
        raw = base64.b64decode(challenge["body"], validate=True)
        if hashlib.sha256(raw).hexdigest() != expected_challenge_sha256:
            return False
        if review["body"] != challenge["body"]:
            return False
        b = json.loads(raw)
        if (
            b["profile"] != "split-test-1"
            or b["action"] != "release-local-report"
            or b["audience"] != "private-test-receiver"
            or b["chain"] != 1337
            or type(verification_time_ms) is not int
            or type(b["expires"]) is not int
            or verification_time_ms >= b["expires"]
        ):
            return False
        op, rv = load_pem_public_key(operator_pem), load_pem_public_key(reviewer_pem)
        if not isinstance(op, Ed25519PublicKey) or not isinstance(rv, Ed25519PublicKey):
            return False
        if op.public_bytes(Encoding.Raw, PublicFormat.Raw) == rv.public_bytes(
            Encoding.Raw, PublicFormat.Raw
        ):
            return False
        if (
            b["operator"] != hashlib.sha256(operator_pem).hexdigest()
            or b["reviewer"] != hashlib.sha256(reviewer_pem).hexdigest()
            or b["digest"] != review["capsuleDigest"]
            or b["digest"] != receipt["reportDigest"]
        ):
            return False
        op.verify(base64.b64decode(challenge["operatorSig"], validate=True), raw)
        rv.verify(base64.b64decode(review["reviewerSig"], validate=True), raw)
        return True
    except (InvalidSignature, ValueError, TypeError, AttributeError, KeyError, OverflowError):
        return False
