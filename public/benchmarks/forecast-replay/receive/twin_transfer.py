"""Check one reference across an asset snapshot and a FireFly transfer export."""
import argparse
import hashlib
import json
import re
from pathlib import Path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def decode(data):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON key: " + key)
            result[key] = value
        return result

    def invalid(value):
        raise ValueError("Invalid JSON number: " + value)

    value = json.loads(data, object_pairs_hook=unique, parse_constant=invalid)
    if not isinstance(value, dict):
        raise ValueError("Expected a JSON object")
    return value


def required(mapping, key):
    value = mapping.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Missing text field: " + key)
    return value


def compare(twin_bytes, transfer_bytes, reference_bytes):
    twin = decode(twin_bytes)
    transfer = decode(transfer_bytes)
    reference = decode(reference_bytes)
    # The reference must arrive independently of the two files under review.
    thing_id = required(twin, "thingId")
    policy_id = required(twin, "policyId")
    fields = ("namespace", "connector", "pool", "uri", "protocolId",
              "blockchainEvent", "type", "from", "to", "amount")
    actual = {key: required(transfer, key) for key in fields}
    if not re.fullmatch(r"[0-9]+", actual["amount"], flags=re.ASCII):
        raise ValueError("Expected an unsigned atomic amount string")
    if transfer["type"] != "transfer":
        raise ValueError("This comparison covers transfers only")
    for key in ("network", "source_revision", "reference_id"):
        required(reference, key)
    expected_fields = set(fields) | {"thingId", "policyId", "twin_sha256", "transfer_sha256"}
    expected = reference.get("expected")
    if not isinstance(expected, dict) or set(expected) != expected_fields:
        raise ValueError("Reference must specify the complete expected field set")
    for key in expected_fields:
        required(expected, key)
    actual.update(thingId=thing_id, policyId=policy_id, twin_sha256=digest(twin_bytes),
                  transfer_sha256=digest(transfer_bytes))
    differences = sorted(key for key in expected_fields if actual[key] != expected[key])
    return {"result": "HOLD" if differences else "REFERENCE_MATCH",
            "changed_fields": differences, "reference_sha256": digest(reference_bytes),
            "scope": "Byte and identifier agreement against the supplied reference. Network identity, authority, physical existence, settlement finality and legal title require independent evidence."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("twin", "transfer", "reference"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        result = compare(args.twin.read_bytes(), args.transfer.read_bytes(), args.reference.read_bytes())
    except (OSError, ValueError) as error:
        result = {"result": "HOLD", "reason": str(error)}
    print(json.dumps(result, sort_keys=True))
    return 0 if result["result"] == "REFERENCE_MATCH" else 1


if __name__ == "__main__":
    raise SystemExit(main())
