"""Verify the signed-field comparison for the 7 December 2026 LuxiEdge study."""
import base64
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

STUDY_KEY = "ad815d92da4f4c2c399fa4b36648805cb3e5bf96d8375c3b634e297ac9ae1df5"
PACKAGE_KEY = "7df94e40b24a84c055e5a4ba71b16fb50fc6ed60773d8c3d5f13fd675d17a788"
KEYS = {"A1": STUDY_KEY, "A2": STUDY_KEY, "B1": STUDY_KEY, "package_check": PACKAGE_KEY}
OUTPUT_FIELDS = ("input_tokens_sha256", "output_tokens_sha256", "steps_merkle_root")


def signed_fields(job_id, record, trusted_key):
    message = record["payload"]
    scheme, encoded = record["receipt"].split("_", 1)
    envelope = base64.b64decode(encoded + "=" * (-len(encoded) % 4), altchars=b"-_", validate=True)
    key = bytes.fromhex(trusted_key)
    if scheme != "lxir1" or len(envelope) != 101 or envelope[:37] != b"LXI\x01\x00" + key:
        raise ValueError(f"Unexpected receipt envelope or signer for {job_id}")
    Ed25519PublicKey.from_public_bytes(key).verify(envelope[37:], message.encode())
    header, *lines = message.splitlines()
    fields = dict(line.split("=", 1) for line in lines)
    if header != "luxi-inference-receipt-v1" or len(lines) != len(fields) or fields["job_id"] != job_id:
        raise ValueError(f"Unequal job identity or malformed signed fields for {job_id}")
    return fields


def compare(records, fields, first, second):
    differing = Counter()
    same_receipt = 0
    same_commitments = 0
    for job_id in records[first]:
        left, right = fields[first][job_id], fields[second][job_id]
        same_receipt += records[first][job_id]["receipt"] == records[second][job_id]["receipt"]
        different = {name for name in left.keys() | right.keys() if left.get(name) != right.get(name)}
        differing.update(different)
        same_commitments += all(left[name] == right[name] for name in OUTPUT_FIELDS)
    return {"paired_jobs": len(records[first]), "identical_receipt_envelopes": same_receipt,
            "identical_input_output_and_step_commitments": same_commitments,
            "different_signed_fields": dict(sorted(differing.items()))}


def main():
    path = Path(__file__).with_name("signed-statements.json.gz")
    records = json.loads(gzip.decompress(path.read_bytes()))
    if set(records) != set(KEYS):
        raise ValueError("Unexpected selection of study directories")
    jobs = set(records["A1"])
    if len(jobs) != 32 or any(set(items) != jobs for items in records.values()):
        raise ValueError("Each directory must contain the same 32 distinct job IDs")
    fields = {slot: {job: signed_fields(job, record, KEYS[slot]) for job, record in items.items()}
              for slot, items in records.items()}
    primary = [rec for slot in ("A1", "A2", "B1") for rec in records[slot].values()]
    pairs = (("A1", "A2"), ("A1", "B1"), ("A2", "B1"), ("A1", "package_check"))
    result = {"signed_record_entries_in_three_study_directories": len(primary),
              "distinct_study_envelopes": len({rec["receipt"] for rec in primary}),
              "distinct_study_payloads": len({rec["payload"] for rec in primary}),
              "additional_package_check_entries": len(records["package_check"]),
              "source_extract_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
              "comparisons": {f"{a}/{b}": compare(records, fields, a, b) for a, b in pairs}}
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
