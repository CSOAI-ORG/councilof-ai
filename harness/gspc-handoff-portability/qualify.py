#!/usr/bin/env python3
"""Exercise a pinned OpenShift artifact in local Cloudflare workerd and simulated R2."""

import base64
import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

HERE = Path(__file__).resolve().parent
PROOF = json.loads((HERE / "proof.json").read_text())
BUCKET = "gspc-handoff-portability-local"
ROUTE = "/evidence/sha256/" + PROOF["sha256"]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fetch(url, method="GET"):
    try:
        response = urllib.request.urlopen(urllib.request.Request(url, method=method), timeout=2)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        return response.status, response.headers, response.read()


def rejection(status, headers, body, expected_status, expected_code):
    require(status == expected_status, f"{expected_code}: got HTTP {status}")
    require(json.loads(body) == {"code": expected_code}, f"{expected_code}: unexpected body")
    require(headers.get("Cache-Control") == "no-store", f"{expected_code}: unexpected cache policy")
    require(headers.get("Content-Digest") is None, f"{expected_code}: emitted a digest")


def qualify_scenario(name, seed, expected, evidence):
    with tempfile.TemporaryDirectory(prefix="gspc-edge-") as tmp:
        root = Path(tmp)
        state = root / "state"
        env = {**os.environ, "CI": "1", "WRANGLER_SEND_METRICS": "false"}
        if seed is not None:
            seed_path = root / "seed.json"
            seed_path.write_bytes(seed)
            subprocess.run(
                ["wrangler", "r2", "object", "put", f"{BUCKET}/sha256/{PROOF['sha256']}",
                 "--local", "--persist-to", str(state), "--file", str(seed_path)],
                cwd=HERE, env=env, check=True, capture_output=True, timeout=60,
            )
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        origin = f"http://127.0.0.1:{port}"
        with (root / "wrangler.log").open("w+") as log:
            server = subprocess.Popen(
                ["wrangler", "dev", "--local", "--ip", "127.0.0.1", "--port", str(port),
                 "--persist-to", str(state), "--inspector-port", "0"],
                cwd=HERE, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
            )
            try:
                deadline = time.monotonic() + 30
                while True:
                    try:
                        status, headers, body = fetch(origin + ROUTE)
                        break
                    except (OSError, urllib.error.URLError):
                        if server.poll() is not None or time.monotonic() > deadline:
                            log.seek(0)
                            raise RuntimeError(log.read())
                        time.sleep(0.2)
                if expected:
                    rejection(status, headers, body, *expected)
                    return {name: status}
                require(status == 200 and body == evidence, "Served bytes differ from OpenShift")
                digest = base64.b64encode(hashlib.sha256(evidence).digest()).decode()
                require(headers.get("Content-Digest") == f"sha-256=:{digest}:", "Wrong digest header")
                require(headers.get("X-Evidence-Authority") == "READ_ONLY_REVIEW_PROPOSALS",
                        "Unexpected authority header")
                require(headers.get("Cache-Control") == "no-store", "Unexpected cache policy")
                outcomes = {name: status}
                for check, url, method, wanted, code in (
                    ("unknown_pin", origin + "/evidence/sha256/" + "f" * 64, "GET", 404, "EVIDENCE_UNKNOWN"),
                    ("query_variant", origin + ROUTE + "?latest=1", "GET", 404, "EVIDENCE_UNKNOWN"),
                    ("write_refused", origin + ROUTE, "PUT", 405, "METHOD_NOT_ALLOWED"),
                ):
                    actual, check_headers, check_body = fetch(url, method)
                    rejection(actual, check_headers, check_body, wanted, code)
                    outcomes[check] = actual
                return outcomes
            finally:
                if server.poll() is None:
                    os.killpg(server.pid, signal.SIGTERM)
                    try:
                        server.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        os.killpg(server.pid, signal.SIGKILL)
                        server.wait(timeout=5)


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 qualify.py <raw OpenShift stdout path>")
    evidence = Path(sys.argv[1]).read_bytes()
    require(hashlib.sha256(evidence).hexdigest() == PROOF["sha256"], "Unexpected source artifact SHA-256")
    report = json.loads(evidence)
    require(report.get("authority") == "READ_ONLY_REVIEW_PROPOSALS"
            and report.get("publication_state") == "UNSIGNED", "Unexpected source authority")
    alternate = dict(report, publication_state="SIGNED")
    scenarios = (
        ("verified_exact_bytes", evidence, None),
        ("missing_object", None, (503, "EVIDENCE_MISSING")),
        ("altered_object", json.dumps(alternate).encode(), (502, "EVIDENCE_DIGEST_MISMATCH")),
        ("oversized_object", b"x" * 16_385, (502, "EVIDENCE_TOO_LARGE")),
    )
    outcomes = {}
    for name, seed, expected in scenarios:
        outcomes.update(qualify_scenario(name, seed, expected, evidence))
    print(json.dumps({
        "source_sha256": PROOF["sha256"],
        "source_bytes": len(evidence),
        "openshift_job": PROOF["openshift_job"],
        "wrangler_version": subprocess.check_output(["wrangler", "--version"], text=True).strip(),
        "runtime": "local Cloudflare workerd with simulated R2",
        "observed_http_status": outcomes,
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
