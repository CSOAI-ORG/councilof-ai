"""Shared helpers for the CSOAI Red Hat / Podman lab. Measurement lab only: we measure, we do not certify."""
from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.request
from pathlib import Path

DATA = Path(os.environ.get("LAB_DATA", "/data"))
TEST_DID = "did:web:lab.invalid"
TEST_KID = TEST_DID + "#card-attestation-TEST"
TEST_LABEL = "TEST - local lab key. Not official CSOAI output. Not a certification."


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def log(service: str, msg: str) -> None:
    print(f"{now()} [{service}] {msg}", flush=True)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2))
    tmp.replace(path)


def http_json(url: str, payload=None, timeout: float = 600):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def source_revision() -> str:
    try:
        return Path("/opt/lab/SOURCE_REVISION").read_text().strip()
    except OSError:
        return "unknown"
