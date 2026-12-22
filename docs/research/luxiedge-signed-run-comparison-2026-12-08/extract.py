"""Extract only signed payloads and envelopes from the exact source delivery."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

ARCHIVE_SHA256 = "2c338f9fc886aeed23333451326dc9614185d21c8ef2c56bf070ff8126ac2698"
SLOTS = {"A1": "runs/run1_3090/records", "A2": "runs/run2_3090/records",
         "B1": "runs/run3_4090/records", "package_check": "check_1.0.2_temperature0"}


def extract(archive):
    if hashlib.sha256(archive.read_bytes()).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("Archive differs from the 7 December delivery")
    slots = {}
    with ZipFile(archive) as source:
        for slot, directory in SLOTS.items():
            prefix = f"coai-luxi-study-2026-12-07/{directory}/bundle_"
            records = {}
            for name in sorted(source.namelist()):
                if name.startswith(prefix) and name.endswith(".json"):
                    original = json.loads(source.read(name))
                    record, = original["receipts"]
                    job_id = original["job"]["job_id"]
                    if job_id in records:
                        raise ValueError(f"Duplicate job {job_id} in {slot}")
                    records[job_id] = {key: record[key] for key in ("payload", "receipt")}
            if len(records) != 32:
                raise ValueError(f"Expected 32 jobs in {slot}")
            slots[slot] = records
    return json.dumps(slots, sort_keys=True, separators=(",", ":")).encode()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", type=Path)
    cli.add_argument("destination", type=Path)
    args = cli.parse_args()
    args.destination.write_bytes(gzip.compress(extract(args.archive), mtime=0))
