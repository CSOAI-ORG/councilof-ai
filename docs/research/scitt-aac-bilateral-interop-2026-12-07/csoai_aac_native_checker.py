#!/usr/bin/env python3
"""
Bilateral Direction-B Interop Check:
Plugs Council of AI's Measurement Capsule (`application/vnd.csoai.measurement-capsule+json`)
into `action-state-group/agent-action-capsule`'s `InteropVerifier(native_checkers=...)`
over exact transmitted JCS + Ed25519 bytes (§5.1 as-transmitted rule).
"""
from __future__ import annotations

import base64
import hashlib
import json
import sys
from pathlib import Path

AAC_PY = Path("/Users/iokfarm/workspace_for_ai/clawd-workspace/agent-action-capsule-v0.19.0/python")
sys.path.insert(0, str(AAC_PY))

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat  # noqa: E402

from agent_action_capsule.canonical import jcs  # noqa: E402
from agent_action_capsule.interop_profile import (  # noqa: E402
    FAIL,
    PASS,
    PropertyReport,
    TrustPolicy,
)
from agent_action_capsule.interop_profile._common import ed25519_verify  # noqa: E402

MEDIA_TYPE = "application/vnd.csoai.measurement-capsule+json"
METHOD_DESC = (
    "Council of AI Measurement Capsule (draft-templeman-scitt-measurement-capsule-01): "
    "RFC 8785 JCS without signature + Ed25519 under stated hex public key"
)


def check_csoai_measurement_capsule(obj: bytes | str, trust: TrustPolicy, evaluation_time: str) -> PropertyReport:
    def report(status: str, detail: str | None = None) -> PropertyReport:
        return PropertyReport("native_check", status, METHOD_DESC, detail)

    raw = obj.encode("utf-8") if isinstance(obj, str) else obj
    try:
        doc = json.loads(raw.decode("utf-8"))
    except Exception:
        return report(FAIL, "not well-formed UTF-8 JSON")
    if not isinstance(doc, dict):
        return report(FAIL, "capsule root is not a JSON object")
    if doc.get("canonicalization_id") != "jcs":
        return report(FAIL, "canonicalization_id must be 'jcs'")
    kid = doc.get("kid")
    sig = doc.get("signature")
    stated_id = doc.get("capsule_id")
    if not isinstance(kid, str) or len(kid) != 64:
        return report(FAIL, "kid must be 64-hex raw Ed25519 public key")
    if not isinstance(sig, str) or not sig.startswith("ed25519:"):
        return report(FAIL, "missing ed25519: signature")

    status = trust.accepts_foreign_key(kid, evaluation_time)
    if status == FAIL:
        return report(FAIL, "trust policy rejects foreign key")

    body = {k: v for k, v in doc.items() if k not in ("capsule_id", "signature")}
    recomputed_id = hashlib.sha256(jcs(body)).hexdigest()
    if stated_id != recomputed_id:
        return report(FAIL, f"capsule_id mismatch: stated {stated_id} != recomputed {recomputed_id}")

    try:
        sig_bytes = base64.b64decode(sig[len("ed25519:") :], validate=True)
    except Exception:
        return report(FAIL, "malformed base64 signature")

    if not ed25519_verify(bytes.fromhex(kid), sig_bytes, jcs(body)):
        return report(FAIL, "Ed25519 signature verification failed")
    return report(PASS)


def main() -> None:
    seed = hashlib.sha256(b"csoai-aac-bilateral-interop-test-key-1").digest()
    priv = Ed25519PrivateKey.from_private_bytes(seed)
    pub_hex = priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()

    body = {
        "schema": "csoai.measurement-capsule/v1",
        "canonicalization_id": "jcs",
        "kid": pub_hex,
        "as_of": "2026-12-07T02:55:00Z",
        "checks": [{"id": "mcp.repository-declared", "checked": 19751, "failed": 13442}],
        "not_measured": [{"id": "mcp.runtime-tool-side-effects", "reason": "out_of_scope"}],
    }
    canonical_body = jcs(body)
    capsule_id = hashlib.sha256(canonical_body).hexdigest()
    sig_b64 = base64.b64encode(priv.sign(canonical_body)).decode("ascii")
    valid_capsule = {**body, "capsule_id": capsule_id, "signature": f"ed25519:{sig_b64}"}
    valid_octets = jcs(valid_capsule)

    # Mutate 1 integer (`failed`: 13442 -> 0) without re-signing
    tampered_capsule = {
        **valid_capsule,
        "checks": [{"id": "mcp.repository-declared", "checked": 19751, "failed": 0}],
    }
    tampered_octets = json.dumps(tampered_capsule, separators=(",", ":")).encode("utf-8")

    trust = TrustPolicy(foreign_keys={pub_hex: [("2026-01-01T00:00:00Z", "2028-01-01T00:00:00Z")]})
    pos_report = check_csoai_measurement_capsule(valid_octets, trust, "2026-12-07T03:00:00Z")
    neg_report = check_csoai_measurement_capsule(tampered_octets, trust, "2026-12-07T03:00:00Z")

    assert pos_report.status == PASS, pos_report
    assert neg_report.status == FAIL, neg_report

    out = {
        "bilateral_direction": "AAC InteropVerifier NativeChecker -> CSOAI Measurement Capsule",
        "media_type": MEDIA_TYPE,
        "test_public_key_hex": pub_hex,
        "positive_vector_capsule_id": capsule_id,
        "positive_octets_sha256": hashlib.sha256(valid_octets).hexdigest(),
        "positive_status": pos_report.status,
        "negative_tampered_status": neg_report.status,
        "negative_detail": neg_report.detail,
    }
    Path("/Users/iokfarm/.gemini/antigravity/brain/83e562c9-4e8b-425e-9eb5-97ea0932ab55/scratch/aac_direction_b_receipt.json").write_text(
        json.dumps(out, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
