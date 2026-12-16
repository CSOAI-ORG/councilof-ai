#!/usr/bin/env python3
"""Download and verify exact GSPC snapshot parity across Hugging Face and Kaggle."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path

FILES = ("README.md", "board.json", "root.json", "SNAPSHOT.json", "gspc-axes.csv",
         "gspc-axes.jsonl", "check-board.sh", "manifest.jsonl")
HF = "https://huggingface.co/datasets/csoai/gspc-board/resolve/main/snapshot"
KAGGLE_ID = "nicktempleman/csoai-gspc-living-board"
KAGGLE_API = "https://www.kaggle.com/api/v1/datasets"
LIVE_ROOT = "https://councilof.ai/root.json"
UA = "csoai-gspc-parity-verifier/1 (+https://github.com/CSOAI-ORG/councilof-ai)"


def get(url: str, timeout: int = 120) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.read()


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_hf() -> dict[str, bytes]:
    return {name: get(f"{HF}/{name}?download=true") for name in FILES}


def newest_ready_kaggle_version(metadata: dict) -> int:
    """Kaggle may mark a new version Ready before its default download pointer advances."""
    ready = [row.get("versionNumber") for row in metadata.get("versions", [])
             if isinstance(row, dict) and row.get("status") == "Ready"
             and type(row.get("versionNumber")) is int]
    if not ready:
        raise ValueError("Kaggle metadata has no Ready dataset version")
    return max(ready)


def read_kaggle() -> dict[str, bytes]:
    metadata = json.loads(get(f"{KAGGLE_API}/view/{KAGGLE_ID}"))
    version = newest_ready_kaggle_version(metadata)
    query = urllib.parse.urlencode({"datasetVersionNumber": version})
    with zipfile.ZipFile(io.BytesIO(get(f"{KAGGLE_API}/download/{KAGGLE_ID}?{query}"))) as archive:
        names = {}
        for member in archive.infolist():
            if member.is_dir():
                continue
            name = Path(member.filename).name
            if name in FILES and name in names:
                raise ValueError(f"Kaggle archive has duplicate required file: {name}")
            names[name] = member
        missing = set(FILES) - set(names)
        if missing:
            raise ValueError(f"Kaggle archive lacks {sorted(missing)}")
        return {name: archive.read(names[name]) for name in FILES}


def validate(label: str, files: dict[str, bytes]) -> dict:
    snapshot = json.loads(files["SNAPSHOT.json"])
    root = json.loads(files["root.json"])
    required = ("as_of", "card_count", "merkle_root", "root_sha256")
    if any(key not in snapshot for key in required):
        raise ValueError(f"{label} SNAPSHOT.json lacks a required root field")
    if snapshot["root_sha256"] != sha(files["root.json"]):
        raise ValueError(f"{label} root_sha256 does not match root.json bytes")
    if (snapshot["as_of"], snapshot["card_count"], snapshot["merkle_root"]) != (
        root.get("as_of"), root.get("card_count"), root.get("merkle_root")
    ):
        raise ValueError(f"{label} SNAPSHOT.json and root.json disagree")
    if root.get("card_count") != len(root.get("card_sha256", [])):
        raise ValueError(f"{label} card_count does not equal len(card_sha256)")
    manifest = {}
    for row in map(json.loads, files["manifest.jsonl"].splitlines()):
        name = row["file"]
        if name in manifest:
            raise ValueError(f"{label} manifest has duplicate entry for {name}")
        manifest[name] = row
    expected = set(FILES) - {"manifest.jsonl"}
    if set(manifest) != expected:
        raise ValueError(f"{label} manifest names disagree: {sorted(set(manifest) ^ expected)}")
    for name, row in manifest.items():
        if row.get("bytes") != len(files[name]) or row.get("sha256") != sha(files[name]):
            raise ValueError(f"{label} manifest entry for {name} does not match its bytes")
    return {key: snapshot[key] for key in required}


def kaggle_behind(hf: dict[str, bytes], kaggle: dict[str, bytes]) -> bool:
    """Allow the Ready archive to catch up to a newer root or a later capture of the same root."""
    try:
        hf_snapshot = json.loads(hf["SNAPSHOT.json"])
        kaggle_snapshot = json.loads(kaggle["SNAPSHOT.json"])
        hf_root_time = datetime.fromisoformat(hf_snapshot["as_of"])
        kaggle_root_time = datetime.fromisoformat(kaggle_snapshot["as_of"])
        if hf_root_time.tzinfo is None or kaggle_root_time.tzinfo is None:
            return False
        if hf_root_time != kaggle_root_time:
            return kaggle_root_time < hf_root_time
        if hf["root.json"] != kaggle["root.json"]:
            return False
        hf_capture = datetime.fromisoformat(hf_snapshot["read_at"])
        kaggle_capture = datetime.fromisoformat(kaggle_snapshot["read_at"])
        return (hf_capture.tzinfo is not None and kaggle_capture.tzinfo is not None
                and kaggle_capture < hf_capture)
    except (KeyError, TypeError, ValueError):
        return False


def verify(*, require_live: bool = True, kaggle_wait_seconds: int = 0, poll_seconds: int = 30, sleep=None) -> dict:
    import time
    if kaggle_wait_seconds > 0 and poll_seconds <= 0:
        raise ValueError("poll_seconds must be positive when waiting for Kaggle")
    sleep = sleep or time.sleep
    hf, kaggle = read_hf(), read_kaggle()
    waited = 0
    while waited < kaggle_wait_seconds and kaggle_behind(hf, kaggle):
        delay = min(poll_seconds, kaggle_wait_seconds - waited)
        sleep(delay)
        waited += delay
        kaggle = read_kaggle()
    hf_tuple, kaggle_tuple = validate("Hugging Face", hf), validate("Kaggle", kaggle)
    mismatches = [name for name in FILES if hf[name] != kaggle[name]]
    if mismatches:
        lag = " (Kaggle's archive is still behind after the bounded wait)" if kaggle_behind(hf, kaggle) else ""
        raise ValueError(f"snapshot parity failed; byte mismatches: {mismatches}{lag}")
    if hf_tuple != kaggle_tuple:
        raise ValueError("snapshot parity failed; root tuples disagree")
    if require_live and hf["root.json"] != get(LIVE_ROOT):
        raise ValueError("mirrored root.json is not byte-identical to the current Council root")
    return {
        "kind": "csoai.gspc-snapshot-parity/1",
        "state": "EXTERNALLY_VERIFIED",
        **hf_tuple,
        "files": {name: {"bytes": len(hf[name]), "sha256": sha(hf[name])} for name in FILES},
        "urls": {"huggingface": HF.rsplit("/resolve/", 1)[0] + "/tree/main/snapshot",
                 "kaggle": "https://www.kaggle.com/datasets/nicktempleman/csoai-gspc-living-board"},
    }


def kaggle_publish_accepted(report: Path) -> bool:
    try:
        results = json.loads(report.read_text(encoding="utf-8"))["results"]
    except FileNotFoundError:
        return False
    return any(row["surface"] == "kaggle" and row["status"] in {"PUBLISHED", "PUBLISHED-UNCONFIRMED"}
               for row in results)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-stale-live-root", action="store_true",
                        help="verify mirror parity without requiring current Council root bytes")
    parser.add_argument("--report", help="write the verified result as JSON")
    parser.add_argument("--kaggle-wait-seconds", type=int, default=0,
                        help="re-read an older Kaggle archive, including an earlier capture of the same root, for up to this long")
    parser.add_argument("--publisher-report", type=Path,
                        help="when supplied, only wait if this spray run reports a Kaggle publication")
    args = parser.parse_args()
    wait = args.kaggle_wait_seconds
    if wait and args.publisher_report is not None and not kaggle_publish_accepted(args.publisher_report):
        wait = 0
    result = verify(require_live=not args.allow_stale_live_root, kaggle_wait_seconds=wait)
    body = json.dumps(result, indent=1, ensure_ascii=False) + "\n"
    if args.report:
        Path(args.report).write_text(body, encoding="utf-8")
    print(body, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
