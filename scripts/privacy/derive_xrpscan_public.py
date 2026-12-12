#!/usr/bin/env python3
"""Rights-gated, read-only-derived XRPSCAN mirror sanitiser.

Inputs are pinned by exact raw SHA256 and remain unmodified. The derived JSON
removes email strings from free-text token descriptions before any public use.
This is NOT a verbatim mirror, an issuer signature, or authority to reissue a
Council root. Owner/source-rights review and normal signing remain mandatory.

No original contact details, tokens, or complete mirror bytes are logged.
"""
from __future__ import annotations
import argparse
import copy
import hashlib
import json
import re
from pathlib import Path
import test_outside_email_addresses as guard

SHA = re.compile(r"^[0-9a-f]{64}$")
SCHEMA = "csoai.xrpscan-derived-public-mirror/0.1"
STATE = "HOLD_DERIVED_INPUT_REQUIRES_SOURCE_RIGHTS_AND_RE_SIGNING"

def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()

def derive(raw: bytes, pinned_source_sha256: str) -> tuple[bytes, dict]:
    if not SHA.fullmatch(pinned_source_sha256) or sha256(raw) != pinned_source_sha256:
        raise ValueError("SOURCE_SHA256_NOT_PINNED")
    if len(raw) > 2_000_000 or b"\\x00" in raw:
        raise ValueError("UNQUALIFIED_SOURCE_FORMAT")
    try:
        rows = json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        raise ValueError("INVALID_SOURCE_JSON") from None
    if not isinstance(rows, list) or len(rows) != 100 or any(not isinstance(x, dict) for x in rows):
        raise ValueError("SOURCE_ROW_ROSTER_CHANGED")
    rows = copy.deepcopy(rows)
    redacted = []
    for index, row in enumerate(rows):
        meta = row.get("meta")
        token = meta.get("token") if isinstance(meta, dict) else None
        if not isinstance(token, dict) or not isinstance(token.get("desc"), str):
            continue
        description = token["desc"].encode("utf-8")
        hits = list(guard.EMAIL.finditer(description))
        if not hits:
            continue
        for match in reversed(hits):
            description = (description[:match.start()] + b"[contact redacted]" +
                           description[match.end():])
        token["desc"] = description.decode("utf-8")
        redacted.append({"row_index": index,
                         "json_pointer": f"/{index}/meta/token/desc",
                         "redaction_count": len(hits)})
    # Empty output would mean we have not reproduced this specific source defect.
    if not redacted:
        raise ValueError("NO_CONTACT_CHANGE_TO_AUDIT")
    derived = (json.dumps(rows, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
               + "\n").encode("utf-8")
    allow, _, bad = guard.load_allowlist()
    if bad:
        raise ValueError("PRIVACY_ALLOWLIST_UNCHECKABLE")
    found, _, _ = guard.scan_items([("derived-xrpscan.json", derived)],
                                  guard.load_tlds(), allow, {})
    if found:
        raise ValueError("PRIVACY_SOURCE_STILL_HAS_OUTSIDE_ADDRESS")
    evidence = {
        "schema": SCHEMA, "state": STATE, "source_sha256": pinned_source_sha256,
        "derived_sha256": sha256(derived), "source_bytes": len(raw),
        "derived_bytes": len(derived), "source_row_count": len(rows),
        "redaction_count": sum(x["redaction_count"] for x in redacted),
        "redaction_locations": redacted, "original_verbatim_mirror_retained": False,
        "source_producer_signature_verified": False,
        "new_signed_council_root_created": False,
        "release_gate_approval_granted": False,
    }
    return derived, evidence

def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--expected-sha256", required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--audit", type=Path, required=True)
    a = p.parse_args()
    if a.out == a.input or a.audit == a.input or a.audit == a.out:
        raise SystemExit("SAFE_DERIVATION_HOLD: output paths must differ from original")
    try:
        derived, audit = derive(a.input.read_bytes(), a.expected_sha256)
    except (ValueError, OSError):
        raise SystemExit("SAFE_DERIVATION_HOLD: no derived file created") from None
    if a.out.exists() or a.audit.exists():
        raise SystemExit("SAFE_DERIVATION_HOLD: output already exists")
    a.out.write_bytes(derived)
    a.audit.write_text(json.dumps(audit, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": audit["state"],
                      "original_digest": audit["source_sha256"],
                      "derived_digest": audit["derived_sha256"],
                      "redaction_count": audit["redaction_count"],
                      "original_unchanged": True,
                      "accepted_for_production": False}))

if __name__ == "__main__":
    main()
