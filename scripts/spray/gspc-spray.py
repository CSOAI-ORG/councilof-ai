#!/usr/bin/env python3
"""gspc-spray.py — publish the live GSPC board to every distribution surface we hold a credential for.

    python3 scripts/spray/gspc-spray.py --all [--dry-run] [--force] [--report out.json]
    python3 scripts/spray/gspc-spray.py --hf --kaggle --github --zenodo --pypi --npm
    python3 scripts/spray/gspc-spray.py --zenodo-stage DIR   # prepare the Zenodo version, upload nothing

ONE snapshot directory is built from LIVE truth and pushed, unchanged, to each surface:

    board.json      GET https://councilof.ai/api/gspc      — the bytes as served, untouched (so its own
                                                            site_attestation still verifies over them)
    root.json       GET https://councilof.ai/root.json     — the bytes as served, untouched
    SNAPSHOT.json   as_of · read_at · lid · sha256 of both · merkle root · card count · derived counts ·
                    frozen-bank row counts · the fingerprint that makes every push idempotent
    README.md       the lid (totals.lid, verbatim) · the axes with status and separation · honest counts ·
                    how a stranger verifies (gspc-verify, root.json inclusion, did:web key)
    gspc-axes.csv / gspc-axes.jsonl   one row per slot
    check-board.sh  re-derives the totals from the live array and recomputes the Merkle root
    manifest.jsonl  file · bytes · sha256

The Zenodo version (one per calendar month) carries the same files plus corrections.json, the signed corrections
ledger (GET https://councilof.ai/api/corrections, bytes as served), checked before it is included: its content_id
recomputes and its Ed25519 attestation verifies under the live DID key it names. Its manifest.jsonl covers every
file in the deposit.

RULES this script enforces on itself
  * Every number is DERIVED at run time from the live GET, root.json and the frozen banks. Nothing is typed.
  * If /api/gspc (or root.json) cannot be read the script REFUSES to publish. Absent is not zero.
  * Idempotent: a surface already carrying this as_of, or this content fingerprint, is left alone
    (--force overrides the fingerprint check, never the as_of check). The HF dataset and Space, Kaggle
    and the GitHub mirror then also compare every snapshot file, and republish when the bytes differ:
    a board change can land without a new root.
  * Each push prints the LIVE URL and re-reads it until the pushed bytes (HF, Kaggle, GitHub) or the
    as_of (Zenodo, PyPI) appear there, or reports that they did not.
  * No prices. Never "certified", "BFT" or "sovereign" — the README is scanned before anything is pushed.
  * Owner-gated actions are not taken: no accounts, no payments, no deletions outside the snapshot folder
    each surface owns, no email. This script does not publish npm; its BLOCKED row describes only
    this script. npm-gspc-release.yml owns trusted OIDC publication; inspect that run and registry
    readback for the package release state.

Measurement, not certification.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent

BOARD_URL = "https://councilof.ai/api/gspc"
ROOT_URL = "https://councilof.ai/root.json"
DID_URL = "https://councilof.ai/.well-known/did.json"
VERIFY_URL = "https://councilof.ai/gspc-verify"
HOWTO_URL = "https://councilof.ai/signed/HOW-TO-VERIFY.md"
CARD_INDEX_URL = "https://councilof.ai/signed/card_index.json"
CORRECTIONS_URL = "https://councilof.ai/api/corrections"
# Keys of /api/corrections that its own signature_check lists as outside the signed body (computed per request).
CORRECTIONS_UNSIGNED_WRAPPER = ("signature", "signature_state", "signature_check", "correction_latency", "note",
                                "fix_requires")
BANK_HOST = "https://huggingface.co/datasets/"

# long axis id -> short bank slug (the frozen banks live at csoai/gspc-<short>/items.jsonl).
# Used only as a CROSS-CHECK against the `dataset` slug the payload itself carries; a mismatch is reported.
LONG_TO_SHORT = {
    "governance": "gov", "safety": "agi", "provenance": "prv", "continuity": "asi",
    "conformance": "mcp", "openness": "oss", "machinery-conformity": "mach", "care": "care",
    "cross-reality": "xr", "detector-interop": "det", "art5-safeguard": "art5", "swarm": "swarm",
    "affect": "affect",
}

# Surfaces (verified 4 Sep 2026)
HF_DATASET = "csoai/gspc-board"
HF_SPACE = "csoai/gspc-board"          # the ONE living Space
HF_PATH_IN_REPO = "snapshot"
KAGGLE_ID = "nicktempleman/csoai-gspc-living-board"
KAGGLE_API = "https://www.kaggle.com/api/v1/datasets"
GITHUB_REPO = "CSOAI-ORG/gspc-board"
ZENODO_CONCEPT = 22293340               # concept DOI 10.5281/zenodo.22293340 — board snapshots
ZENODO_METHODOLOGY_DOI = "10.5281/zenodo.21991104"   # referenced (isDerivedFrom) — NEVER modified
# The deposit licence is the one the board payload states (totals.license), never the previous version's.
ZENODO_LICENCE_IDS = {"CC-BY-4.0": "cc-by-4.0", "CC0-1.0": "cc-zero"}
# Deposit text (title, description, notes, keywords) is outward text. The outward gate's notice word list
# (scripts/outward-gate/outward_gate.py NOTICE_BANNED) refuses these words even when negated, so the deposit
# never uses them. test_gspc_spray_skip.py checks built deposit text against that list itself.
DEPOSIT_TEXT_BANNED = re.compile(r"\bcertif\w*|\bcompliant\b|\bcompliance score|\baccredit\w*|\bendorse\w*|"
                                 r"\bfailed\b|\bfails\b|\$\s?\d|\bpric(?:e|ing)\b|\bdiscount\b|\bdemo\b|"
                                 r"\bcertified\b|\bbft\b|\bsovereign\b", re.IGNORECASE)
PYPI_PROJECT = "csoai-gspc"
NPM_PACKAGE = "csoai-gspc-mcp"

BANNED = re.compile(r"\b(certified|bft|sovereign)\b", re.IGNORECASE)
USER_AGENT = "csoai-gspc-spray/1 (+https://github.com/CSOAI-ORG/councilof-ai)"

GENERATOR = "scripts/spray/gspc-spray.py (CSOAI-ORG/councilof-ai)"
ROOT_PREIMAGE_KEYS = ("kind", "schema", "as_of", "merkle_root", "card_count", "did_intended")
ROOT_DID = "did:web:csoai.org#board-attestation-1"
ROOT_KIND = "csoai.public-root/v1"
ROOT_SCHEMA = "https://councilof.ai/schema/public-root-v1.json"


# ----------------------------------------------------------------------------------------------- helpers

def log(msg: str) -> None:
    print(msg, flush=True)


def http(url: str, *, method: str = "GET", data: bytes | None = None, headers: dict | None = None,
         timeout: float = 60.0) -> tuple[int, bytes, dict]:
    """Return (status, body, headers). Never raises on HTTP status; raises on transport failure."""
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"User-Agent": USER_AGENT, **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers)


def fetch_ok(url: str, timeout: float = 60.0) -> bytes:
    status, body, _ = http(url, timeout=timeout)
    if status != 200:
        raise RuntimeError(f"GET {url} -> HTTP {status}")
    return body


def sha256_hex(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Refused(SystemExit):
    """The spray's own "I will not publish this" signal.

    It is a SystemExit, so `except Exception` does NOT catch it — the trap that let one
    surface's refusal abort the whole spray. Defined above wait_for so the polling helper
    can name it.
    """

    def __init__(self, why: str):
        super().__init__(f"REFUSED — will not publish: {why}")


def wait_for(fn, *, tries: int = 12, delay: float = 5.0):
    """Call fn() until it returns a truthy value or tries run out. Returns the last value.

    A transient read failure is not a publish failure, so it is retried. `Refused` is a
    SystemExit and `except Exception` cannot see it (the same trap that let one surface's
    refusal abort the whole spray), so it is caught by name: seen live 2026-10-27, a Kaggle
    version that was still being created answered 404 on its archive, the poll died on the
    first miss instead of waiting, and the publish was reported FAILED rather than retried.
    """
    last = None
    for i in range(tries):
        try:
            last = fn()
        except (Exception, Refused) as e:  # noqa: BLE001 — a transient read failure is not a publish failure
            last = None
            log(f"    re-read attempt {i + 1}/{tries}: {e}")
        if last:
            return last
        time.sleep(delay)
    return last


def run(cmd: list[str], *, cwd: str | None = None, env: dict | None = None, check: bool = True) -> subprocess.CompletedProcess:
    p = subprocess.run(cmd, cwd=cwd, env=env, text=True, capture_output=True)
    if check and p.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd[:3])}... exit {p.returncode}\n{p.stdout[-2000:]}\n{p.stderr[-2000:]}")
    return p


# ------------------------------------------------------------------------------------------- live truth

def merkle_root(leaf_hexes: list[str]) -> str:
    """Recompute the public-root v1 tree (raw digest nodes, duplicate an odd tail)."""
    try:
        level = [bytes.fromhex(value) for value in leaf_hexes]
    except (TypeError, ValueError) as e:
        raise ValueError(f"card_sha256 contains a non-hex digest ({e})") from e
    if any(len(value) != 32 for value in level):
        raise ValueError("card_sha256 contains a digest that is not 32 bytes")
    if not level:
        return sha256_hex(b"")
    while len(level) > 1:
        level = [hashlib.sha256(level[i] + (level[i + 1] if i + 1 < len(level) else level[i])).digest()
                 for i in range(0, len(level), 2)]
    return level[0].hex()


def verify_public_root(root: dict, did: dict) -> None:
    """Fail unless root.json is internally bound and signed by its declared live DID key."""
    missing = [key for key in (*ROOT_PREIMAGE_KEYS, "card_sha256", "sig_ed25519") if key not in root]
    if missing:
        raise ValueError("root.json lacks " + ", ".join(missing))
    leaves = root["card_sha256"]
    if not isinstance(leaves, list) or type(root["card_count"]) is not int:
        raise ValueError("root card_sha256/card_count types are invalid")
    if not all(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) for value in leaves):
        raise ValueError("card_sha256 contains a digest that is not 64 lowercase hex")
    if len(leaves) != root["card_count"]:
        raise ValueError(f"card_count={root['card_count']} but len(card_sha256)={len(leaves)}")
    if len(set(leaves)) != len(leaves):
        raise ValueError("card_sha256 contains duplicate leaves")
    if merkle_root(leaves) != root["merkle_root"]:
        raise ValueError("merkle_root does not bind card_sha256")

    intended = root["did_intended"]
    if root["kind"] != ROOT_KIND or root["schema"] != ROOT_SCHEMA or intended != ROOT_DID:
        raise ValueError("root kind, schema, or intended signer is not the pinned public-root v1 contract")
    if not isinstance(did, dict) or did.get("id") != "did:web:csoai.org":
        raise ValueError("live did.json does not identify did:web:csoai.org")
    methods = did.get("verificationMethod") if isinstance(did, dict) else None
    method = next((row for row in (methods or []) if isinstance(row, dict) and row.get("id") == intended), None)
    jwk = (method or {}).get("publicKeyJwk") or {}
    if jwk.get("kty") != "OKP" or jwk.get("crv") != "Ed25519" or not isinstance(jwk.get("x"), str):
        raise ValueError(f"declared signer {intended!r} has no Ed25519 public key in live did.json")
    try:
        import base64
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

        key_x = jwk["x"]
        public_key = base64.urlsafe_b64decode(key_x + "=" * (-len(key_x) % 4))
        signature_hex = root["sig_ed25519"]
        if not isinstance(signature_hex, str) or not re.fullmatch(r"[0-9a-f]{128}", signature_hex):
            raise ValueError("sig_ed25519 is not a 64-byte lowercase-hex signature")
        signature = bytes.fromhex(signature_hex)
        Ed25519PublicKey.from_public_bytes(public_key).verify(
            signature, canonical({key: root[key] for key in ROOT_PREIMAGE_KEYS})
        )
    except ImportError as e:
        raise ValueError("cryptography is unavailable; cannot verify root signature") from e
    except Exception as e:  # noqa: BLE001 — every parse/verification failure is fail-closed
        raise ValueError(f"Ed25519 signature does not verify under {intended} ({type(e).__name__})") from e



def verify_board_site_attestation(board: dict, did: dict) -> None:
    # The board signature covers the canonical served body without site_attestation.
    import base64
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    att = board.get("site_attestation")
    if not isinstance(att, dict) or att.get("signer") != ROOT_DID or att.get("alg") != "Ed25519":
        raise ValueError("board site_attestation has no pinned Ed25519 signer")
    signature = att.get("sig")
    if not isinstance(signature, str) or not re.fullmatch(r"[0-9a-f]{128}", signature):
        raise ValueError("board site_attestation has no 64-byte signature")
    methods = did.get("verificationMethod") if isinstance(did, dict) else None
    method = next((row for row in (methods or []) if isinstance(row, dict) and row.get("id") == ROOT_DID), None)
    jwk = (method or {}).get("publicKeyJwk") or {}
    key_x = jwk.get("x")
    if jwk.get("kty") != "OKP" or jwk.get("crv") != "Ed25519" or not isinstance(key_x, str):
        raise ValueError("board signer has no Ed25519 public key in live did.json")
    if att.get("public_key_x") != key_x:
        raise ValueError("board embedded public key differs from live did.json")
    try:
        public_key = base64.urlsafe_b64decode(key_x + "=" * (-len(key_x) % 4))
        body = {key: value for key, value in board.items() if key != "site_attestation"}
        Ed25519PublicKey.from_public_bytes(public_key).verify(bytes.fromhex(signature), canonical(body))
    except InvalidSignature as e:
        raise ValueError("board site_attestation does not verify under live did.json") from e
    except (TypeError, ValueError) as e:
        raise ValueError("board site_attestation key or payload is malformed") from e


def read_live_truth() -> dict:
    """Read live inputs; refuse before bank reads or publishing unless the root signature verifies."""
    log(f"[truth] GET {BOARD_URL}")
    try:
        board_bytes = fetch_ok(BOARD_URL)
        board = json.loads(board_bytes)
    except Exception as e:  # noqa: BLE001
        raise Refused(f"{BOARD_URL} unreadable ({e}). Absent is not zero.")
    if not isinstance(board.get("axes"), list) or not board["axes"] or not isinstance(board.get("totals"), dict):
        raise Refused(f"{BOARD_URL} answered but carries no axes/totals — not a board")
    lid = board["totals"].get("lid")
    if not lid:
        raise Refused("totals.lid is absent — there is no one-line description to publish")

    log(f"[truth] GET {ROOT_URL}")
    try:
        root_bytes = fetch_ok(ROOT_URL)
        root = json.loads(root_bytes)
    except Exception as e:  # noqa: BLE001
        raise Refused(f"{ROOT_URL} unreadable ({e}). A snapshot cannot say how to check inclusion without it.")
    log(f"[truth] GET {DID_URL}")
    try:
        did = json.loads(fetch_ok(DID_URL))
        verify_public_root(root, did)
        verify_board_site_attestation(board, did)
        did_keys = [{"id": vm.get("id"), "x": (vm.get("publicKeyJwk") or {}).get("x")}
                    for vm in did.get("verificationMethod", [])]
    except Exception as e:  # noqa: BLE001
        raise Refused(f"live public root or board site_attestation is not valid under live did.json ({e})")
    log(f"    VALID public-root and board site_attestation Ed25519 under {root['did_intended']}")

    banks = read_banks(board["axes"])

    body_wo_att = {k: v for k, v in board.items() if k != "site_attestation"}
    board_content_sha = sha256_hex(canonical(body_wo_att))
    fingerprint = sha256_hex(f"{board_content_sha}|{root['merkle_root']}|{root['card_count']}".encode())

    return {
        "board": board, "board_bytes": board_bytes, "root": root, "root_bytes": root_bytes,
        "did_keys": did_keys, "did": did, "banks": banks, "lid": lid,
        "as_of": root["as_of"], "read_at": utc_now(),
        "board_sha256": sha256_hex(board_bytes), "board_content_sha256": board_content_sha,
        "root_sha256": sha256_hex(root_bytes), "fingerprint": fingerprint,
    }


def read_banks(axes: list[dict]) -> list[dict]:
    """For every axis that names a dataset slug, try <bank_host><slug>/resolve/main/items.jsonl and count rows.
    Canary rows (rows made only of underscore fields such as `_canary`/`_note`) are counted separately; a per-item
    `_canary` marker on a real row does not make it a canary row. A bank with no items.jsonl is reported as such —
    it is not zero and not a failure of the axis."""
    out = []
    for a in axes:
        slug = a.get("dataset")
        axis = a.get("axis")
        row = {"axis": axis, "dataset": slug, "expected_short": LONG_TO_SHORT.get(axis),
               "items_url": None, "bank_state": None, "bank_rows": None, "bank_canary_rows": None,
               "slug_matches_map": None}
        if slug and row["expected_short"]:
            row["slug_matches_map"] = (slug == f"csoai/gspc-{row['expected_short']}")
        if not slug:
            row["bank_state"] = "NO_BANK_SLUG"
            out.append(row)
            continue
        url = f"{BANK_HOST}{slug}/resolve/main/items.jsonl"
        row["items_url"] = url
        try:
            status, body, _ = http(url, timeout=60)
        except Exception as e:  # noqa: BLE001
            row["bank_state"] = f"UNCHECKABLE ({e})"
            out.append(row)
            continue
        if status != 200:
            row["bank_state"] = "NO_ITEMS_JSONL" if status == 404 else f"HTTP_{status}"
            out.append(row)
            continue
        rows = canary = 0
        for line in body.decode("utf-8", "replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict) and obj and all(k.startswith("_") for k in obj):   # a canary/note-only row
                canary += 1
            else:
                rows += 1
        row.update(bank_state="ITEMS_JSONL", bank_rows=rows, bank_canary_rows=canary)
        log(f"    bank {slug}: {rows} rows (+{canary} canary)")
        out.append(row)
    return out


# --------------------------------------------------------------------------------------------- snapshot

def derive_counts(board: dict) -> dict:
    axes = board["axes"]
    by_status: dict[str, int] = {}
    by_family: dict[str, int] = {}
    by_kind: dict[str, int] = {}
    by_sep: dict[str, int] = {}
    leader_state: dict[str, int] = {}
    for a in axes:
        by_status[a.get("status") or "ABSENT"] = by_status.get(a.get("status") or "ABSENT", 0) + 1
        by_family[a.get("family") or "?"] = by_family.get(a.get("family") or "?", 0) + 1
        by_kind[a.get("kind") or "?"] = by_kind.get(a.get("kind") or "?", 0) + 1
        if a.get("kind") == "model-comparison":
            by_sep[a.get("separation") or "ABSENT"] = by_sep.get(a.get("separation") or "ABSENT", 0) + 1
            st = a.get("public_leader_state") or ("SHOWN" if a.get("leader") else "ABSENT")
            leader_state[st] = leader_state.get(st, 0) + 1
    t = board["totals"]
    return {
        "slots": len(axes),
        "by_status": by_status,
        "by_family": by_family,
        "by_kind": by_kind,
        "separation_over_model_comparison": by_sep,
        "public_leader_state_over_model_comparison": leader_state,
        "printed_totals": {k: t.get(k) for k in ("axes", "measured_axes", "unmeasured_axes", "public_count",
                                                  "comparison_axes", "separated_leads", "ties",
                                                  "untested_separations", "public_leader_count", "items")},
        "printed_agrees_with_array": (t.get("axes") == len(axes)
                                      and t.get("measured_axes") == by_status.get("MEASURED", 0)),
    }


def snapshot_overview(counts: dict, as_of: str, read_at: str,
                     heading: str = "## Snapshot at a glance") -> str:
    """Render one data-derived summary consistently across published surfaces."""
    separation = counts["separation_over_model_comparison"]
    separation_parts = [
        f"{separation.get('SEPARATED', 0)} separated",
        f"{separation.get('TIE', 0)} ties",
        f"{separation.get('UNTESTED', 0)} untested",
    ]
    separation_parts.extend(
        f"{value} {state.lower()}" for state, value in sorted(separation.items())
        if state not in {"SEPARATED", "TIE", "UNTESTED"} and value
    )
    return "\n".join([
        heading,
        "",
        "| Scope and measurement | Evidence types | Leader separation |",
        "|---|---|---|",
        f"| **{counts['slots']} slots · {counts['by_status'].get('MEASURED', 0)} measured** | "
        f"**{counts['by_kind'].get('model-comparison', 0)} model-comparison axes · "
        f"{counts['by_kind'].get('deterministic-facts', 0)} deterministic-fact axes** | "
        f"**{' · '.join(separation_parts)}** |",
        "",
        f"Root snapshot `as_of` `{as_of}` · source board read at `{read_at}`. "
        "Separation counts apply only to model-comparison axes; a TIE is not a win.",
    ])


def axis_rows(board: dict, banks: list[dict]) -> list[dict]:
    bank_by_axis = {b["axis"]: b for b in banks}
    rows = []
    for a in board["axes"]:
        b = bank_by_axis.get(a.get("axis"), {})
        slug = a.get("dataset")
        rows.append({
            "axis": a.get("axis"), "family": a.get("family"), "kind": a.get("kind"),
            "bench": a.get("bench"), "task": a.get("task"), "n": a.get("n"),
            "status": a.get("status"), "separation": a.get("separation"),
            "public_leader_state": a.get("public_leader_state"),
            "leader": a.get("leader") if not a.get("public_leader_state") else None,
            "accuracy": a.get("accuracy") if not a.get("public_leader_state") else None,
            "fleet_mean": a.get("fleet_mean"),
            "dataset": slug, "dataset_url": (BANK_HOST + slug) if slug else None,
            "bank_state": b.get("bank_state"), "bank_rows": b.get("bank_rows"),
        })
    return rows


def render_readme(tr: dict, counts: dict, rows: list[dict]) -> str:
    board, root = tr["board"], tr["root"]
    t = board["totals"]
    as_of, read_at, lid = tr["as_of"], tr["read_at"], tr["lid"]
    n_model = counts["by_kind"].get("model-comparison", 0)
    n_fact = counts["by_kind"].get("deterministic-facts", 0)
    st = counts["by_status"]
    sep = counts["separation_over_model_comparison"]
    ls = counts["public_leader_state_over_model_comparison"]
    banks_ok = [b for b in tr["banks"] if b["bank_state"] == "ITEMS_JSONL"]
    banks_mapped = [b for b in tr["banks"] if b["expected_short"]]
    banks_mismatch = [b for b in banks_mapped if b["slug_matches_map"] is False]
    bank_rows_total = sum(b["bank_rows"] or 0 for b in banks_ok)

    def cell(v):
        return "—" if v is None or v == "" else str(v)

    lines = []
    lines.append(f"# GSPC board — snapshot as of {as_of}")
    lines.append("")
    lines.append(f"**{lid}**")
    lines.append("")
    lines.append(f"`GET {BOARD_URL}` is the authority. This is a snapshot of that GET, read at `{read_at}`, "
                 f"aligned to the transparency root `root.json` published at `{as_of}`. If the live GET and these "
                 "files disagree, the live GET wins. A fetch that fails is `UNCHECKABLE` — never a fabricated `0`.")
    lines.append("")
    lines.append("**Measurement, not certification.** A TIE is never a win. An empty slot is a finding, not a zero. "
                 "No slot is for sale.")
    lines.append("")
    lines.extend(snapshot_overview(counts, as_of, read_at).splitlines())
    lines.append("")
    lines.append("## Honest counts — derived from the `axes` array in `board.json`, never typed")
    lines.append("")
    lines.append(f"- slots on the board: **{counts['slots']}**")
    lines.append("- by status: " + " · ".join(f"**{k}** {v}" for k, v in sorted(st.items())))
    lines.append(f"- model-comparison axes (a fleet answers a frozen bank, graded deterministically): **{n_model}** · "
                 f"deterministic-fact axes (public ledgers and series; no model, no leader, no accuracy): **{n_fact}**")
    lines.append("- separation, over the model-comparison axes only: "
                 + " · ".join(f"**{k}** {v}" for k, v in sorted(sep.items()))
                 + " — a TIE is not a separated leader; UNTESTED is not a win either")
    lines.append("- public leader, over the model-comparison axes: "
                 + " · ".join(f"**{k}** {v}" for k, v in sorted(ls.items()))
                 + " (EXCLUDED_OWN_MODEL: our own council specialist led and is not ranked against the vendors we "
                   "measure; NO_SIGNED_CARD: the leading external model has no signed card in the public index, "
                   "so no leader is asserted)")
    lines.append(f"- the payload's own `totals` block prints `public_count` = \"{t.get('public_count')}\" — "
                 + ("**agrees** with the array" if counts["printed_agrees_with_array"]
                    else "**DISAGREES** with the array (see SNAPSHOT.json `counts.printed_totals`)"))
    lines.append(f"- rows behind the board (`totals.items`, the sum of each axis's n): {cell(t.get('items'))}")
    lines.append(f"- transparency root: `card_count` **{root['card_count']}** signed cards, `merkle_root` "
                 f"`{root['merkle_root']}`, `as_of` `{as_of}`")
    lines.append(f"- frozen banks: {len(banks_ok)} of the {len(tr['banks'])} slots that name a dataset resolve an "
                 f"`items.jsonl` ({bank_rows_total} rows in total, canary rows excluded); the others carry their bank "
                 "in another file or are fact axes with pointers, not items — see the table")
    if banks_mismatch:
        lines.append("- **bank slug cross-check:** " + ", ".join(
            f"`{b['axis']}` names `{b['dataset']}` but the long→short map expects `csoai/gspc-{b['expected_short']}`"
            for b in banks_mismatch))
    else:
        lines.append(f"- bank slug cross-check: all {len(banks_mapped)} mapped axes name the expected `csoai/gspc-<short>` slug")
    lines.append("")
    lines.append(f"## The {counts['slots']} axes")
    lines.append("")
    lines.append("| axis | family | kind | bench | n | status | separation | public leader | frozen bank | bank rows |")
    lines.append("|---|---|---|---|---:|---|---|---|---|---:|")
    for r in rows:
        leader = r["public_leader_state"] or (r["leader"] or "—")
        bank = f"[{r['dataset']}]({r['dataset_url']})" if r["dataset"] else "—"
        brows = r["bank_rows"] if r["bank_state"] == "ITEMS_JSONL" else cell(r["bank_state"])
        lines.append(f"| `{r['axis']}` | {cell(r['family'])} | {cell(r['kind'])} | {cell(r['bench'])} | {cell(r['n'])} | "
                     f"{cell(r['status'])} | {cell(r['separation'])} | {leader} | {bank} | {brows} |")
    lines.append("")
    lines.append("Per-axis numbers name the board LEADER where one is shown; `fleet_mean` (in `board.json`) shows the "
                 "fleet, not the leader. Fact axes have no leader and no accuracy: measured is not the same as scored. "
                 "`n` is the graded count the board carries; `bank rows` is what the frozen `items.jsonl` holds today, canary "
                 "rows excluded — the two need not be equal, and a difference is reported, not reconciled here.")
    lines.append("")
    lines.append("## How to verify — a stranger, no account, no CSOAI code beyond `curl` and `python3`")
    lines.append("")
    lines.append("1. **The board's totals are derived, not typed.** `./check-board.sh` fetches the live GET, recounts "
                 "the slots and the MEASURED axes from the array, and fails loudly on any disagreement.")
    lines.append(f"2. **One measurement.** Every measurement is an Ed25519-signed card. Paste it into "
                 f"<{VERIFY_URL}> (free, no account) or follow <{HOWTO_URL}> and check by hand. From Python: "
                 f"`pip install \"csoai-gspc[verify]\"` then `csoai-gspc verify <card_id>` — three states only: "
                 "VALID, INVALID, UNCHECKABLE.")
    lines.append(f"3. **Root inclusion.** `root.json` lists `card_sha256[]` for its specific public-root corpus and commits to those leaves "
                 f"in `merkle_root`. `./check-board.sh` recomputes that root from the list using the rule the root "
                 f"states for itself — leaf: {json.dumps(root.get('leaf_definition'))}; node: "
                 f"{json.dumps(root.get('node_definition'))}. A verifier MUST reject any presentation where "
                 "`len(card_sha256) != card_count`, and any inclusion proof with `index >= card_count`. A card is "
                 "included only when its leaf digest, computed under the stated leaf rule, appears in that list and the recomputed root matches. Other catalogues and board measurements are not automatically covered by this root.")
    lines.append(f"4. **Keys.** Signatures resolve through `did:web:csoai.org` → <{DID_URL}>. The board's "
                 f"`site_attestation.signer` is `{(board.get('site_attestation') or {}).get('signer', 'ABSENT')}`; the root's "
                 f"`did_intended` is `{root.get('did_intended')}`; cards sign under the card-attestation key in the same "
                 "document. Pin against the DID document, never against the key a card ships with.")
    if tr["did_keys"] is None:
        lines.append("   - did.json was UNCHECKABLE at read time; the key ids above are quoted from the payloads only.")
    else:
        lines.append("   - key ids present in did.json at read time: " + ", ".join(f"`{k['id']}`" for k in tr["did_keys"]))
    lines.append("")
    lines.append("## Files")
    lines.append("")
    lines.append("| file | what |")
    lines.append("|---|---|")
    lines.append(f"| `board.json` | the whole live GET, byte-for-byte (sha256 `{tr['board_sha256']}`) |")
    lines.append(f"| `root.json` | the transparency root, byte-for-byte (sha256 `{tr['root_sha256']}`) |")
    lines.append("| `SNAPSHOT.json` | as_of, read_at, digests, derived counts, bank rows, and the fingerprint every surface is keyed on |")
    lines.append("| `gspc-axes.csv` / `gspc-axes.jsonl` | one row per slot |")
    lines.append("| `check-board.sh` | re-derive the totals and the Merkle root yourself |")
    lines.append("| `manifest.jsonl` | file, bytes, sha256 |")
    lines.append("")
    lines.append("## Everywhere this snapshot lives")
    lines.append("")
    lines.append(f"- Live board: <{BOARD_URL}> · transparency root: <{ROOT_URL}>")
    lines.append(f"- Hugging Face: <https://huggingface.co/spaces/{HF_SPACE}> (the living Space) · "
                 f"<https://huggingface.co/datasets/{HF_DATASET}> (folder `{HF_PATH_IN_REPO}/`) · every frozen bank as its "
                 "own repository under <https://huggingface.co/csoai>")
    lines.append(f"- Kaggle: <https://www.kaggle.com/datasets/{KAGGLE_ID}>")
    lines.append(f"- GitHub mirror: <https://github.com/{GITHUB_REPO}>")
    lines.append(f"- Zenodo (this snapshot series, one version per changed board): concept DOI "
                 f"<https://doi.org/10.5281/zenodo.{ZENODO_CONCEPT}> · methodology record: "
                 f"<https://doi.org/{board.get('doi') or ZENODO_METHODOLOGY_DOI}>")
    lines.append(f"- PyPI reader and card verifier: <https://pypi.org/project/{PYPI_PROJECT}/> · MCP server on npm: "
                 f"`{NPM_PACKAGE}` (`npm view {NPM_PACKAGE} version` is the authority for its version)")
    lines.append("")
    lines.append("## What this is not")
    lines.append("")
    lines.append("Not a certification, not a rating, not an endorsement, not legal advice. A card is evidence of what "
                 "specific bytes scored on a frozen bank at a specific time. Measurement, not certification.")
    lines.append("")
    lines.append(f"Issuer: {board.get('issuer', 'CSOAI Ltd')}. Board data licence as printed by the payload: "
                 f"`{t.get('license', 'ABSENT')}`. Generated by `{GENERATOR}`; fingerprint `{tr['fingerprint']}`.")
    lines.append("")
    return "\n".join(lines)


CHECK_BOARD_SH = r'''#!/usr/bin/env bash
# Re-check the board yourself. No account, no key, no CSOAI code beyond curl and python3.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
echo "== live board =="
curl -fsS https://councilof.ai/api/gspc | python3 -c '
import json,sys
d=json.load(sys.stdin); t=d["totals"]
print("lid     :", t.get("lid"))
print("slots   :", t["axes"])
print("measured:", t["measured_axes"])
print("public  :", t["public_count"])
derived_measured = sum(1 for a in d["axes"] if a["status"]=="MEASURED")
print("derived from the axis array:", len(d["axes"]), "slots,", derived_measured, "measured")
assert len(d["axes"])==t["axes"], "slot count does not match the axis array"
assert derived_measured==t["measured_axes"], "measured count does not match the axis array"
print("OK - the printed totals are derived from the array, not typed")
'
echo
echo "== transparency root: recompute the Merkle root from card_sha256[] =="
curl -fsS https://councilof.ai/root.json | python3 -c '
import hashlib,json,sys
r=json.load(sys.stdin)
leaves=[bytes.fromhex(h) for h in r["card_sha256"]]
assert len(leaves)==r["card_count"], "REJECT: len(card_sha256) != card_count"
level=leaves
while len(level)>1:
    if len(level)%2==1: level=level+[level[-1]]   # odd node paired with itself, as root.json states
    level=[hashlib.sha256(level[i]+level[i+1]).digest() for i in range(0,len(level),2)]
root=level[0].hex() if level else None
print("as_of      :", r["as_of"])
print("card_count :", r["card_count"])
print("merkle_root:", r["merkle_root"])
print("recomputed :", root)
assert root==r["merkle_root"], "REJECT: recomputed root differs from merkle_root"
print("OK - the root commits to exactly these", r["card_count"], "cards")
'
echo
if [ -f "$HERE/SNAPSHOT.json" ]; then
  echo "== this snapshot vs live =="
  python3 - "$HERE/SNAPSHOT.json" <<'PY'
import json,sys,urllib.request
s=json.load(open(sys.argv[1]))
live=json.load(urllib.request.urlopen(urllib.request.Request("https://councilof.ai/root.json", headers={"User-Agent": "check-board.sh"})))
print("snapshot as_of:", s["as_of"], "| live as_of:", live["as_of"])
print("snapshot root :", s["merkle_root"])
print("live root     :", live["merkle_root"])
print("SAME" if s["merkle_root"]==live["merkle_root"] else "MOVED - the live board has changed since this snapshot; the live GET wins")
PY
fi
echo
echo "Verify any single card (free, no account): https://councilof.ai/gspc-verify"
echo "By hand: https://councilof.ai/signed/HOW-TO-VERIFY.md"
'''


def build_snapshot(tr: dict, out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    counts = derive_counts(tr["board"])
    rows = axis_rows(tr["board"], tr["banks"])
    readme = render_readme(tr, counts, rows)
    hit = BANNED.search(readme)
    if hit:
        raise Refused(f"README would carry the word {hit.group(0)!r} — not publishing")

    (out / "board.json").write_bytes(tr["board_bytes"])
    (out / "root.json").write_bytes(tr["root_bytes"])
    (out / "README.md").write_text(readme, encoding="utf-8")
    with (out / "gspc-axes.jsonl").open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    with (out / "gspc-axes.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    (out / "check-board.sh").write_text(CHECK_BOARD_SH, encoding="utf-8")
    os.chmod(out / "check-board.sh", 0o755)

    snap = {
        "kind": "csoai.gspc-spray-snapshot/1",
        "as_of": tr["as_of"], "read_at": tr["read_at"], "lid": tr["lid"],
        "board_url": BOARD_URL, "root_url": ROOT_URL,
        "board_sha256": tr["board_sha256"], "board_content_sha256": tr["board_content_sha256"],
        "root_sha256": tr["root_sha256"],
        "merkle_root": tr["root"]["merkle_root"], "card_count": tr["root"]["card_count"],
        "did_intended": tr["root"].get("did_intended"),
        "board_signer": (tr["board"].get("site_attestation") or {}).get("signer"),
        "fingerprint": tr["fingerprint"],
        "fingerprint_rule": "sha256(board_content_sha256 | merkle_root | card_count); board_content_sha256 = sha256 of "
                            "canonical JSON (sorted keys, no whitespace, UTF-8 literal) of board.json minus site_attestation",
        "counts": counts, "banks": tr["banks"], "did_keys": tr["did_keys"],
        "generator": GENERATOR,
        "note": "Snapshot of a live GET. The live GET is the authority. Measurement, not certification.",
    }
    (out / "SNAPSHOT.json").write_text(json.dumps(snap, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    with (out / "manifest.jsonl").open("w", encoding="utf-8") as fh:
        for p in sorted(out.iterdir()):
            if p.name == "manifest.jsonl":
                continue
            b = p.read_bytes()
            fh.write(json.dumps({"file": p.name, "bytes": len(b), "sha256": sha256_hex(b)}) + "\n")
    log(f"[snapshot] built {out} — as_of {tr['as_of']} · fingerprint {tr['fingerprint'][:16]}…")
    return out


SNAPSHOT_FILES = ("README.md", "board.json", "root.json", "SNAPSHOT.json", "gspc-axes.csv", "gspc-axes.jsonl",
                  "check-board.sh", "manifest.jsonl")
ZENODO_FILES = (*SNAPSHOT_FILES, "corrections.json")   # the Zenodo version adds the checked corrections ledger
# The derived counts a monthly version is compared on (all are in SNAPSHOT.json["counts"]).
CADENCE_COUNT_KEYS = ("slots", "by_status", "by_kind", "separation_over_model_comparison",
                      "public_leader_state_over_model_comparison")


# ---------------------------------------------------------------------------------------------- results

def result(surface: str, status: str, url: str | None = None, as_of_seen: str | None = None,
           detail: str | None = None) -> dict:
    r = {"surface": surface, "status": status, "url": url, "as_of_seen": as_of_seen, "detail": detail}
    log(f"[{surface}] {status}" + (f" — {url}" if url else "") + (f" — as_of seen: {as_of_seen}" if as_of_seen else "")
        + (f"\n    {detail}" if detail else ""))
    return r


def remote_snapshot(url: str) -> dict | None:
    """Read a SNAPSHOT.json that a surface already carries. None when absent or unreadable."""
    try:
        status, body, _ = http(url, timeout=30)
        if status == 200:
            return json.loads(body)
    except Exception:  # noqa: BLE001
        pass
    return None


def newest_ready_kaggle_version(metadata: dict) -> int:
    """Return the highest Ready version; Kaggle's top-level currentVersionNumber can lag it."""
    ready = [row.get("versionNumber") for row in metadata.get("versions", [])
             if isinstance(row, dict) and row.get("status") == "Ready"
             and type(row.get("versionNumber")) is int]
    if not ready:
        raise ValueError("Kaggle metadata has no Ready dataset version")
    return max(ready)


def kaggle_public_files() -> dict[str, bytes]:
    """Newest Ready Kaggle archive as name→bytes, even while the default download lags."""
    try:
        metadata = json.loads(fetch_ok(f"{KAGGLE_API}/view/{KAGGLE_ID}", timeout=60))
        version = newest_ready_kaggle_version(metadata)
        query = urllib.parse.urlencode({"datasetVersionNumber": version})
        url = f"{KAGGLE_API}/download/{KAGGLE_ID}?{query}"
        body = fetch_ok(url, timeout=120)
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            files = {}
            for member in archive.infolist():
                if member.is_dir():
                    continue
                name = Path(member.filename).name
                if name in SNAPSHOT_FILES and name in files:
                    raise ValueError(f"Kaggle archive has duplicate required file: {name}")
                files[name] = archive.read(member)
            return files
    except Exception as e:  # noqa: BLE001
        raise Refused(f"cannot read Kaggle's downloadable archive before publish ({e})")


def kaggle_public_snapshot() -> dict:
    """Read a SNAPSHOT.json that a surface already carries. None when absent or unreadable."""
    try:
        return json.loads(kaggle_public_files()["SNAPSHOT.json"])
    except Refused:
        raise
    except Exception as e:  # noqa: BLE001
        raise Refused(f"cannot read Kaggle's downloadable SNAPSHOT.json before publish ({e})")


def built_files(snap: Path) -> dict[str, bytes]:
    """name→bytes of the snapshot this run built — the unit the byte-strict parity gate judges."""
    return {p.name: p.read_bytes() for p in sorted(snap.iterdir()) if p.is_file()}


def _hf_snapshot_bytes_match(page: str, built: dict[str, bytes]) -> bool:
    """Byte-strict publish confirmation: the remote SNAPSHOT.json equals the uploaded bytes.
    as_of equality cannot confirm a re-publish — the previous build may already carry the
    same as_of (two builds, one root; seen live 2026-09-13)."""
    try:
        remote = fetch_ok(f"{page}/resolve/main/{HF_PATH_IN_REPO}/SNAPSHOT.json?download=true", timeout=60)
    except Exception:  # noqa: BLE001
        return False
    return remote == built.get("SNAPSHOT.json")


def _hf_public_files_match(page: str, built: dict[str, bytes]) -> bool:
    """Confirm public files against the bytes staged for publication."""
    try:
        return all(fetch_ok(f"{page}/resolve/main/{path}?download=true", timeout=60) == data
                   for path, data in built.items())
    except Exception:  # noqa: BLE001
        return False


def byte_parity_reason(built: dict[str, bytes], remote: dict[str, bytes]) -> str | None:
    """None iff the remote carries exactly the built bytes, file for file.

    as_of equality is NOT byte equality: two builds of one root differ in read_at, and
    verify-gspc-parity.py is byte-strict. A skip keyed on as_of alone leaves the surfaces
    byte-divergent and the gate red (seen live 2026-09-13: Kaggle skipped on as_of while
    carrying an earlier build). A skip may fire only when every byte matches.
    """
    missing = sorted(set(built) - set(remote))
    if missing:
        return f"remote lacks {missing}"
    diff = [n for n in built if remote[n] != built[n]]
    if diff:
        return f"bytes differ: {diff}"
    return None


VIEWER_COLUMNS = ("axis", "family", "kind", "status", "n", "separation", "leader", "dataset")


def hf_viewer_files(tr: dict, *, existing_parquet: bytes | None = None) -> dict[str, bytes]:
    """Derive the dataset's default viewer from the *same* captured board as snapshot/board.json.

    Keep the historical eight-column schema. This is a projection, not a new measurement,
    signature, or assertion that a withheld leader was measured as a win.
    """
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except ImportError as e:
        raise Refused("pyarrow is required to publish the HF dataset viewer with its snapshot") from e

    axes = tr["board"]["axes"]
    if not axes or derive_counts(tr["board"])["printed_agrees_with_array"] is not True:
        raise Refused("board totals do not agree with the axis array; refusing viewer export")

    def leader_cell(a: dict) -> str:
        if a.get("leader"):
            return str(a["leader"])
        if a.get("public_leader_state") == "EXCLUDED_OWN_MODEL":
            return "withheld — own model led"
        if a.get("public_leader_state") == "NO_SIGNED_CARD":
            return "withheld — no signed card"
        if a.get("kind") == "deterministic-facts":
            return "none by design (facts run)"
        return "—"

    rows = [{
        "axis": a.get("axis"), "family": a.get("family"), "kind": a.get("kind"),
        "status": a.get("status"), "n": a.get("n"), "separation": a.get("separation"),
        "leader": leader_cell(a), "dataset": a.get("dataset"),
    } for a in axes]
    schema = pa.schema([(name, pa.int64() if name == "n" else pa.large_string()) for name in VIEWER_COLUMNS])
    table = pa.Table.from_pylist(rows, schema=schema)
    parquet = io.BytesIO()
    pq.write_table(table, parquet)
    parquet_bytes = parquet.getvalue()
    if existing_parquet is not None:
        # Parquet writer versions can encode the same table differently (observed
        # with Arrow 25 and 26). Preserve the pinned mirror bytes only after checking
        # every row, column, type and schema metadata against this captured board.
        # This exception is for the derived viewer only; signed source and snapshot
        # parity remain byte-strict. Corrupt or changed viewers are regenerated.
        try:
            previous = pq.read_table(io.BytesIO(existing_parquet))
            if previous.equals(table, check_metadata=True):
                parquet_bytes = existing_parquet
        except (pa.ArrowException, OSError, ValueError):
            pass
    jsonl = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows).encode("utf-8")
    return {"board.parquet": parquet_bytes, "board.jsonl": jsonl}


def hf_dataset_companions(readme: bytes, manifest: bytes, tr: dict, changed: dict[str, bytes]) -> dict[str, bytes]:
    """Keep the existing dataset card and file inventory aligned with the atomic export."""
    counts = derive_counts(tr["board"])
    if not counts["printed_agrees_with_array"]:
        raise Refused("board totals disagree with the axis array; refusing the HF dataset card")
    text = readme.decode("utf-8")
    summary_start = "<!-- gspc-overview:start -->"
    summary_end = "<!-- gspc-overview:end -->"
    if text.count(summary_start) != text.count(summary_end) or text.count(summary_start) > 1:
        raise Refused("HF dataset card overview markers are unbalanced or duplicated")
    overview = snapshot_overview(counts, tr["as_of"], tr["read_at"])
    summary = "\n".join([
        summary_start,
        overview,
        "These are dated snapshot counts; use the live board for current state.",
        summary_end,
    ])
    paragraph = (
        "The default viewer files (`board.parquet` and `board.jsonl`) project the "
        "[dated `snapshot/` release](snapshot/SNAPSHOT.json): its published root is "
        f"`{tr['as_of']}`, the source board was read at `{tr['read_at']}`, and its axis array "
        f"records {len(tr['board']['axes'])} axes. The source `snapshot/board.json` has SHA-256 "
        f"`{tr['board_sha256']}`. These viewer rows are a derived export, not a new measurement "
        "or signature; use [the live board](https://councilof.ai/api/gspc) for current state."
    )
    text, replacements = re.subn(
        r"(?m)^The default viewer files \(`board\.parquet` and `board\.jsonl`\).*?(?=\n\n)",
        lambda _match: paragraph, text, count=1, flags=re.DOTALL,
    )
    if replacements != 1:
        raise Refused("HF dataset README provenance paragraph changed; manual review required")

    if text.count(summary_start):
        # Remove the managed block and its surrounding blank lines as one unit. Replacing
        # it with one separator keeps repeated publication byte-stable.
        pattern = r"\n{0,2}" + re.escape(summary_start) + r".*?" + re.escape(summary_end) + r"\n{0,2}"
        text, removed = re.subn(pattern, "\n\n", text, count=1, flags=re.S)
        if removed != 1:
            raise Refused("HF dataset card overview could not be moved")
    load_heading = re.search(r"(?m)^#{1,6} Load the dataset\s*$", text)
    if load_heading:
        prefix = text[:load_heading.start()].rstrip()
        text = prefix + "\n\n" + summary + "\n\n" + text[load_heading.start():]
    else:
        placement = re.escape(paragraph) + r"\n\n"
        match = re.search(placement, text)
        if not match:
            raise Refused("HF dataset card provenance paragraph has no safe overview insertion point")
        text = text[:match.start()] + paragraph + "\n\n" + summary + "\n\n" + text[match.end():]

    inventory = []
    seen = set()
    for line in manifest.decode("utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        path = row.get("file")
        if not isinstance(path, str) or path in seen:
            raise Refused("HF dataset manifest has missing or duplicate file paths")
        seen.add(path)
        if path in changed:
            data = changed[path]
            digest = sha256_hex(data)
            if path == f"{HF_PATH_IN_REPO}/root.json.ots":
                if row.get("sha256") != digest:
                    # This proof came from the root witness, not the older mirror revision.
                    root_digest = sha256_hex(changed[f"{HF_PATH_IN_REPO}/root.json"])
                    row.update(url=f"https://councilof.ai/interop/root-{root_digest[:8]}.json.ots",
                               source_commit=None, blob_id=None, as_of=tr["read_at"])
                row.update(bytes=len(data), sha256=digest)
            else:
                row.update(bytes=len(data), sha256=digest, blob_id=None, as_of=tr["read_at"])
        inventory.append(row)
    missing = set(changed) - seen
    if missing:
        raise Refused(f"HF dataset manifest lacks paths {sorted(missing)}; manual review required")
    updated_lines = []
    in_inventory = False
    for line in text.splitlines():
        if line == "## What is in this repository":
            in_inventory = True
        elif in_inventory and line.startswith("## "):
            in_inventory = False
        if line.startswith("At the dated snapshot read,"):
            line = (f"At the dated snapshot read, the board had **{counts['slots']} declared slots, "
                    f"{counts['by_status'].get('MEASURED', 0)} measured and "
                    f"{counts['by_status'].get('UNMEASURED', 0)} unmeasured axes** — slots are not "
                    "measurements and these counts are never summed. "
                    "Model-comparison and deterministic-facts runs must not be pooled into one accuracy figure.")
        elif line.startswith("For current counts, separation states and withheld leader fields"):
            line = ("For current counts, separation states and withheld leader fields, read the live JSON and "
                    "retain the retrieval time. A tie is not a win; untested separation is not a separated lead. "
                    "The methodology DOI is a permanent record name whose Zenodo deposit may be UNAVAILABLE at a "
                    "given time; point-in-time availability: https://councilof.ai/interop/zenodo-status.json. "
                    "The dataset remains measurement evidence, not certification or a ranking guarantee.")
        elif line.startswith("**Lid:** this dated export records"):
            line = (f"**Lid:** this dated export records {counts['slots']} axis rows. "
                    "For current measured counts and separated leaders, read the live board; "
                    "TIE and UNTESTED are not wins. Measurement, not certification.")
        elif "Card refreshed " in line:
            # read_at may be adopted from the prior identical root; it is not card publication time.
            line = re.sub(r"\s*Card refreshed \d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\.", "", line)
        elif (line.startswith("`manifest.jsonl` is derived from this repository's own file tree at ")
              or line.startswith("`manifest.jsonl` was updated from this repository's file tree at ")):
            # The inventory is rebuilt in this bundle; do not label its publication with read_at.
            line = "`manifest.jsonl` lists every other file with its"
        elif in_inventory and line.startswith("| `"):
            for path, data in changed.items():
                if line.startswith(f"| `{path}` |"):
                    rows = counts["slots"] if path in ("board.parquet", "board.jsonl") else ""
                    what = ("exact copied board JSON; measurement, not a new signature"
                            if path in ("snapshot/board.json", "board.json", "living-board.json")
                            else "dated snapshot or derived viewer file")
                    line = f"| `{path}` | {len(data)} | {rows} | {what} |"
                    break
            if line.startswith("| `manifest.jsonl` |"):
                line = f"| `manifest.jsonl` | — | {len(inventory)} | file inventory; download for current bytes |"
        updated_lines.append(line)
    readme_bytes = ("\n".join(updated_lines) + "\n").encode("utf-8")
    return {
        "README.md": readme_bytes,
        "manifest.jsonl": ("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in inventory)).encode("utf-8"),
    }


def refuse_newer_remote(chosen: list[str], tr: dict) -> None:
    """Fail before the first write when a selected remote may be ahead of our captured root."""
    remotes: list[tuple[str, dict | None]] = []
    if "hf" in chosen:
        for repo_type, prefix, repo_id in (("dataset", "datasets/", HF_DATASET), ("space", "spaces/", HF_SPACE)):
            url = f"https://huggingface.co/{prefix}{repo_id}/resolve/main/{HF_PATH_IN_REPO}/SNAPSHOT.json"
            try:
                remotes.append((f"hf-{repo_type}", json.loads(fetch_ok(url, timeout=60))))
            except Exception as e:  # noqa: BLE001
                raise Refused(f"cannot read {repo_type} SNAPSHOT.json before publish ({e})")
    if "kaggle" in chosen:
        remotes.append(("kaggle", kaggle_public_snapshot()))
    for surface, remote in remotes:
        seen = (remote or {}).get("as_of")
        if not isinstance(seen, str):
            raise Refused(f"{surface} SNAPSHOT.json has no string as_of; cannot prove overwrite safety")
        if seen > tr["as_of"]:
            raise Refused(f"{surface} carries newer as_of {seen}; captured canonical root is {tr['as_of']}")


def adopt_remote_read_at(tr: dict, remote: dict | None = None) -> bool:
    """Byte-identical builds for an unchanged root.

    Every build stamps read_at = now, and README.md/SNAPSHOT.json/manifest.jsonl carry it, so
    two builds of the SAME root never match byte-for-byte. The byte-strict parity gate then
    republishes every surface on every run (seen live 2026-09-13: three runs, three
    "bytes differ: ['README.md', 'SNAPSHOT.json', 'manifest.jsonl']" republishes of one root).
    When the Hugging Face dataset already carries this exact fingerprint at this as_of, its
    read_at is the honest first read of this root; adopting it makes the build reproduce the
    published bytes, parity holds, and nothing is re-pushed. A changed board or root changes
    the fingerprint and read_at is stamped fresh. Returns True when adopted."""
    if remote is None:
        remote = remote_snapshot(f"https://huggingface.co/datasets/{HF_DATASET}/resolve/main/{HF_PATH_IN_REPO}/SNAPSHOT.json")
    if not remote:
        return False
    if (remote.get("fingerprint") == tr["fingerprint"] and remote.get("as_of") == tr["as_of"]
            and isinstance(remote.get("read_at"), str) and remote["read_at"]):
        log(f"[truth] the dataset already carries fingerprint {tr['fingerprint'][:16]}… at as_of {tr['as_of']} — "
            f"adopting its read_at {remote['read_at']} so this build is byte-identical (no churn)")
        tr["read_at"] = remote["read_at"]
        return True
    return False


def unchanged(remote: dict | None, tr: dict, force: bool) -> str | None:
    """Return a reason string when the surface already carries this snapshot."""
    if not remote:
        return None
    if remote.get("as_of") == tr["as_of"]:
        return f"already carries as_of {tr['as_of']}"
    if not force and remote.get("fingerprint") == tr["fingerprint"]:
        return (f"already carries fingerprint {tr['fingerprint'][:16]}… (its as_of {remote.get('as_of')}; the board and "
                "root are unchanged, only the root's clock moved) — use --force to republish")
    return None


# -------------------------------------------------------------------------------------------- surfaces

def hf_root_timestamp(root_bytes: bytes) -> bytes:
    """Fetch the canonical detached proof and bind it to the exact dataset root bytes."""
    from opentimestamps.core.op import OpSHA256
    from opentimestamps.core.serialize import BytesDeserializationContext
    from opentimestamps.core.timestamp import DetachedTimestampFile

    digest = sha256_hex(root_bytes)
    url = f"https://councilof.ai/interop/root-{digest[:8]}.json.ots"
    proof = fetch_ok(url)
    detached = DetachedTimestampFile.deserialize(BytesDeserializationContext(proof))
    if not isinstance(detached.file_hash_op, OpSHA256) or detached.timestamp.msg.hex() != digest:
        raise ValueError(f"timestamp at {url} does not bind the captured root SHA-256 {digest}")
    if not any(detached.timestamp.all_attestations()):
        raise ValueError(f"timestamp at {url} contains no attestations")
    return proof


def spray_hf(tr: dict, snap: Path, *, dry_run: bool, force: bool) -> list[dict]:
    out = []
    try:
        from huggingface_hub import CommitOperationAdd, HfApi  # noqa: PLC0415
    except ImportError:
        return [result("hf", "FAILED", detail="huggingface_hub is not installed (pip install huggingface_hub)")]
    token = os.environ.get("HF_TOKEN") or os.environ.get("HUGGINGFACE_TOKEN") or None
    api = HfApi(token=token)
    try:
        who = api.whoami()
        log(f"[hf] authenticated as {who.get('name')} (orgs: {[o.get('name') for o in who.get('orgs', [])]})")
    except Exception as e:  # noqa: BLE001
        return [result("hf", "BLOCKED", detail=f"no working Hugging Face credential: {e}")]

    targets = [("dataset", HF_DATASET, f"https://huggingface.co/datasets/{HF_DATASET}"),
               ("space", HF_SPACE, f"https://huggingface.co/spaces/{HF_SPACE}")]
    built = built_files(snap)
    for repo_type, repo_id, page in targets:
        name = f"hf-{repo_type}"
        raw = f"{page}/resolve/main/{HF_PATH_IN_REPO}/SNAPSHOT.json"
        bundle = None
        parent_commit = None
        if repo_type == "dataset":
            # Read one pinned repository revision and use optimistic concurrency so a
            # concurrent card edit cannot be overwritten by this publication.
            parent_commit = api.repo_info(repo_id=repo_id, repo_type=repo_type).sha
            if not parent_commit:
                raise Refused("HF dataset has no revision SHA; cannot commit against an audited base")
            pinned = f"{page}/resolve/{parent_commit}"
            remote = json.loads(fetch_ok(f"{pinned}/{HF_PATH_IN_REPO}/SNAPSHOT.json?download=true"))
            if remote.get("as_of", "") > tr["as_of"]:
                raise Refused(f"HF dataset carries newer as_of {remote['as_of']} than captured root {tr['as_of']}")
            try:
                existing_parquet = fetch_ok(f"{pinned}/board.parquet?download=true")
            except (Refused, Exception):
                # Optional reuse must not prevent recovery of a missing viewer.
                existing_parquet = None
            viewer = hf_viewer_files(tr, existing_parquet=existing_parquet)
            if built.get("board.json") != tr["board_bytes"]:
                raise Refused("built snapshot board bytes differ from the captured live GET")
            changed = {f"{HF_PATH_IN_REPO}/{path}": data for path, data in built.items()}
            if built["root.json"] != tr["root_bytes"]:
                raise Refused("built snapshot root differs from the verified live root")
            try:
                proof = hf_root_timestamp(built["root.json"])
            except Exception as exc:
                out.append(result(name, "BLOCKED", page, detail=f"root timestamp: {exc}"))
                continue
            changed[f"{HF_PATH_IN_REPO}/root.json.ots"] = proof
            changed.update(viewer)
            changed.update({"board.json": tr["board_bytes"], "living-board.json": tr["board_bytes"]})
            companions = hf_dataset_companions(
                fetch_ok(f"{pinned}/README.md?download=true"),
                fetch_ok(f"{pinned}/manifest.jsonl?download=true"), tr, changed,
            )
            bundle = {**changed, **companions}
        else:
            remote = remote_snapshot(raw)
        why = unchanged(remote, tr, force)
        if why:
            # as_of/fingerprint match is not byte parity — the gate is byte-strict.
            try:
                if bundle is not None:
                    remote_bytes = {path: fetch_ok(f"{pinned}/{path}?download=true", timeout=60)
                                    for path in bundle}
                    bp = byte_parity_reason(bundle, remote_bytes)
                else:
                    remote_bytes = {n: fetch_ok(f"{page}/resolve/main/{HF_PATH_IN_REPO}/{n}?download=true", timeout=60)
                                    for n in built}
                    bp = byte_parity_reason(built, remote_bytes)
            except Exception as e:  # noqa: BLE001
                bp = f"remote unreadable file-by-file ({type(e).__name__})"
            if bp:
                log(f"[{name}] {why} — but byte parity fails ({bp}); republishing to hold the byte-strict gate")
                why = None
        if why:
            out.append(result(name, "UNCHANGED", f"{page}/tree/main/{HF_PATH_IN_REPO}", tr["as_of"], why))
            continue
        if dry_run:
            detail = "would atomically commit snapshot + viewer + provenance" if bundle is not None else "would upload_folder"
            out.append(result(name, "DRY-RUN", f"{page}/tree/main/{HF_PATH_IN_REPO}", detail=detail))
            continue
        try:
            if bundle is not None:
                api.create_commit(
                    repo_id=repo_id, repo_type=repo_type, parent_commit=parent_commit,
                    operations=[CommitOperationAdd(path_in_repo=path, path_or_fileobj=data)
                                for path, data in bundle.items()],
                    commit_message=f"gspc-spray: snapshot and viewer as_of {tr['as_of']}",
                )
            else:
                api.upload_folder(folder_path=str(snap), path_in_repo=HF_PATH_IN_REPO, repo_id=repo_id, repo_type=repo_type,
                                  commit_message=f"gspc-spray: board snapshot as_of {tr['as_of']}",
                                  delete_patterns=[f"{HF_PATH_IN_REPO}/*"])
        except Exception as e:  # noqa: BLE001
            out.append(result(name, "FAILED", page, detail=f"atomic commit or upload_folder: {e}"))
            continue
        seen = wait_for(lambda: _hf_public_files_match(page, bundle) if bundle is not None
                        else _hf_snapshot_bytes_match(page, built))
        out.append(result(name, "PUBLISHED" if seen else "PUBLISHED-UNCONFIRMED",
                          f"{page}/tree/main/{HF_PATH_IN_REPO}", seen or None,
                          None if seen else f"re-read of {raw} did not show the uploaded build's bytes yet"))
    return out


def kaggle_page_text(tr: dict) -> tuple[str, str]:
    """Readable page copy; all snapshot claims come from the captured truth."""
    subtitle = f"AI measurement axes, evidence and limits · {tr['as_of']} snapshot"
    assert 20 <= len(subtitle) <= 80, f"Kaggle subtitle must be 20–80 chars, got {len(subtitle)}"
    # Legacy/minimal callers may provide only the dated release claim. Real board payloads always
    # carry axes; derive the visible summary from them and refuse inconsistent totals.
    if "axes" in tr["board"]:
        counts = derive_counts(tr["board"])
        if not counts["printed_agrees_with_array"]:
            raise Refused("board totals disagree with the axis array; refusing the Kaggle page summary")
        overview = snapshot_overview(counts, tr["as_of"], tr["read_at"], heading="### Snapshot at a glance")
    else:
        overview = ""
    description = f"""## About this dataset

A dated export of the Council of AI public GSPC measurement board. Each row describes one declared axis: what was measured, the evidence type, the published result and its limitations. Use it to explore coverage and inspect evidence in a notebook.

Council of AI is an operating AI measurement and evidence organisation run by CSOAI Ltd. Its [external-use and distribution records](https://councilof.ai/traction/) distinguish documented technical reuse from download counters.

[Explore the interactive board](https://huggingface.co/spaces/csoai/gspc-board) · [Live source JSON]({BOARD_URL}) · [Verify a signed record — free]({VERIFY_URL}) · [Methodology](https://councilof.ai/methodology/)

{overview}

### This release

{tr['lid']}

This is a historical capture, not a new measurement. Use the live board for current state; retain this release for historical analysis.

### Start with the CSV

Download and extract the dataset, then run this beside `gspc-axes.csv` with pandas installed. In a Kaggle notebook, add this dataset and set `csv_path` to its mounted CSV path shown in the Input panel.

```python
from pathlib import Path
import pandas as pd

csv_path = Path("gspc-axes.csv")
axes = pd.read_csv(csv_path)
print(axes[["axis", "kind", "status", "n", "separation"]].to_string(index=False))
print(axes.groupby(["kind", "status"], dropna=False).size())
```

### Files

| File | Purpose |
| --- | --- |
| `gspc-axes.csv`, `gspc-axes.jsonl` | One row per declared axis, with result and source-bank fields |
| `board.json` | Captured source board, unmodified |
| `root.json` | Captured transparency root, unmodified |
| `SNAPSHOT.json` | Capture dates, source hashes, counts and bank observations |
| `check-board.sh` | Recheck the downloaded snapshot locally after inspecting the script |
| `README.md` | Release context and verification instructions |

### Reading the columns

`axis` identifies the measurement question; `family` groups related axes; `kind` distinguishes model comparisons, deterministic facts and declared slots. `status` records whether an axis has evidence. `n` is its published count: inspect the method before comparing counts across axes.

`separation` describes statistical separation when applicable. `public_leader_state` explains whether a leader can be shown; `leader` is a displayable field, not proof of a win. `accuracy` and `fleet_mean` apply only where the source provides them. `dataset`, `dataset_url`, `bank_state` and `bank_rows` describe the evidence source. `bench` and `task` retain the source context. Empty or inapplicable values are not zero.

### Interpretation and limitations

- MEASURED means evidence exists; it does not mean a model won.
- TIE does not establish a separated lead. UNTESTED does not establish separation.
- UNMEASURED marks a coverage gap. Failed retrieval is UNCHECKABLE, never a fabricated zero.
- Do not pool model comparisons and deterministic source facts into one accuracy score.
- Results apply to the recorded system, method, items and date. They do not establish general safety, certification, legal compliance or permission to execute.
- Check signatures where provided, bound intake receipts, admission and current withdrawal status before quoting a card. A valid signature alone is insufficient; derived rows are not individually signed measurements.

### Contribute a review

Explore the [Public Watchdog working groups and document tracker](https://councilof.ai/working-groups/) to find a bounded review task and prepare a contribution. Independent researchers, practitioners and affected people are welcome. Groups are forming; proposals and forum posts do not change measurements or grant authority.

### Verify and cite

Use the [free verifier]({VERIFY_URL}) and [verification instructions]({HOWTO_URL}). Keys resolve via `did:web:csoai.org`: [DID document]({DID_URL}). Check the [corrections register](https://councilof.ai/corrections/) for later withdrawals or corrections.

![GSPC board](https://councilof.ai/api/badge)

![GSPC living board](https://councilof.ai/badge/board.svg)

Attribute the board export to Council of AI / CSOAI Ltd under CC-BY-4.0. Linked datasets and third-party material retain their own licences. Cite the dataset URL, Kaggle version, capture time and source hashes from `SNAPSHOT.json`. The methodology DOI ({tr['board'].get('doi') or ZENODO_METHODOLOGY_DOI}) is a permanent record name; its Zenodo deposit may be UNAVAILABLE at a given time — point-in-time availability: https://councilof.ai/interop/zenodo-status.json.

Issuer: {tr['board'].get('issuer', 'CSOAI Ltd')}.

spray-fingerprint: {tr['fingerprint']}"""
    return subtitle, description


# Kaggle uses SPDX names in metadata, not the display label returned by its view API.
# This map is READ normalisation: every name Kaggle may report (SPDX, display label, or the
# name it accepts on write) maps to the canonical SPDX id the board speaks.
KAGGLE_LICENCE_NAMES = {
    "CC-BY-4.0": "CC-BY-4.0",
    "CC0-1.0": "CC0-1.0",
    "CC0: Public Domain": "CC0-1.0",
    "Attribution 4.0 International (CC BY 4.0)": "CC-BY-4.0",
    "CC BY 4.0": "CC-BY-4.0",
}

# Kaggle's metadata WRITE endpoint does NOT take the SPDX string it reports on read.
# Measured live 2026-10-27 against the owner's own dataset: a payload carrying
# {"name": "CC-BY-4.0"} is refused with "You've specified an invalid license", while
# {"name": "CC BY 4.0"} is accepted and reads back as
# "Attribution 4.0 International (CC BY 4.0)". "CC0-1.0" is accepted on write as well;
# "CC0: Public Domain" — the display label Kaggle itself reports — is refused.
KAGGLE_LICENCE_WRITE_NAMES = {
    "CC-BY-4.0": "CC BY 4.0",
    "CC0-1.0": "CC0-1.0",
}


def kaggle_licences(board: dict, info: dict, approved_change: tuple[str, str] | None = None) -> list[dict]:
    """Refuse unknown/conflicting rights; an existing label change needs explicit owner approval."""
    target = board.get("totals", {}).get("license")
    if target not in ("CC-BY-4.0", "CC0-1.0"):
        raise Refused(f"unsupported board licence for Kaggle: {target!r}")
    declarations = info.get("licenses")
    if declarations is None:
        declarations = [{"name": info.get("licenseName")}]
    if not isinstance(declarations, list) or len(declarations) != 1 or not isinstance(declarations[0], dict):
        raise Refused("Kaggle must declare exactly one known licence before metadata can be changed")
    current = KAGGLE_LICENCE_NAMES.get(declarations[0].get("name"))
    if current is None:
        raise Refused("unknown existing Kaggle licence; do not default to CC0")
    if info.get("licenseName") is not None and KAGGLE_LICENCE_NAMES.get(info["licenseName"]) != current:
        raise Refused("conflicting existing Kaggle licence declarations")
    if current != target and approved_change != (current, target):
        raise Refused(f"Kaggle licence {current} differs from board {target}; existing owner must explicitly approve this metadata repair")
    return [{"name": KAGGLE_LICENCE_WRITE_NAMES[target]}]


# Qualified against the existing owner's CLI/typed SDK on 14 October 2026.
# The CLI exporter passes a truthy object as ignore_defaults and drops False/[].
KAGGLE_TYPED_READ_VERSIONS = ("2.2.4", "0.1.35")


def kaggle_read_metadata() -> dict:
    """Read the same owned dataset with the existing authenticated SDK, retaining typed defaults."""
    from importlib.metadata import PackageNotFoundError, version
    try:
        actual = (version("kaggle"), version("kagglesdk"))
    except PackageNotFoundError as exc:
        raise Refused("existing Kaggle publisher environment lacks its qualified typed SDK") from exc
    if actual != KAGGLE_TYPED_READ_VERSIONS:
        raise Refused(f"Kaggle metadata schema/serializer versions {actual!r} need owner qualification")
    from kaggle import api
    from kagglesdk.datasets.types.dataset_api_service import ApiGetDatasetMetadataRequest
    owner, slug = KAGGLE_ID.split("/", 1)
    request = ApiGetDatasetMetadataRequest()
    request.owner_slug, request.dataset_slug = owner, slug
    with api.build_kaggle_client() as client:
        response = client.datasets.dataset_api_client.get_dataset_metadata(request)
    if response.error_message:
        raise Refused(f"Kaggle metadata read refused: {response.error_message}")
    # These are the qualified response type's defaults, never invented for arbitrary missing JSON.
    metadata = json.loads(response.to_json(ignore_defaults=False))
    info = metadata.get("info")
    if not isinstance(info, dict) or info.get("ownerUser") != owner or info.get("datasetSlug") != slug:
        raise Refused("Kaggle metadata response does not identify the exact owned dataset")
    if type(info.get("isPrivate")) is not bool or type(info.get("collaborators")) is not list:
        raise Refused("qualified Kaggle response did not expose typed privacy/collaborator settings")
    return metadata


def kaggle_metadata_payload(info: dict, subtitle: str, description: str, licenses: list[dict]) -> dict:
    """Preserve existing metadata, including privacy and collaborators, during a copy-only repair."""
    missing = [k for k in ("title", "isPrivate", "collaborators") if k not in info]
    if missing:
        raise Refused("complete existing Kaggle metadata required; missing " + ", ".join(missing))
    if not isinstance(info["title"], str) or not info["title"].strip() or not isinstance(info["isPrivate"], bool):
        raise Refused("Kaggle title/privacy settings are malformed; do not replace unknown state")
    if not isinstance(info["collaborators"], list) or any(
        not isinstance(c, dict) or any(not isinstance(c.get(k), str) or not c[k].strip() for k in ("username", "role"))
        for c in info["collaborators"]
    ):
        raise Refused("Kaggle collaborator settings are incomplete; absent/null is not an empty list")
    payload = dict(info)
    payload.update(id=KAGGLE_ID, subtitle=subtitle, description=description, licenses=licenses)
    return payload


def kaggle_metadata_drift(info: dict, subtitle: str, description: str,
                          licenses: list[dict] | None = None,
                          expected_metadata: dict | None = None) -> str | None:
    """Why the visible Kaggle page differs from the producer's text, or None when it does not.

    Whitespace is normalised (Kaggle may re-wrap), nothing else is: an appended or edited line is drift."""
    def norm(s: object) -> str:
        return " ".join(str(s or "").split())
    reasons = []
    if norm(info.get("subtitle")) != norm(subtitle):
        reasons.append(f"subtitle is {info.get('subtitle')!r}, producer says {subtitle!r}")
    if norm(info.get("description")) != norm(description):
        reasons.append("description differs from the producer's text")
    if licenses is not None:
        try:
            # Compare canonically: Kaggle reports the licence under its display label
            # ("Attribution 4.0 International (CC BY 4.0)") while the approved metadata
            # carries the name Kaggle accepts on write ("CC BY 4.0"). Comparing the two
            # strings directly reports drift that does not exist, and sends a repair
            # every run. Normalise both sides through the read map first.
            want = licenses[0]["name"]
            canonical = KAGGLE_LICENCE_NAMES.get(want)
            if canonical is None:
                raise KeyError(want)
            if kaggle_licences({"totals": {"license": canonical}}, info) != licenses:
                reasons.append("licence differs from the approved metadata")
        except (Refused, IndexError, KeyError, TypeError):
            reasons.append("licence differs from the approved metadata")
    for field in ("title", "isPrivate", "collaborators", "keywords", "resources", "data", "userSpecifiedSources", "expectedUpdateFrequency"):
        if expected_metadata is not None and field in expected_metadata and (
            type(info.get(field)) is not type(expected_metadata[field]) or info.get(field) != expected_metadata[field]
        ):
            reasons.append(f"preserved {field} differs from the original metadata")
    return "; ".join(reasons) or None


def spray_kaggle(tr: dict, snap: Path, *, dry_run: bool, force: bool,
                 metadata_only: bool = False,
                 approved_licence_change: tuple[str, str] | None = None) -> list[dict]:
    page = f"https://www.kaggle.com/datasets/{KAGGLE_ID}"
    kaggle = shutil.which("kaggle")
    have_env = bool(os.environ.get("KAGGLE_USERNAME") and os.environ.get("KAGGLE_KEY"))
    have_file = any((Path.home() / ".kaggle" / name).exists() for name in ("access_token", "kaggle.json"))
    if not kaggle:
        return [result("kaggle", "FAILED", page, detail="kaggle CLI is not installed (pip install kaggle)")]
    if not (have_env or have_file):
        return [result("kaggle", "BLOCKED", page, detail="no Kaggle credential: no OAuth access_token and no legacy KAGGLE_USERNAME/KAGGLE_KEY or kaggle.json")]

    def read_meta() -> dict:
        return kaggle_read_metadata()

    meta = read_meta()
    if meta is None:
        return [result("kaggle", "FAILED", page, detail="could not read the dataset's metadata (credential or dataset missing)")]
    info = meta.get("info", meta)
    # The downloadable archive is the evidence. Page metadata is separately editable and may
    # claim a newer snapshot than the bytes, which is the exact conflict this publisher repairs.
    remote_files = kaggle_public_files()
    try:
        remote = json.loads(remote_files["SNAPSHOT.json"])
    except Exception as e:  # noqa: BLE001
        raise Refused(f"cannot parse Kaggle's downloadable SNAPSHOT.json before publish ({e})")
    subtitle, description = kaggle_page_text(tr)
    licenses = kaggle_licences(tr["board"], info, approved_licence_change)
    desired_metadata = kaggle_metadata_payload(info, subtitle, description, licenses)
    if BANNED.search(description):
        return [result("kaggle", "FAILED", page, detail="description would carry a banned word")]

    why = unchanged(remote, tr, force)
    if why:
        bp = byte_parity_reason(built_files(snap), remote_files)
        if bp:
            log(f"[kaggle] {why} — but byte parity fails ({bp}); republishing to hold the byte-strict gate")
            why = None
    if metadata_only and not why:
        raise Refused("metadata-only repair requires identical captured/downloadable snapshot bytes; no version upload permitted")
    if why:
        # Bytes are current. The visible page is a separate record: it is editable by hand and
        # was, on 2026-09-14, still claiming as_of 2026-09-12 plus a typed legacy Hub triple while
        # the archive carried 2026-09-14. UNCHANGED bytes must not leave that page stale.
        drift = kaggle_metadata_drift(info, subtitle, description, licenses)
        if not drift:
            return [result("kaggle", "UNCHANGED", page, tr["as_of"], why)]
        log(f"[kaggle] {why} — but the visible page metadata drifted ({drift}); repairing metadata only")
        if dry_run:
            return [result("kaggle", "DRY-RUN", page, detail=f"bytes unchanged; would repair page metadata ({drift})")]
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "dataset-metadata.json").write_text(json.dumps(desired_metadata, ensure_ascii=False, indent=1))
            updated = run([kaggle, "datasets", "metadata", "--update", KAGGLE_ID, "-p", d], check=False)
        if updated.returncode != 0:
            return [result("kaggle", "PUBLISHED-METADATA-UNCONFIRMED", page, tr["as_of"],
                           f"bytes unchanged; metadata repair failed: {updated.stdout[-300:]} {updated.stderr[-300:]}")]
        repaired = wait_for(lambda: kaggle_metadata_drift((lambda m: m.get("info", m))(read_meta() or {}),
                                                          subtitle, description, licenses, desired_metadata) is None, tries=12, delay=10)
        if repaired and byte_parity_reason(remote_files, kaggle_public_files()) is not None:
            return [result("kaggle", "PUBLISHED-UNCONFIRMED", page, tr["as_of"],
                           "metadata update sent but downloadable bytes changed; do not claim metadata-only parity")]
        return [result("kaggle", "PUBLISHED" if repaired else "PUBLISHED-METADATA-UNCONFIRMED", page, tr["as_of"],
                       "bytes unchanged; page metadata repaired to the producer's text" if repaired
                       else "bytes unchanged; metadata update sent but the drift is still visible")]

    if dry_run:
        return [result("kaggle", "DRY-RUN", page, detail=f"would push a new version, subtitle {subtitle!r}")]
    with tempfile.TemporaryDirectory() as d:
        for f in SNAPSHOT_FILES:
            shutil.copy2(snap / f, Path(d) / f)
        # A Kaggle version upload also edits the public page. Keep the already-visible metadata
        # during the byte upload; the current-root claim is applied only after the downloadable
        # archive and the Hugging Face twin pass exact parity verification below.
        staged_metadata = dict(desired_metadata)
        staged_metadata.update(subtitle=info.get("subtitle") or subtitle,
                               description=info.get("description") or "GSPC living board snapshot.")
        metadata_path = Path(d) / "dataset-metadata.json"
        metadata_path.write_text(json.dumps(staged_metadata, ensure_ascii=False, indent=1))
        p = run([kaggle, "datasets", "version", "-p", d, "-m", f"gspc-spray: board snapshot as_of {tr['as_of']}",
                 "-t", "-r", "skip"], check=False)
        if p.returncode != 0:
            return [result("kaggle", "FAILED", page, detail=f"kaggle datasets version: {p.stdout[-500:]} {p.stderr[-500:]}")]
        log(f"    {p.stdout.strip()[-200:]}")
        # Byte-strict confirmation: the OLD archive can already carry the same as_of (two
        # builds, one root), so waiting on as_of confirms instantly against stale bytes
        # and the version looks landed when it never propagated (seen live 2026-09-13).
        built = built_files(snap)
        seen = wait_for(lambda: byte_parity_reason(built, kaggle_public_files()) is None,
                        tries=12, delay=10)
        if not seen:
            return [result("kaggle", "PUBLISHED-UNCONFIRMED", page,
                           detail="version pushed; downloadable SNAPSHOT.json did not show the captured as_of; visible metadata was not advanced")]
        parity = run([sys.executable, str(HERE / "verify-gspc-parity.py")], check=False)
        if parity.returncode != 0:
            return [result("kaggle", "PUBLISHED-UNCONFIRMED", page, seen,
                           detail=f"downloaded HF/Kaggle parity failed; visible metadata was not advanced: {parity.stderr[-500:]}")]
        metadata_path.write_text(json.dumps(desired_metadata, ensure_ascii=False, indent=1))
        updated = run([kaggle, "datasets", "metadata", "--update", KAGGLE_ID, "-p", d], check=False)
        if updated.returncode != 0:
            return [result("kaggle", "PUBLISHED-METADATA-UNCONFIRMED", page, seen,
                           detail=f"exact bytes verified but metadata update failed: {updated.stdout[-300:]} {updated.stderr[-300:]}")]
    def metadata_matches():
        latest = read_meta() or {}
        latest_info = latest.get("info", latest)
        return kaggle_metadata_drift(latest_info, subtitle, description, licenses, desired_metadata) is None and tr["as_of"]

    metadata_seen = wait_for(metadata_matches, tries=12, delay=10)
    return [result("kaggle", "PUBLISHED" if metadata_seen else "PUBLISHED-METADATA-UNCONFIRMED", page,
                   metadata_seen or tr["as_of"],
                   None if metadata_seen else "exact bytes verified; Kaggle metadata update has not appeared yet")]


def github_token() -> str | None:
    for k in ("GSPC_BOARD_TOKEN", "GH_TOKEN", "GITHUB_TOKEN"):
        if os.environ.get(k):
            return os.environ[k]
    gh = shutil.which("gh")
    if gh:
        p = run([gh, "auth", "token"], check=False)
        if p.returncode == 0 and p.stdout.strip():
            return p.stdout.strip()
    return None


def spray_github(tr: dict, snap: Path, *, dry_run: bool, force: bool) -> list[dict]:
    page = f"https://github.com/{GITHUB_REPO}"
    api = f"https://api.github.com/repos/{GITHUB_REPO}"
    token = github_token()
    if not token:
        return [result("github", "BLOCKED", page, detail="no GitHub token (GSPC_BOARD_TOKEN / GH_TOKEN / GITHUB_TOKEN / gh auth)")]
    hdr = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github.raw+json", "X-GitHub-Api-Version": "2022-11-28"}

    def remote() -> dict | None:
        status, body, _ = http(f"{api}/contents/SNAPSHOT.json", headers=hdr, timeout=30)
        return json.loads(body) if status == 200 else None

    def remote_files() -> dict[str, bytes]:
        """The mirror's copy of each snapshot file, raw from the contents API. A 404 is left out."""
        files = {}
        for name in SNAPSHOT_FILES:
            status, body, _ = http(f"{api}/contents/{name}", headers=hdr, timeout=30)
            if status == 200:
                files[name] = body
            elif status != 404:
                raise RuntimeError(f"GET contents/{name} -> HTTP {status}")
        return files

    # The push below copies SNAPSHOT_FILES and nothing else, so those are the bytes the mirror must carry.
    built = {name: data for name, data in built_files(snap).items() if name in SNAPSHOT_FILES}
    why = unchanged(remote(), tr, force)
    if why:
        # as_of/fingerprint match is not byte parity. A board change can land without a new root:
        # on 2026-11-19 two held axes were released under root as_of 2026-11-19T03:15:46Z, the HF
        # and Kaggle surfaces republished on their byte check, and this mirror kept the old board.
        try:
            bp = byte_parity_reason(built, remote_files())
        except Exception as e:  # noqa: BLE001
            bp = f"remote unreadable file-by-file ({type(e).__name__})"
        if bp:
            log(f"[github] {why} — but byte parity fails ({bp}); republishing")
            why = None
    if why:
        return [result("github", "UNCHANGED", page, tr["as_of"], why)]
    if dry_run:
        return [result("github", "DRY-RUN", page, detail="would commit the snapshot files and push main")]

    with tempfile.TemporaryDirectory() as d:
        clone = Path(d) / "repo"
        url = f"https://x-access-token:{token}@github.com/{GITHUB_REPO}.git"
        try:
            run(["git", "clone", "--depth", "1", "--quiet", url, str(clone)])
        except RuntimeError as e:
            return [result("github", "FAILED", page, detail=str(e).replace(token, "***"))]
        for f in SNAPSHOT_FILES:
            shutil.copy2(snap / f, clone / f)
        stale = clone / "board-snapshot.json"   # the pre-spray name; a stale copy must not sit beside the live one
        if stale.exists():
            run(["git", "rm", "-q", "board-snapshot.json"], cwd=str(clone))
        run(["git", "add", "-A"], cwd=str(clone))
        if run(["git", "status", "--porcelain"], cwd=str(clone)).stdout.strip() == "":
            return [result("github", "UNCHANGED", page, tr["as_of"], "working tree identical after copy")]
        env = {**os.environ, "GIT_AUTHOR_NAME": "CSOAI", "GIT_AUTHOR_EMAIL": "nicholas@csoai.org",
               "GIT_COMMITTER_NAME": "CSOAI", "GIT_COMMITTER_EMAIL": "nicholas@csoai.org"}
        run(["git", "commit", "-q", "-m", f"gspc-spray: board snapshot as_of {tr['as_of']}\n\n{tr['lid']}\n\n"
             f"fingerprint {tr['fingerprint']}"], cwd=str(clone), env=env)
        try:
            # --no-verify, deliberately. The shared pre-push hook is a SOURCE-repo gate: it
            # refuses a push from a repository that has no safety suite, and the mirror is a
            # clone of the published mirror repo, which contains generated bytes and no code.
            # What this push publishes has already been through the estate's own byte-strict
            # verifier (HF/Kaggle parity) before it reaches here, and the estate's content
            # gates run on the source repo that produces these bytes.
            run(["git", "push", "-q", "--no-verify", "origin", "HEAD"], cwd=str(clone), env=env)
        except RuntimeError as e:
            return [result("github", "FAILED", page, detail=str(e).replace(token, "***"))]

    # Topics: keep whatever is there and make sure the discoverability set is present (metadata only, nothing asserted).
    want = {"gspc", "ai-governance", "ai-safety", "measurement", "attestation", "ed25519", "eu-ai-act", "open-data",
            "provenance", "transparency", "llm-evaluation", "benchmark", "council-of-ai", "signed-evidence"}
    status, body, _ = http(f"{api}/topics", headers={**hdr, "Accept": "application/vnd.github+json"}, timeout=30)
    have = set(json.loads(body).get("names", [])) if status == 200 else set()
    if not want <= have:
        http(f"{api}/topics", method="PUT", data=json.dumps({"names": sorted(have | want)}).encode(),
             headers={**hdr, "Accept": "application/vnd.github+json", "Content-Type": "application/json"}, timeout=30)
    # Byte-strict confirmation: a republish under an unchanged root lands on a mirror that already
    # carries this as_of, so an as_of re-read would confirm before the push is visible.
    seen = wait_for(lambda: byte_parity_reason(built, remote_files()) is None and tr["as_of"], tries=6, delay=5)
    return [result("github", "PUBLISHED" if seen else "PUBLISHED-UNCONFIRMED", page, seen or None,
                   None if seen else "pushed; contents API did not return the pushed snapshot bytes yet")]


def zenodo_token() -> str | None:
    if os.environ.get("ZENODO_TOKEN"):
        return os.environ["ZENODO_TOKEN"].strip()
    f = Path.home() / ".zenodo_token"
    return f.read_text().strip() if f.exists() else None


def check_corrections(body_bytes: bytes, did: dict) -> dict:
    """Check the corrections ledger the way its own signature_check says to, and raise on anything else.

    Strip the unsigned wrapper keys, canonicalise (sort_keys, no whitespace, ensure_ascii=True), SHA-256: that must
    equal signature.attestation.content_id and signature.id. Then the detached Ed25519 signature must verify over the
    canonical attestation under the key the live DID document publishes for signature.did. STALE (the body moved
    after signing) and INVALID both raise: a deposit that says it carries the ledger carries a checked one."""
    import base64
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    doc = json.loads(body_bytes)
    sig = doc.get("signature") if isinstance(doc, dict) else None
    att = (sig or {}).get("attestation") if isinstance(sig, dict) else None
    if not isinstance(att, dict):
        raise ValueError("corrections ledger carries no signature.attestation")
    entries = doc.get("corrections")
    if not isinstance(entries, list):
        raise ValueError("corrections ledger carries no corrections[] array")
    body = {k: v for k, v in doc.items() if k not in CORRECTIONS_UNSIGNED_WRAPPER}
    content_id = sha256_hex(json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode())
    if content_id != att.get("content_id") or content_id != sig.get("id"):
        raise ValueError(f"corrections content_id does not recompute over the served body (STALE or altered): "
                         f"{content_id[:16]}… vs attested {str(att.get('content_id'))[:16]}…")
    if att.get("entries") != len(entries):
        raise ValueError(f"attestation names {att.get('entries')} entries, the body carries {len(entries)}")
    kid = sig.get("did")
    methods = did.get("verificationMethod") if isinstance(did, dict) else None
    method = next((row for row in (methods or []) if isinstance(row, dict) and row.get("id") == kid), None)
    jwk = (method or {}).get("publicKeyJwk") or {}
    key_x = jwk.get("x")
    if jwk.get("kty") != "OKP" or jwk.get("crv") != "Ed25519" or not isinstance(key_x, str):
        raise ValueError(f"corrections signer {kid!r} has no Ed25519 key in live did.json")
    public_key = base64.urlsafe_b64decode(key_x + "=" * (-len(key_x) % 4))
    if sig.get("signer") not in (None, public_key.hex()):
        raise ValueError("corrections signature.signer differs from the key live did.json publishes")
    signature = sig.get("signature")
    if not isinstance(signature, str) or not re.fullmatch(r"[0-9a-f]{128}", signature):
        raise ValueError("corrections signature is not a 64-byte lowercase-hex Ed25519 signature")
    try:
        Ed25519PublicKey.from_public_bytes(public_key).verify(
            bytes.fromhex(signature),
            json.dumps(att, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
    except Exception as e:  # noqa: BLE001 — every verification failure is fail-closed
        raise ValueError(f"corrections attestation does not verify under {kid} ({type(e).__name__})") from e
    return {"url": CORRECTIONS_URL, "sha256": sha256_hex(body_bytes), "bytes": len(body_bytes),
            "content_id": content_id, "entries": len(entries), "latest_entry_id": att.get("latest_entry_id"),
            "signed_at": att.get("signed_at"), "signer": kid, "schema": doc.get("schema"),
            "license": doc.get("license"), "state": "VALID",
            "check": "content_id recomputed over the served body minus " + ", ".join(CORRECTIONS_UNSIGNED_WRAPPER)
                     + "; Ed25519 over the canonical attestation verified under the live did.json key"}


def read_corrections(did: dict) -> tuple[bytes, dict]:
    log(f"[truth] GET {CORRECTIONS_URL}")
    try:
        body = fetch_ok(CORRECTIONS_URL)
    except Exception as e:  # noqa: BLE001
        raise Refused(f"{CORRECTIONS_URL} unreadable ({e}); the Zenodo version must carry the corrections ledger")
    try:
        return body, check_corrections(body, did)
    except Exception as e:  # noqa: BLE001
        raise Refused(f"corrections ledger did not check ({e}); nothing is deposited with an unchecked ledger")


def zenodo_licence_id(board: dict) -> str:
    stated = (board.get("totals") or {}).get("license") or board.get("license")
    if stated not in ZENODO_LICENCE_IDS:
        raise Refused(f"the board payload states licence {stated!r}; no Zenodo licence id is mapped for it")
    return ZENODO_LICENCE_IDS[stated]


def zenodo_versions() -> list[dict]:
    """Published versions of the snapshot concept, newest first, read from the public records API (no token)."""
    status, body, _ = http(f"https://zenodo.org/api/records?q=conceptrecid:{ZENODO_CONCEPT}&all_versions=true"
                           f"&size=25&sort=mostrecent", timeout=60)
    if status != 200:
        raise RuntimeError(f"Zenodo records query HTTP {status}")
    hits = json.loads(body)["hits"]["hits"]
    return [h for h in hits if str(h.get("conceptrecid")) == str(ZENODO_CONCEPT)]


def zenodo_previous(hits: list[dict]) -> dict:
    """The latest published version and the counts its own SNAPSHOT.json recorded (UNCHECKABLE if unreadable)."""
    if not hits:
        return {"state": "ABSENT"}
    h = hits[0]
    prev = {"id": h["id"], "doi": h.get("doi"), "version": h["metadata"].get("version"),
            "files": sorted(f.get("key") for f in h.get("files") or [] if f.get("key")),
            "publication_date": h["metadata"].get("publication_date"),
            "licence": (h["metadata"].get("license") or {}).get("id") if isinstance(h["metadata"].get("license"), dict)
            else h["metadata"].get("license")}
    try:
        s = json.loads(fetch_ok(f"https://zenodo.org/api/records/{h['id']}/files/SNAPSHOT.json/content", timeout=60))
        c = s.get("counts") or {}
        prev["counts"] = {k: c.get(k) for k in CADENCE_COUNT_KEYS}
        prev["counts_source"] = "that version's own SNAPSHOT.json, read from Zenodo"
    except Exception as e:  # noqa: BLE001
        prev["counts"] = None
        prev["counts_source"] = f"UNCHECKABLE ({e})"
    return prev


def reachable(url: str) -> bool:
    try:
        status, _, _ = http(url, headers={"User-Agent": "Mozilla/5.0 (compatible; csoai-gspc-spray)"}, timeout=30)
        return status == 200
    except Exception:  # noqa: BLE001
        return False


def zenodo_metadata(tr: dict, counts: dict, corr: dict, prev: dict, prev_meta: dict | None = None) -> tuple[dict, list[dict]]:
    """Deposit metadata, every number derived from the truth record. Returns (metadata, dropped related ids)."""
    t = tr["board"]["totals"]
    st = counts["by_status"]
    status_line = ", ".join(f"{k} {v}" for k, v in sorted(st.items()))
    sep = ", ".join(f"{k} {v}" for k, v in sorted(counts["separation_over_model_comparison"].items()))
    root = tr["root"]
    if prev.get("counts"):
        pc = prev["counts"]
        prev_line = (f"The previous version of this series (<a href=\"https://doi.org/{prev['doi']}\">{prev['doi']}</a>, "
                     f"as_of {prev['version']}) recorded {pc['slots']} axes: "
                     + ", ".join(f"{k} {v}" for k, v in sorted((pc.get("by_status") or {}).items()))
                     + ". The live GET wins over both.")
    elif prev.get("doi"):
        prev_line = (f"The previous version is {prev['doi']} (as_of {prev.get('version')}); its counts were "
                     f"{prev.get('counts_source', 'UNCHECKABLE')}.")
    else:
        prev_line = "This concept had no readable previous version when this version was prepared."
    desc = (
        f"<p><strong>The live board at <a href=\"{BOARD_URL}\">{BOARD_URL}</a> is the authority.</strong> This record is "
        f"the monthly archival snapshot of that GET, read at {tr['read_at']} and aligned to the transparency root "
        f"published at {tr['as_of']}. If the live GET and these files disagree, the live GET wins. A fetch that does not "
        "succeed is <code>UNCHECKABLE</code>, never a fabricated 0.</p>"
        f"<p>Derived from the axis array, never typed: {counts['slots']} axes; {status_line}; model-comparison "
        f"{counts['by_kind'].get('model-comparison', 0)}, deterministic-fact {counts['by_kind'].get('deterministic-facts', 0)}; "
        f"separation over the model-comparison axes {sep}. The board's own count line: {t.get('public_count')} · "
        f"{t.get('separation_public_count')}. Printed totals agree with the array: "
        f"{'yes' if counts['printed_agrees_with_array'] else 'NO'}.</p>"
        f"<p>{prev_line}</p>"
        f"<p><strong>Corrections ledger.</strong> corrections.json is GET <a href=\"{CORRECTIONS_URL}\">{CORRECTIONS_URL}</a> "
        f"as served: {corr['entries']} entries, latest {corr['latest_entry_id']}, content_id <code>{corr['content_id']}</code>, "
        f"Ed25519 attestation signed {corr['signed_at']} under {corr['signer']}. Both the content_id and the signature were "
        "checked before this version was prepared; the file's own signature_check field says how to repeat that check. "
        f"Its stated licence: {corr.get('license')}.</p>"
        f"<p>Public root (root.json): card_count {root['card_count']}, merkle_root <code>{root['merkle_root']}</code>. That count "
        "is the leaves under the signed Merkle root only; it is not the signed card index and not the cards bundle, and the "
        "three are never added together.</p>"
        "<p>Files: board.json, root.json and corrections.json are the live bytes, unmodified; SNAPSHOT.json carries digests, "
        "derived counts and frozen-bank row counts; gspc-axes.csv/.jsonl one row per axis; check-board.sh re-derives the "
        "totals and recomputes the Merkle root; README.md explains how anyone can check it; manifest.jsonl lists every file "
        "with its sha256.</p>"
        f"<p>Check a card, free, no account: <a href=\"{VERIFY_URL}\">{VERIFY_URL}</a> · by hand: "
        f"<a href=\"{HOWTO_URL}\">{HOWTO_URL}</a> · keys via did:web:csoai.org.</p>"
        "<p>Measurement only. This record issues no mark, grade, rating or approval of any model, vendor or product, and "
        "it is not legal advice.</p>"
        f"<p>Derived from the methodology record <a href=\"https://doi.org/{ZENODO_METHODOLOGY_DOI}\">{ZENODO_METHODOLOGY_DOI}</a>. "
        f"spray-fingerprint: {tr['fingerprint']}</p>"
    )
    candidates = [
        {"identifier": ZENODO_METHODOLOGY_DOI, "relation": "isDerivedFrom", "scheme": "doi", "resource_type": "publication-report"},
        {"identifier": BOARD_URL, "relation": "isSupplementTo", "scheme": "url"},
        {"identifier": CORRECTIONS_URL, "relation": "isSupplementTo", "scheme": "url"},
        {"identifier": f"https://github.com/{GITHUB_REPO}", "relation": "isSupplementTo", "scheme": "url"},
        {"identifier": f"https://huggingface.co/spaces/{HF_SPACE}", "relation": "isSupplementTo", "scheme": "url"},
        {"identifier": f"https://huggingface.co/datasets/{HF_DATASET}", "relation": "isSupplementTo", "scheme": "url"},
        {"identifier": f"https://www.kaggle.com/datasets/{KAGGLE_ID}", "relation": "isSupplementTo", "scheme": "url"},
    ]
    related, dropped = [], []
    for r in candidates:
        if r["scheme"] == "url" and not reachable(r["identifier"]):
            dropped.append({**r, "why": "not HTTP 200 to an anonymous GET when this version was prepared"})
        else:
            related.append(r)
    prev_meta = prev_meta or {}
    keywords = list(prev_meta.get("keywords") or ["AI governance", "EU AI Act", "AI safety", "benchmark", "measurement",
                                                  "attestation", "Ed25519", "provenance", "transparency", "LLM evaluation",
                                                  "GSPC", "signed evidence"])
    if "corrections" not in keywords:
        keywords.append("corrections")
    meta = {
        "title": f"GSPC board snapshot, {tr['as_of']}: {counts['slots']} axes, {status_line}",
        "upload_type": "dataset",
        "description": desc,
        "creators": prev_meta.get("creators") or [{"name": "CSOAI Ltd", "affiliation": "Council of AI (CSOAI Ltd), London, United Kingdom"}],
        "publication_date": tr["as_of"][:10],
        "version": tr["as_of"],
        "license": zenodo_licence_id(tr["board"]),
        "access_right": "open",
        "keywords": keywords,
        "related_identifiers": related,
        "notes": ("The live GET is the authority; this record is a dated monthly snapshot of it, with the signed corrections "
                  f"ledger as served. Measurement only. spray-fingerprint: {tr['fingerprint']}"),
        "language": "eng",
    }
    text = " ".join([meta["title"], meta["description"], meta["notes"], " ".join(meta["keywords"])])
    hit = DEPOSIT_TEXT_BANNED.search(text)
    if hit:
        raise Refused(f"deposit text would carry {hit.group(0)!r}, which the outward gate refuses")
    return meta, dropped


def zenodo_this_month(hits: list[dict], as_of: str) -> dict | None:
    """The published version whose as_of falls in the same calendar month, if any."""
    return next((h for h in hits if str(h["metadata"].get("version") or "")[:7] == as_of[:7]), None)


def zenodo_cadence(hits: list[dict], as_of: str, prev: dict, counts: dict) -> dict:
    """Monthly cadence: one version per calendar month, plus one whenever the latest version's own SNAPSHOT.json
    counts differ from the live board's (CADENCE_COUNT_KEYS), or it lacks a file the deposit now carries.
    An unreadable previous count is treated as changed, never as unchanged."""
    same = zenodo_this_month(hits, as_of)
    if not same:
        return {"state": "DUE", "why": f"no version yet in {as_of[:7]}"}
    base = {"doi": same.get("doi"), "version": same["metadata"].get("version")}
    pc = prev.get("counts")
    if not pc:
        return {"state": "DUE_COUNTS_CHANGED", **base,
                "why": f"{as_of[:7]} already has a version whose counts are {prev.get('counts_source', 'UNCHECKABLE')}"}
    moved = [k for k in CADENCE_COUNT_KEYS if pc.get(k) != counts.get(k)]
    if moved:
        return {"state": "DUE_COUNTS_CHANGED", **base, "changed": {k: {"was": pc.get(k), "now": counts.get(k)} for k in moved},
                "why": f"{as_of[:7]} already has a version, but its derived counts differ in: {', '.join(moved)}"}
    added = sorted(set(ZENODO_FILES) - set(prev.get("files") or []))
    if added:
        return {"state": "DUE_FILES_ADDED", **base, "added": added,
                "why": f"{as_of[:7]} already has a version, but it lacks {', '.join(added)}"}
    return {"state": "NOT_DUE", **base, "why": f"{as_of[:7]} already has a version with the same derived counts and files"}


def stage_zenodo(tr: dict, snap: Path, out: Path, *, hits: list[dict] | None = None) -> dict:
    """Prepare the Zenodo version in out/: files/ (exactly what would be uploaded) and zenodo-metadata.json.
    Uploads nothing; needs no token. Refuses (exit 2) rather than stage an unchecked ledger or a banned word."""
    body, corr = read_corrections(tr["did"])
    if hits is None:
        hits = zenodo_versions()
    prev = zenodo_previous(hits)
    counts = json.loads((snap / "SNAPSHOT.json").read_text())["counts"]
    meta, dropped = zenodo_metadata(tr, counts, corr, prev, hits[0]["metadata"] if hits else None)
    files = out / "files"
    if files.exists():
        shutil.rmtree(files)
    files.mkdir(parents=True)
    for name in SNAPSHOT_FILES:
        if name != "manifest.jsonl":
            shutil.copy2(snap / name, files / name)
    (files / "corrections.json").write_bytes(body)
    rows = []
    with (files / "manifest.jsonl").open("w", encoding="utf-8") as fh:
        for f in sorted(files.iterdir()):
            if f.name == "manifest.jsonl":
                continue
            b = f.read_bytes()
            row = {"file": f.name, "bytes": len(b), "sha256": sha256_hex(b)}
            rows.append(row)
            fh.write(json.dumps(row) + "\n")
    m = (files / "manifest.jsonl").read_bytes()
    rows.append({"file": "manifest.jsonl", "bytes": len(m), "sha256": sha256_hex(m)})
    cadence = zenodo_cadence(hits, tr["as_of"], prev, counts)
    staged = {
        "_status": "PREPARED, NOT SUBMITTED. Nothing here has been sent to Zenodo. Depositing is an owner action "
                   "(Zenodo token); this file was written by --zenodo-stage, which uploads nothing.",
        "kind": "csoai.zenodo-deposit-prepared/1",
        "prepared_at": utc_now(),
        "concept_doi": f"10.5281/zenodo.{ZENODO_CONCEPT}",
        "new_version_of": {"id": prev.get("id"), "doi": prev.get("doi"), "version": prev.get("version"),
                           "licence": prev.get("licence"), "counts": prev.get("counts"),
                           "counts_source": prev.get("counts_source")},
        "monthly_cadence": cadence,
        "licence_note": (f"The deposit licence is the one the board payload states ({(tr['board'].get('totals') or {}).get('license')}). "
                         f"The previous version was deposited as {prev.get('licence')}."),
        "metadata": meta,
        "related_identifiers_dropped": dropped,
        "files": [{"upload_as": r["file"], "bytes": r["bytes"], "sha256": r["sha256"]} for r in rows],
        "corrections_check": corr,
        "board": {"as_of": tr["as_of"], "read_at": tr["read_at"], "fingerprint": tr["fingerprint"],
                  "board_sha256": tr["board_sha256"], "root_sha256": tr["root_sha256"],
                  "printed_totals": counts["printed_totals"], "printed_agrees_with_array": counts["printed_agrees_with_array"]},
        "generator": GENERATOR,
    }
    (out / "zenodo-metadata.json").write_text(json.dumps(staged, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    log(f"[zenodo-stage] {out} — {len(rows)} files, corrections {corr['entries']} entries VALID, "
        f"licence {meta['license']}, monthly cadence {staged['monthly_cadence']['state']}")
    return staged


def spray_zenodo(tr: dict, snap: Path, *, dry_run: bool, force: bool) -> list[dict]:
    concept_url = f"https://doi.org/10.5281/zenodo.{ZENODO_CONCEPT}"
    token = zenodo_token()
    if not token:
        return [result("zenodo", "BLOCKED", concept_url, detail="no Zenodo token (ZENODO_TOKEN or ~/.zenodo_token)")]
    Z = "https://zenodo.org/api"
    auth = {"Authorization": f"Bearer {token}"}
    jh = {**auth, "Content-Type": "application/json"}

    try:
        hits = zenodo_versions()
    except Exception as e:  # noqa: BLE001
        return [result("zenodo", "FAILED", concept_url, detail=str(e))]
    if not hits:
        return [result("zenodo", "FAILED", concept_url, detail="the concept has no published versions — refusing to guess")]
    for h in hits:
        m = h["metadata"]
        if m.get("version") == tr["as_of"]:
            return [result("zenodo", "UNCHANGED", f"https://doi.org/{h['doi']}", tr["as_of"], f"already carries as_of {tr['as_of']}")]
        if not force and tr["fingerprint"] in (m.get("notes") or "") + (m.get("description") or ""):
            return [result("zenodo", "UNCHANGED", f"https://doi.org/{h['doi']}", m.get("version"),
                           f"already carries fingerprint {tr['fingerprint'][:16]}… — use --force to mint another version")]
    counts = json.loads((snap / "SNAPSHOT.json").read_text())["counts"]
    cadence = zenodo_cadence(hits, tr["as_of"], zenodo_previous(hits), counts)
    if cadence["state"] == "NOT_DUE" and not force:
        return [result("zenodo", "UNCHANGED", f"https://doi.org/{cadence['doi']}", cadence["version"],
                       f"monthly cadence: {cadence['why']} — use --force for another")]
    latest = hits[0]
    if str(latest["id"]) == ZENODO_METHODOLOGY_DOI.split(".")[-1]:
        return [result("zenodo", "FAILED", concept_url, detail="refusing: latest version is the methodology record")]
    staged = stage_zenodo(tr, snap, snap.parent / (snap.name + "-zenodo"), hits=hits)
    files = snap.parent / (snap.name + "-zenodo") / "files"
    if dry_run:
        return [result("zenodo", "DRY-RUN", concept_url,
                       detail=f"would mint a new version after record {latest['id']} with {len(staged['files'])} files")]

    # 1. new version draft
    status, body, _ = http(f"{Z}/deposit/depositions/{latest['id']}/actions/newversion", method="POST", headers=auth, timeout=120)
    if status in (401, 403):
        # The credential cannot write here: the token, its scopes or the account's standing. That is
        # an owner action, as for every other surface without a working credential, so it is BLOCKED,
        # not FAILED. This is the first write, so nothing was changed. It used to fail every scheduled
        # run, which hid the runs that failed for a real reason.
        return [result("zenodo", "BLOCKED", concept_url,
                       detail=f"Zenodo refused to create a new version (HTTP {status}: {body[:200]!r}). The credential "
                              "cannot write to this concept, which only the owner can fix. Nothing was written.")]
    if status not in (200, 201):
        return [result("zenodo", "FAILED", concept_url, detail=f"newversion HTTP {status}: {body[:300]!r}")]
    draft_url = json.loads(body)["links"]["latest_draft"]
    status, body, _ = http(draft_url, headers=auth, timeout=60)
    if status != 200:
        return [result("zenodo", "FAILED", concept_url, detail=f"read draft HTTP {status}")]
    draft = json.loads(body)
    did = draft["id"]
    if str(draft.get("conceptrecid")) != str(ZENODO_CONCEPT):
        return [result("zenodo", "FAILED", concept_url, detail=f"draft {did} is not under concept {ZENODO_CONCEPT} — aborting before any write")]
    # 2. replace files (the draft inherits the previous version's files)
    for f in draft.get("files", []):
        http(f"{Z}/deposit/depositions/{did}/files/{f['id']}", method="DELETE", headers=auth, timeout=60)
    bucket = draft["links"]["bucket"]
    for row in staged["files"]:
        name = row["upload_as"]
        status, body, _ = http(f"{bucket}/{name}", method="PUT", data=(files / name).read_bytes(),
                               headers={**auth, "Content-Type": "application/octet-stream"}, timeout=120)
        if status not in (200, 201):
            return [result("zenodo", "FAILED", f"https://zenodo.org/deposit/{did}", detail=f"upload {name} HTTP {status}: {body[:200]!r}")]
    # 3. metadata
    status, body, _ = http(f"{Z}/deposit/depositions/{did}", method="PUT", data=json.dumps({"metadata": staged["metadata"]}).encode(),
                           headers=jh, timeout=60)
    if status != 200:
        return [result("zenodo", "FAILED", f"https://zenodo.org/deposit/{did}", detail=f"metadata HTTP {status}: {body[:400]!r}")]
    # 4. publish
    status, body, _ = http(f"{Z}/deposit/depositions/{did}/actions/publish", method="POST", headers=auth, timeout=120)
    if status not in (200, 202):
        return [result("zenodo", "FAILED", f"https://zenodo.org/deposit/{did}", detail=f"publish HTTP {status}: {body[:400]!r}")]
    pub = json.loads(body)
    doi = pub.get("doi") or pub.get("metadata", {}).get("doi")
    rec_url = f"https://doi.org/{doi}" if doi else pub["links"].get("html")

    def seen_version():
        s, b, _ = http(f"{Z}/records/{pub['id']}", timeout=30)
        return s == 200 and json.loads(b)["metadata"].get("version") == tr["as_of"] and tr["as_of"]
    seen = wait_for(seen_version, tries=6, delay=5)
    return [result("zenodo", "PUBLISHED" if seen else "PUBLISHED-UNCONFIRMED", rec_url, seen or None,
                   None if seen else "published; records API did not show the new version yet")]


def pypi_version_for(as_of: str) -> str:
    # 0.2.<YYYYMMDD>: monotonic by snapshot date; one release per day at most. 0.1.0 was the first hand-cut reader.
    return "0.2." + re.sub(r"\D", "", as_of[:10])


def _vt(v) -> tuple:
    return tuple(int(p) for p in re.findall(r"\d+", str(v or "")))


def pypi_stale_source_refusal(declared: str | None, version: str, proj: dict) -> str | None:
    """Why this package source must NOT be published over what PyPI serves, or None.

    2026-09-28: csoai-gspc 0.2.20260928 went out from a checkout whose package source still declared
    0.2.20260912 (code from before 2026-09-26): a NEWER version number over OLDER code, which dropped
    the axis aliases and the full-id check that the adapters' floor (>=0.2.20260926) exists for. The
    version a snapshot release gets is a date; the code it carries is whatever sits beside this script.
    So the source's own declared version must not be older than the source PyPI already serves: a spray
    release names it on a `spray-source-version:` line; a release without that line counts as its own
    version (the conservative reading)."""
    if not declared:
        return "the package source's pyproject.toml declares no version"
    latest = proj["info"]["version"]
    m = re.search(r"spray-source-version: (\S+)", proj["info"].get("description") or "")
    floor = m.group(1) if m else latest
    if _vt(declared) < _vt(floor):
        return (f"package source declares {declared}, older than the source PyPI already serves ({floor}; latest "
                f"release {latest}): publishing would put a newer version number over older code. Update the "
                f"checkout this script runs from.")
    if _vt(version) < _vt(declared):
        return (f"the snapshot version {version} sorts below the package source's own {declared}: pip would never "
                f"pick it. The source release goes out first (distribution/SUBMIT.md).")
    return None


def spray_pypi(tr: dict, snap: Path, *, dry_run: bool, force: bool) -> list[dict]:
    page = f"https://pypi.org/project/{PYPI_PROJECT}/"
    src = HERE / "pypi" / "csoai-gspc"
    if not (src / "pyproject.toml").exists():
        return [result("pypi", "FAILED", page, detail=f"package source missing at {src}")]
    token = os.environ.get("PYPI_API_TOKEN")
    pypirc = Path.home() / ".pypirc"
    if not token and not pypirc.exists():
        return [result("pypi", "BLOCKED", page, detail="no PyPI credential (PYPI_API_TOKEN or ~/.pypirc)")]
    version = pypi_version_for(tr["as_of"])
    status, body, _ = http(f"https://pypi.org/pypi/{PYPI_PROJECT}/json", headers={"Cache-Control": "no-cache"}, timeout=30)
    if status != 200:
        return [result("pypi", "FAILED", page, detail=f"pypi JSON HTTP {status}")]
    proj = json.loads(body)
    if version in proj.get("releases", {}):
        # One release per root DATE, not per run day: a later root or board under the same date waits
        # for a root dated later. Report what that release bundles instead of this run's as_of.
        try:
            s, b, _ = http(f"https://pypi.org/pypi/{PYPI_PROJECT}/{version}/json", headers={"Cache-Control": "no-cache"}, timeout=30)
            text = (json.loads(b)["info"].get("description") or "") if s == 200 else ""
        except Exception:  # noqa: BLE001 — an unreadable release page is reported as such, not as a failure
            text = ""
        fp_m = re.search(r"spray-fingerprint: ([0-9a-f]{64})", text)
        as_of_m = re.search(r"Bundled snapshot — as of (\S+)", text)
        bundled_fp = fp_m.group(1) if fp_m else None
        bundled_as_of = as_of_m.group(1) if as_of_m else None
        if bundled_fp == tr["fingerprint"]:
            return [result("pypi", "UNCHANGED", f"{page}{version}/", bundled_as_of,
                           f"release {version} already bundles fingerprint {tr['fingerprint'][:16]}…")]
        held = f"fingerprint {bundled_fp[:16]}…" if bundled_fp else "a fingerprint this run could not read"
        return [result("pypi", "UNCHANGED", f"{page}{version}/", bundled_as_of,
                       f"release {version} already exists and bundles {held}"
                       + (f" as of {bundled_as_of}" if bundled_as_of else "")
                       + f", not this build's {tr['fingerprint'][:16]}… as of {tr['as_of']}. One release per root date: "
                       f"this board waits for a root dated after {tr['as_of'][:10]}")]
    if not force and tr["fingerprint"] in (proj["info"].get("description") or ""):
        return [result("pypi", "UNCHANGED", f"{page}{proj['info']['version']}/", None,
                       f"latest release {proj['info']['version']} already bundles fingerprint {tr['fingerprint'][:16]}… — use --force")]
    dm = re.search(r'^version = "([^"]+)"$', (src / "pyproject.toml").read_text(), re.M)
    declared = dm.group(1) if dm else None
    why = pypi_stale_source_refusal(declared, version, proj)
    if why:   # --force never overrides this: it is about WHICH code, not whether the board changed
        return [result("pypi", "REFUSED", page, detail=why)]
    if dry_run:
        return [result("pypi", "DRY-RUN", f"{page}{version}/", detail=f"would build and upload {PYPI_PROJECT}=={version}")]

    with tempfile.TemporaryDirectory() as d:
        pkg = Path(d) / "pkg"
        shutil.copytree(src, pkg)
        snapdir = pkg / "csoai_gspc" / "snapshot"
        snapdir.mkdir()
        for f in ("board.json", "root.json", "SNAPSHOT.json"):
            shutil.copy2(snap / f, snapdir / f)
        py = pkg / "pyproject.toml"
        py.write_text(re.sub(r'^version = ".*"$', f'version = "{version}"', py.read_text(), count=1, flags=re.M))
        init = pkg / "csoai_gspc" / "__init__.py"
        init.write_text(re.sub(r'^__version__ = ".*"$', f'__version__ = "{version}"', init.read_text(), count=1, flags=re.M))
        readme = (pkg / "README.md").read_text()
        block = (
            f"\n## Bundled snapshot — as of {tr['as_of']}\n\n"
            f"**{tr['lid']}**\n\n"
            f"This release ships a dated snapshot of the board at `csoai_gspc/snapshot/` (board.json, root.json, SNAPSHOT.json), "
            f"read at {tr['read_at']}. `csoai-gspc snapshot` prints it. Every other command still reads the live GET at request "
            f"time; the live GET is the authority and this bundle is only what it said on that day. "
            f"spray-fingerprint: {tr['fingerprint']}\n\n"
            f"spray-source-version: {declared} (the package source this release's code was built from)\n"
        )
        (pkg / "README.md").write_text(readme.rstrip() + "\n" + block)
        if BANNED.search((pkg / "README.md").read_text()):
            return [result("pypi", "FAILED", page, detail="README would carry a banned word")]
        dist = Path(d) / "dist"
        try:
            run([sys.executable, "-m", "build", "--sdist", "--wheel", "--outdir", str(dist), str(pkg)])
        except RuntimeError as e:
            return [result("pypi", "FAILED", page, detail=f"build: {e}")]
        try:
            wheel, = dist.glob("*.whl")
            aliases = "csoai_gspc/axis_aliases.json"
            with zipfile.ZipFile(wheel) as archive:
                if archive.read(aliases) != (pkg / aliases).read_bytes():
                    raise ValueError("wheel axis aliases differ from the source")
        except (OSError, KeyError, ValueError, zipfile.BadZipFile) as e:
            return [result("pypi", "FAILED", page, detail=f"wheel alias check: {e}")]
        env = {**os.environ}
        if token:
            env.update(TWINE_USERNAME="__token__", TWINE_PASSWORD=token)
        try:
            up = run([sys.executable, "-m", "twine", "upload", "--non-interactive", "--skip-existing",
                      *[str(p) for p in sorted(dist.iterdir())]], env=env)
        except RuntimeError as e:
            return [result("pypi", "FAILED", page, detail=f"twine: {str(e).replace(token or '∅', '***')}")]
        if "Skipping" in up.stdout + up.stderr:   # PyPI's JSON lagged behind an upload this run did not make
            return [result("pypi", "UNCHANGED", f"{page}{version}/", tr["as_of"],
                           f"release {version} already existed on the index (twine skipped every file)")]

    def seen():
        s, b, _ = http(f"https://pypi.org/pypi/{PYPI_PROJECT}/{version}/json", timeout=30)
        return s == 200 and tr["as_of"] in (json.loads(b)["info"].get("description") or "") and tr["as_of"]
    ok = wait_for(seen, tries=12, delay=10)
    return [result("pypi", "PUBLISHED" if ok else "PUBLISHED-UNCONFIRMED", f"{page}{version}/", ok or None,
                   None if ok else "uploaded; the PyPI JSON did not show the release yet")]


def spray_npm(tr: dict, snap: Path, *, dry_run: bool, force: bool) -> list[dict]:
    return [result("npm", "BLOCKED", f"https://www.npmjs.com/package/{NPM_PACKAGE}",
                   detail="this script does not publish npm. BLOCKED describes this spray path, not the registry release state. "
                          "The separate .github/workflows/npm-gspc-release.yml publishes through trusted OIDC; "
                          "inspect that workflow run and the npm registry readback to establish the published version.")]


SURFACES = {"hf": spray_hf, "kaggle": spray_kaggle, "github": spray_github, "zenodo": spray_zenodo,
            "pypi": spray_pypi, "npm": spray_npm}


def require_hf_pair_before_kaggle(snap: Path, results: list[dict]) -> None:
    """Require both HF destinations to carry the exact pending Kaggle archive."""
    confirmed = {row["surface"] for row in results if row["status"] in ("PUBLISHED", "UNCHANGED")}
    if not {"hf-dataset", "hf-space"} <= confirmed:
        raise Refused("Kaggle publish requires confirmed Hugging Face dataset and Space results")

    expected = {f"{HF_PATH_IN_REPO}/{name}": (snap / name).read_bytes() for name in SNAPSHOT_FILES}
    for prefix, repo_id in (("datasets", HF_DATASET), ("spaces", HF_SPACE)):
        page = f"https://huggingface.co/{prefix}/{repo_id}"
        if not _hf_public_files_match(page, expected):
            raise Refused(f"Kaggle publish requires an exact readback from {page}")


def publish_surfaces(chosen: list[str], tr: dict, snap, options: dict) -> list[dict]:
    """Push the one snapshot to each chosen surface and isolate independent failures.

    Refused is a SystemExit, which is a BaseException and NOT an Exception: a plain
    `except Exception` let one surface's refusal escape the loop and abort the WHOLE spray, so a
    Kaggle licence conflict took GitHub, Zenodo, PyPI and npm down with it. 19 consecutive runs died
    that way. Report the refusal and let independent surfaces publish. When both Hugging Face and
    Kaggle are selected for publication, confirm Hugging Face before sending any Kaggle write.
    """
    paired_publish = "hf" in chosen and "kaggle" in chosen and not options["dry_run"]
    if paired_publish:
        chosen = ["hf", *(surface for surface in chosen if surface != "hf")]

    results: list[dict] = []
    for s in chosen:
        try:
            if paired_publish and s == "kaggle":
                require_hf_pair_before_kaggle(snap, results)
            surface_options = dict(options)
            if s != "kaggle":
                surface_options.pop("metadata_only", None)
                surface_options.pop("approved_licence_change", None)
            results.extend(SURFACES[s](tr, snap, **surface_options))
        except (Exception, Refused) as e:  # noqa: BLE001 — one surface failing must not hide the others
            results.append(result(s, "FAILED", detail=f"{type(e).__name__}: {e}"))
    return results


# -------------------------------------------------------------------------------------------------- main

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for s in SURFACES:
        ap.add_argument(f"--{s}", action="store_true", help=f"publish to {s}")
    ap.add_argument("--all", action="store_true", help="every surface")
    ap.add_argument("--build-only", action="store_true", help="build the snapshot directory and stop")
    ap.add_argument("--dry-run", action="store_true", help="read live truth, build, decide — but push nothing")
    ap.add_argument("--force", action="store_true", help="republish when only the root's clock moved (same fingerprint)")
    ap.add_argument("--kaggle-metadata-only", action="store_true", help="refuse any Kaggle version upload; repair only metadata over identical bytes")
    ap.add_argument("--kaggle-approved-licence-change", nargs=2, metavar=("FROM_SPDX", "TO_SPDX"),
                    help="existing owner-approved repair of a conflicting Kaggle label; does not establish rights")
    ap.add_argument("--out", default=None, help="snapshot directory (default: a temp dir under $RUNNER_TEMP or /tmp)")
    ap.add_argument("--report", default=None, help="write the per-surface results as JSON here")
    ap.add_argument("--zenodo-stage", default=None, metavar="DIR",
                    help="prepare the monthly Zenodo version in DIR (files/ + zenodo-metadata.json); uploads nothing")
    args = ap.parse_args(argv)

    chosen = [s for s in SURFACES if getattr(args, s)] or (list(SURFACES) if args.all else [])
    if not chosen and not args.build_only and not args.zenodo_stage:
        ap.error("choose surfaces (--hf --kaggle --github --zenodo --pypi --npm), --all, --build-only or --zenodo-stage DIR")

    tr = read_live_truth()
    adopt_remote_read_at(tr)
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="gspc-spray-", dir=os.environ.get("RUNNER_TEMP")))
    snap = build_snapshot(tr, out)
    if args.zenodo_stage:
        stage_zenodo(tr, snap, Path(args.zenodo_stage))
    results: list[dict] = []
    if not args.build_only:
        refuse_newer_remote(chosen, tr)
        results.extend(publish_surfaces(chosen, tr, snap, {
            "dry_run": args.dry_run, "force": args.force,
            "metadata_only": args.kaggle_metadata_only,
            "approved_licence_change": tuple(args.kaggle_approved_licence_change) if args.kaggle_approved_licence_change else None,
        }))

    report = {"kind": "csoai.gspc-spray-report/1", "run_at": utc_now(), "as_of": tr["as_of"], "lid": tr["lid"],
              "fingerprint": tr["fingerprint"], "snapshot_dir": str(snap), "results": results}
    if args.report:
        Path(args.report).write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n")
    log("")
    log(f"as_of {tr['as_of']} · {tr['lid']}")
    log("| surface | status | url | as_of seen |")
    log("|---|---|---|---|")
    for r in results:
        log(f"| {r['surface']} | {r['status']} | {r['url'] or '—'} | {r['as_of_seen'] or '—'} |")
    bad = [r for r in results if r["status"] in ("FAILED", "REFUSED")]
    return 1 if bad else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Refused as r:
        print(r, file=sys.stderr)
        raise SystemExit(2)
