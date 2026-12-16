#!/usr/bin/env python3
"""Publish committed evaluation mirrors with a compare-and-swap Hub commit.
Run the documented CPU qualification before --apply.

Dry-run by default. --apply needs --expected-head and a clean, committed source tree.
This does not merge a PR, deploy the website, invoke inference, or publish any measured score.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACK = "public/bench/lm-eval"
SPACE = "spaces/gspc-auto-measure"
ALIASES = {"mcp": "conformance", "oss": "openness", "prv": "provenance",
           "asi": "continuity", "det": "detector-interop", "art5": "art5-safeguard"}
SPACE_FILES = ["app.py", "measurement.py", "inference.py", "grader.py", "banks.json", "README.md", "requirements.txt"]


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def source_bytes(path, committed=False):
    raw = (ROOT / path).read_bytes()
    if committed:
        frozen = subprocess.check_output(["git", "show", f"HEAD:{path}"], cwd=ROOT)
        if raw != frozen:
            raise ValueError(f"uncommitted source bytes: {path}")
    return raw


def source_rights_report(target, manifest, committed=False):
    if target not in {"pack", "auto-measure"}:
        return None
    # Reuse the producer's offline check so a shortened manifest cannot omit a held bank.
    subprocess.run(["node", str(ROOT / "scripts/surface/build-lm-eval-tasks.mjs"), "--check"],
                   cwd=ROOT, check=True, capture_output=True, text=True)
    request = {"target": target, "manifest": manifest}
    if target == "auto-measure":
        request["space_banks"] = json.loads(source_bytes(f"{SPACE}/banks.json", committed))
    result = subprocess.run(["node", str(ROOT / "scripts/surface/evaluation-bank-rights.mjs"), "--publication-report"],
                            input=json.dumps(request), cwd=ROOT, text=True, capture_output=True)
    if result.returncode:
        raise ValueError(result.stderr.strip() or "source-rights preflight failed")
    return json.loads(result.stdout)


def privacy_preflight(payload):
    """Scan the exact outgoing bytes with the existing gate; inherit its IDs and exit semantics."""
    with tempfile.TemporaryDirectory(prefix="evaluation-publication-") as temp:
        stage = Path(temp)
        for name, raw in payload.items():
            path = Path(name)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError("unsafe publication payload path")
            destination = stage / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(raw)
        subprocess.run([sys.executable, str(ROOT / "scripts/privacy/publication_gate.py"), str(stage)],
                       cwd=ROOT, check=True)


def build_payload(target, commit, committed=False, require_publishable_rights=False):
    manifest = json.loads(source_bytes(f"{PACK}/manifest.json", committed))
    # Validate every generated input, including the Space assets, before selecting either target.
    for entry in manifest["files"]:
        if digest(source_bytes(entry["path"], committed)) != entry["sha256"]:
            raise ValueError(f"generated manifest mismatch: {entry['path']}")
    rights = source_rights_report(target, manifest, committed)
    if require_publishable_rights and rights and rights["state"] != "CONSISTENT_SOURCE_DECLARATIONS":
        raise ValueError("publication blocked: unresolved source declarations for " + ", ".join(rights["unresolved"]))
    if target == "pack":
        # Export only generated, hash-checked paths; an unrelated local file is not an input.
        files = {entry["path"][len(PACK) + 1:]: source_bytes(entry["path"], committed)
                 for entry in manifest["files"] if entry["path"].startswith(PACK + "/")}
        files["manifest.json"] = source_bytes(f"{PACK}/manifest.json", committed)
        payload = {f"lm-eval/{path}": raw for path, raw in files.items()}
        payload["README.md"] = files["README.md"]
        for old, axis in ALIASES.items():
            payload[f"tasks/gspc_{old}.yaml"] = (
                f"# Compatibility alias generated from the canonical pack.\n"
                f"include: ../lm-eval/{axis}/{axis}.yaml\ntask: gspc_{old}\n").encode()
        payload["tasks/utils.py"] = b'''"""Deprecated entry point; delegate Dataset filtering to the canonical pack."""
import importlib.util
from pathlib import Path
_path = Path(__file__).resolve().parents[1] / "lm-eval/provenance/utils.py"
_spec = importlib.util.spec_from_file_location("gspc_legacy_filter", _path)
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)
filter_canaries = _module.process_docs
'''
    elif target == "auto-measure":
        paths = SPACE_FILES + [entry["path"][len(SPACE) + 1:] for entry in manifest["files"]
                               if entry["path"].startswith(SPACE + "/banks/") and entry["path"].endswith(".jsonl")]
        payload = {path: source_bytes(f"{SPACE}/{path}", committed) for path in paths}
        payload["README.md"] = payload["README.md"].replace(b"/tree/master/spaces/gspc-auto-measure",
            f"/tree/{commit}/spaces/gspc-auto-measure".encode())
    elif target == "results-card":
        payload = {"README.md": source_bytes(f"{SPACE}/RESULTS-README.md", committed).replace(
            b"/blob/master/scripts/surface/", f"/blob/{commit}/scripts/surface/".encode())}
    else:
        raise ValueError(f"unsupported publication target: {target}")
    release = {"schema": "csoai.evaluation-source/1", "repository": "CSOAI-ORG/councilof-ai",
               "commit": commit, "target": target, "producer": "scripts/surface/publish-hf-evaluation.py",
               "files": {path: digest(raw) for path, raw in sorted(payload.items())},
               "publisher_model_calls": 0, "writes_board": False}
    if rights is not None:
        release["source_rights"] = rights
    payload["SOURCE_REVISION.json"] = (json.dumps(release, indent=2, sort_keys=True) + "\n").encode()
    return payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=["pack", "auto-measure", "results-card"], required=True)
    parser.add_argument("--expected-head")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args()
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if args.apply and not args.expected_head:
        parser.error("--apply requires --expected-head from a fresh Hub read")
    if args.apply:
        for producer in ["scripts/surface/publish-hf-evaluation.py", "scripts/surface/build-lm-eval-tasks.mjs",
                         "scripts/surface/evaluation-bank-rights.mjs",
                         "scripts/privacy/publication_gate.py", "scripts/privacy/test_outside_email_addresses.py",
                         "scripts/privacy/outside-email-allowlist.txt", "scripts/privacy/iana-tlds.txt",
                         "harness/gspc-top100/mill_hub_queue.py"]:
            source_bytes(producer, committed=True)
        subprocess.run(["node", "scripts/surface/build-lm-eval-tasks.mjs", "--check"], cwd=ROOT, check=True)
    payload = build_payload(args.target, commit, committed=args.apply, require_publishable_rights=args.apply)
    repo, kind = {"pack": ("csoai/gspc-lm-eval-tasks", "dataset"),
                  "auto-measure": ("csoai/gspc-auto-measure", "space"),
                  "results-card": ("csoai/gspc-auto-measure-results", "dataset")}[args.target]
    plan = {"repo": repo, "type": kind, "source_commit": commit, "files": len(payload),
            "bytes": sum(map(len, payload.values())), "apply": args.apply}
    rights = json.loads(payload["SOURCE_REVISION.json"]).get("source_rights")
    if rights is not None:
        plan["source_rights"] = rights
    if not args.apply:
        print(json.dumps(plan))
        return
    privacy_preflight(payload)
    from huggingface_hub import HfApi, CommitOperationAdd, hf_hub_download
    api = HfApi()
    identity = api.whoami()
    if not any(org.get("name") == "csoai" for org in identity.get("orgs", [])):
        raise PermissionError("authenticated account is not a csoai organization member")
    info = api.repo_info(repo, repo_type=kind)
    if info.sha != args.expected_head:
        raise ValueError("Hub head moved; read and review the new revision before publishing")
    if info.private:
        raise ValueError("expected public mirror; refusing visibility/source mismatch")
    result = api.create_commit(repo_id=repo, repo_type=kind, parent_commit=args.expected_head,
        commit_message=f"Mirror evaluation contracts from Council source {commit[:12]}",
        operations=[CommitOperationAdd(path_in_repo=path, path_or_fileobj=raw) for path, raw in sorted(payload.items())])
    verified = 0
    for path, expected in payload.items():
        actual = Path(hf_hub_download(repo, path, repo_type=kind, revision=result.oid)).read_bytes()
        if digest(actual) != digest(expected):
            raise ValueError(f"published byte mismatch at {path}")
        verified += 1
    receipt = {**plan, "previous_hub_commit": args.expected_head, "hub_commit": result.oid,
               "hub_url": result.commit_url, "verified_files": verified, "model_calls": 0, "writes_board": False}
    if args.receipt:
        args.receipt.parent.mkdir(parents=True, exist_ok=True)
        args.receipt.write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
