"""Fail-closed *structural preflight* for the public AIBOM lineage mapping exercise.

This only rejects ambiguous/contradictory declarations before an external gate
interprets the fields. It is NOT a signature verifier, a lineage measurement, a
trust-root evaluator or an authorization to execute a real model.
Python 3.9+, standard library, no network or keys.
"""
import json
import re

CRITICAL = (
    "k8s-aibom:lineage:record",
    "k8s-aibom:lineage:binding",
    "k8s-aibom:lineage:subject",
    "k8s-aibom:lineage:issuer:status",
    "k8s-aibom:lineage:outcome",
    "k8s-aibom:security:signing:status",
)
SHA256 = re.compile(r"^[0-9a-fA-F]{64}$")


def unique_json_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("HOLD_DUPLICATE_JSON_KEY")
        obj[key] = value
    return obj


def preflight(data, model_name):
    """Return a structural disposition; never a cryptographic PASS."""
    if not isinstance(model_name, str) or not model_name:
        return "HOLD_INVALID_MODEL_SELECTOR"
    try:
        if isinstance(data, bytes):
            doc = json.loads(data.decode("utf-8"), object_pairs_hook=unique_json_object)
        elif isinstance(data, str):
            doc = json.loads(data, object_pairs_hook=unique_json_object)
        else:
            doc = data
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return str(exc) if "HOLD_DUPLICATE_JSON_KEY" in str(exc) else "HOLD_MALFORMED_JSON"
    if not isinstance(doc, dict) or not isinstance(doc.get("components"), list):
        return "HOLD_MALFORMED_DOCUMENT"
    models = [c for c in doc["components"] if isinstance(c, dict)
              and c.get("type") == "machine-learning-model" and c.get("name") == model_name]
    if len(models) != 1:
        return "HOLD_AMBIGUOUS_MODEL_SELECTION"
    model = models[0]
    props = model.get("properties")
    if not isinstance(props, list):
        return "HOLD_MALFORMED_PROPERTIES"
    claims = {}
    for p in props:
        if not isinstance(p, dict) or not isinstance(p.get("name"), str):
            return "HOLD_MALFORMED_PROPERTIES"
        name = p["name"]
        if name.startswith("k8s-aibom:lineage:") or name == "k8s-aibom:security:signing:status":
            if name in claims:
                return "HOLD_DUPLICATE_CRITICAL_PROPERTY"
            if not isinstance(p.get("value"), str):
                return "HOLD_MALFORMED_PROPERTIES"
            claims[name] = p["value"]
    if any(not claims.get(k) for k in CRITICAL):
        return "HOLD_MISSING_DECLARATION"
    hash_entries = model.get("hashes")
    if not isinstance(hash_entries, list):
        return "HOLD_AMBIGUOUS_OR_INVALID_SHA256"
    hashes = [h.get("content") for h in hash_entries
              if isinstance(h, dict) and h.get("alg") == "SHA-256"]
    if len(hashes) != 1 or not isinstance(hashes[0], str) or not SHA256.fullmatch(hashes[0]):
        return "HOLD_AMBIGUOUS_OR_INVALID_SHA256"
    if claims["k8s-aibom:lineage:subject"].lower() != ("sha256:" + hashes[0].lower()):
        return "HOLD_SUBJECT_DIGEST_MISMATCH"
    if claims["k8s-aibom:lineage:binding"] != "digest":
        return "HOLD_NO_DIGEST_BINDING"
    if claims["k8s-aibom:lineage:issuer:status"] != "verified":
        return "HOLD_ISSUER_NOT_DECLARED_VERIFIED"
    if claims["k8s-aibom:security:signing:status"] != "verified":
        return "HOLD_MODEL_NOT_DECLARED_VERIFIED"
    if claims["k8s-aibom:lineage:outcome"] not in ("satisfied", "contradicted", "inconclusive"):
        return "HOLD_UNKNOWN_OUTCOME"
    return "DECLARATIONS_UNAMBIGUOUS_BUT_UNVERIFIED"


if __name__ == "__main__":
    import argparse
    from pathlib import Path
    ap = argparse.ArgumentParser()
    ap.add_argument("json_file")
    ap.add_argument("model")
    args = ap.parse_args()
    print(preflight(Path(args.json_file).read_bytes(), args.model))
