#!/usr/bin/env python3
"""Land hub-queue-mill artifacts into the sign path's inbox — the consumer the mill lacked.

hub-queue-mill.yml stages UNSIGNED cards (harness/gspc-top100/mill_hub_queue.py) as a run
artifact and, until this script, nothing read them. This copies them to
public/interop/mill-cards-unsigned/ — the directory scripts/sign_mill_cards.py reads under
hf-fin-shells-measure.yml (target=mill; OIDC → /api/board-sign; the workflow filename is the
allowlist key). Before landing, each card must be honestly unsigned: signature null, status
UNMEASURED, id == sha256(canonical body), ≤3KB, brand-gate clean. A (model, axis) cell that
already carries a signed card is skipped — one cell, one card.

Never signs. Never stamps MEASURED. Never touches master (the workflow lands on a branch and
opens a PR; a human merge is the gate).

Pod cards (2026-09-16; called hourly by scripts/pod-loops/mill-hourly.sh since the
pod-chain land.sh was retired unrun on 2026-09-23). A RunPod worker card carries its item
evidence as body.compute_evidence (schema csoai.runpod-gspc-item-evidence/0.1) and its
provenance as compute_evidence.run_id, not as body.evidence/run_id. Under --require-evidence
such a card is admitted only when the intake receipt verify_runpod_gspc_intake.py wrote
(verification.json, state VERIFIED_QUARANTINE) sits beside it and binds this exact card id,
its items digest, its measurement and the current bank allowlist, and the items.jsonl beside
it hashes to compute_evidence.items_sha256. The receipt (hashes only) lands in the evidence
dir; raw model outputs stay in the private intake, as on the GHA road. The body is never
rewritten — the receipt binds it — so run binding is a no-op for a pod card.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "harness" / "gspc-top100"))
sys.path.insert(0, str(ROOT / "packages/venturi-capsule"))
import card_regulatory_screen
from mill_hub_queue import mill_report_counts  # noqa: E402
from verify_card import canonical_body_bytes  # noqa: E402
from verify_hub_mill_evidence import EvidenceError, admit, validate_signed_admission, write_immutable  # noqa: E402

INBOX = ROOT / "public" / "interop" / "mill-cards-unsigned"
SIGNED = ROOT / "public" / "interop" / "mill-cards-signed"
EVIDENCE = ROOT / "public" / "interop" / "mill-evidence"
BANK_ALLOWLIST = ROOT / "scripts" / "runpod_gspc_bank_allowlist.current.json"
MAX_PAYLOAD_BYTES = 3072
HUB_EVIDENCE_SCHEMAS = ("csoai.mill-item-evidence/0.2", "csoai.mill-item-evidence/0.3")
RUNPOD_RECEIPT_SCHEMA = "csoai.runpod-gspc-intake-verification/0.1"


def evidence_kind(body: dict) -> str:
    """hub-v02 | hub-legacy | runpod | none — which evidence road a card body is on."""
    ev = body.get("evidence")
    if isinstance(ev, dict):
        return "hub-v02" if ev.get("schema") in HUB_EVIDENCE_SCHEMAS else "hub-legacy"
    if isinstance(body.get("compute_evidence"), dict):
        return "runpod"
    return "none"


def signed_cells(signed_dir: Path) -> dict[tuple[str, str], str]:
    """(model, axis) → signed filename for every card that carries a signature."""
    out: dict[tuple[str, str], str] = {}
    if not signed_dir.is_dir():
        return out
    for f in sorted(signed_dir.glob("signed-*.json")):
        try:
            w = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        b = w.get("body") if isinstance(w.get("body"), dict) else {}
        if w.get("signature") and b.get("model") and b.get("axis"):
            out[(str(b["model"]), str(b["axis"]))] = f.name
    return out


def admitted_quotable_signed_cells(signed_dir: Path, evidence_dir: Path) -> dict[tuple[str, str], str]:
    """Cells already closed by a current, reproducible, quotable signed card.

    Legacy aggregate cards and signed n<30 observations must not prevent a new
    v0.2 bundle from entering the signer.  They remain immutable on disk and the
    signer records supersession if the replacement is admitted and signed.
    """
    out: dict[tuple[str, str], str] = {}
    if not signed_dir.is_dir():
        return out
    for f in sorted(signed_dir.glob("signed-*.json")):
        try:
            wrap = json.loads(f.read_text(encoding="utf-8"))
            body = wrap.get("body") if isinstance(wrap.get("body"), dict) else {}
            if (
                wrap.get("signature")
                and body.get("model")
                and body.get("axis")
                and int(body.get("n") or 0) >= 30
                and str(body.get("status") or "").upper() == "MEASURED"
            ):
                validate_signed_admission(wrap, evidence_dir)
                out[(str(body["model"]), str(body["axis"]))] = f.name
        except (EvidenceError, OSError, TypeError, ValueError, json.JSONDecodeError):
            # Invalid, legacy or unreadable signed bytes are preserved but do
            # not establish that this cell has current reproducible evidence.
            continue
    return out


def reject_reason(wrap: dict) -> str | None:
    """None iff the wrap is an honest unsigned mill card."""
    body = wrap.get("body")
    if not isinstance(body, dict):
        return "no body"
    if wrap.get("signature"):
        return "carries a signature — the mill must stage unsigned"
    if str(body.get("status") or "").upper() != "UNMEASURED":
        return "status must be UNMEASURED before sign"
    if body.get("kind") != "gspc.measurement-card":
        return "kind is not gspc.measurement-card"
    if not body.get("model") or not body.get("axis"):
        return "no model/axis"
    n = body.get("n")
    if not isinstance(n, int) or n <= 0:
        return "n missing — empty is not a card"
    raw = canonical_body_bytes(body)
    if hashlib.sha256(raw).hexdigest() != wrap.get("id"):
        return "sha256(canonical body) != id"
    if len(raw) > MAX_PAYLOAD_BYTES:
        return f"HALT {len(raw)}B>3KB"
    if "SOVOS" in json.dumps(wrap).upper():
        return "brand-gate SOVOS"
    return None


def bind_run_provenance(wrap: dict, run_id: str) -> dict:
    """Bind an unsigned card to the Actions run that produced its artifact.

    Older mill artifacts do not carry a run id.  The landing workflow does know
    the immutable GitHub Actions run id, so bind it before the content address is
    checked and before the card enters the signer inbox.
    """
    body = wrap.get("body")
    pod = body.get("compute_evidence") if isinstance(body, dict) else None
    if isinstance(pod, dict) and pod.get("run_id"):
        # A pod card already carries its provenance INSIDE the body, and the intake
        # receipt binds sha256(canonical body). Rewriting the body here would break
        # that binding, so the card passes through untouched; a caller-supplied run
        # id must agree with the one the pod recorded.
        if run_id not in ("", str(pod["run_id"])):
            raise ValueError(f"pod card run_id {pod['run_id']!r} conflicts with {run_id!r}")
        return wrap
    if not run_id.isdigit() or int(run_id) <= 0:
        raise ValueError("a positive GitHub Actions run id is required")
    if not isinstance(body, dict):
        return wrap
    if wrap.get("id") != hashlib.sha256(canonical_body_bytes(body)).hexdigest():
        raise ValueError("source card id mismatch before run binding")
    expected = f"gha-{run_id}"
    present = body.get("run_id")
    if present not in (None, "", expected):
        raise ValueError(f"card run_id {present!r} conflicts with {expected!r}")
    body["run_id"] = expected
    wrap["body"] = body
    wrap["id"] = hashlib.sha256(canonical_body_bytes(body)).hexdigest()
    return wrap


def _sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def runpod_receipt_reason(wrap: dict, raw: bytes, bank_allowlist: Path | None) -> str | None:
    """The intake-receipt checks of land_runpod_evidence as a pure function; None iff they pass.

    Split out on 2026-09-26 so scripts/admit_mill_cards.py applies exactly this landing
    gate's receipt checks rather than a copy that could drift. Reads the allowlist; writes
    nothing.
    """
    body = wrap.get("body") or {}
    pod = body.get("compute_evidence") or {}
    try:
        receipt = json.loads(raw)
    except Exception as error:  # noqa: BLE001
        return f"intake receipt unreadable ({type(error).__name__})"
    if not isinstance(receipt, dict) or receipt.get("schema") != RUNPOD_RECEIPT_SCHEMA \
            or receipt.get("state") != "VERIFIED_QUARANTINE":
        return "intake receipt is not a VERIFIED_QUARANTINE receipt"
    hashes = receipt.get("source_hashes") if isinstance(receipt.get("source_hashes"), dict) else {}
    if hashes.get("card_id") != wrap.get("id"):
        return "intake receipt does not bind this card id"
    if receipt.get("run_id") != pod.get("run_id"):
        return "intake receipt run id differs from compute_evidence.run_id"
    if hashes.get("items_sha256") != pod.get("items_sha256"):
        return "intake receipt items digest differs from compute_evidence.items_sha256"
    counts = receipt.get("counts") if isinstance(receipt.get("counts"), dict) else {}
    if (receipt.get("axis") != body.get("axis") or receipt.get("subject") != body.get("model")
            or counts.get("graded_n") != body.get("n") or receipt.get("accuracy") != body.get("accuracy")):
        return "intake receipt measurement differs from the card"
    if bank_allowlist is None or bank_allowlist.is_symlink() or not bank_allowlist.is_file():
        return "bank allowlist unavailable — cannot confirm the frozen bank"
    allow_raw = bank_allowlist.read_bytes()
    if hashes.get("bank_allowlist_sha256") != _sha256(allow_raw):
        return "bank allowlist changed since intake — re-verify the run"
    try:
        banks = {(b.get("axis"), b.get("sha256")) for b in json.loads(allow_raw).get("banks", [])}
    except Exception as error:  # noqa: BLE001
        return f"bank allowlist unreadable ({type(error).__name__})"
    if (body.get("axis"), pod.get("bank_sha256")) not in banks:
        return "bank digest not in the allowlist for this axis"
    return None


def land_runpod_evidence(wrap: dict, staged: Path, evidence_dir: Path,
                         bank_allowlist: Path | None) -> str | None:
    """Admit a pod card by the intake receipt beside it. Returns a reject reason or None.

    Every check is against bytes at hand — nothing is trusted because of where it sits:
    the receipt must be VERIFIED_QUARANTINE and bind this card id, run id, items digest,
    axis/subject/n/accuracy; the current bank allowlist must be the one the run was verified
    against and must list the run's bank (runpod_receipt_reason); items.jsonl beside the card
    must hash to the pinned digest. Only the receipt (hashes, no model output) is copied into
    the evidence dir.
    """
    pod = (wrap.get("body") or {}).get("compute_evidence") or {}
    receipt_path = staged / "verification.json"
    if receipt_path.is_symlink() or not receipt_path.is_file():
        return "pod card without its intake receipt (verification.json) beside it"
    raw = receipt_path.read_bytes()
    why = runpod_receipt_reason(wrap, raw, bank_allowlist)
    if why:
        return why
    receipt = json.loads(raw)
    items = staged / "items.jsonl"
    if items.is_symlink() or not items.is_file():
        return "items.jsonl absent beside the pod card"
    if _sha256(items.read_bytes()) != pod.get("items_sha256"):
        return "items.jsonl beside the card does not hash to compute_evidence.items_sha256"
    bundle = str(receipt.get("bundle_sha256") or "")
    if not re.fullmatch(r"[0-9a-f]{64}", bundle):
        return "intake receipt has no bundle digest"
    evidence_dir.mkdir(parents=True, exist_ok=True)
    try:
        write_immutable(evidence_dir / f"runpod-verification-{bundle[:12]}.json", raw)
    except (EvidenceError, OSError) as error:
        return f"receipt landing failed: {error}"
    return None


def land_evidence(wrap: dict, staged: Path, evidence_dir: Path,
                  bank_allowlist: Path | None = None) -> str | None:
    """Land the item-level evidence bundle a card binds to. Returns a reject reason or None.

    TUI-1 evidence ruling (2026-09-13): an aggregate-only card is never quotable. A card
    carrying body.evidence must find its bundle inside the same artifact and the bytes must
    hash to body.evidence.items_sha256 — a bound-but-absent or bound-but-different bundle
    fails closed. The bundle lands at public/interop/mill-evidence/ next to the inbox.
    """
    body = wrap.get("body") or {}
    if evidence_kind(body) == "runpod":
        return land_runpod_evidence(wrap, staged, evidence_dir, bank_allowlist)
    ev = body.get("evidence")
    if not isinstance(ev, dict):
        return None  # legacy aggregate-only card; --require-evidence decides its fate
    if ev.get("schema") in ("csoai.mill-item-evidence/0.2", "csoai.mill-item-evidence/0.3"):
        try:
            wrap["admission"] = admit(wrap, staged, evidence_dir)
            return None
        except (EvidenceError, OSError, ValueError) as error:
            return f"evidence admission failed: {error}"
    name = str(ev.get("items_file") or "")
    want = str(ev.get("items_sha256") or "").lower()
    if not name or len(want) != 64:
        return "evidence field present but items_file/items_sha256 missing"
    if not re.fullmatch(r"items-[a-z0-9-]{1,12}-[0-9a-f]{12}\.jsonl", name):
        return f"evidence items_file {name!r} outside the naming rule"
    src = next(iter(staged.rglob(name)), None)
    if src is None or not src.is_file():
        return f"evidence bundle {name} absent from the artifact"
    got = hashlib.sha256(src.read_bytes()).hexdigest()
    if got != want:
        return f"evidence bundle sha256 mismatch ({got[:12]}… != {want[:12]}…)"
    evidence_dir.mkdir(parents=True, exist_ok=True)
    (evidence_dir / name).write_bytes(src.read_bytes())
    return None


def land(staged: Path, inbox: Path, signed_dir: Path, run_id: str,
         evidence_dir: Path | None = None, require_evidence: bool = False,
         bank_allowlist: Path | None = None) -> dict:
    files = sorted(staged.rglob("unsigned-*.json"))
    evidence_dir = evidence_dir or EVIDENCE
    bank_allowlist = bank_allowlist or BANK_ALLOWLIST
    have = (
        admitted_quotable_signed_cells(signed_dir, evidence_dir)
        if require_evidence else signed_cells(signed_dir)
    )
    landed: list[dict] = []
    skipped: list[dict] = []
    for f in files:
        try:
            w = json.loads(f.read_text(encoding="utf-8"))
        except Exception as e:
            skipped.append({"file": f.name, "reason": f"json {type(e).__name__}"})
            continue
        why = reject_reason(w)
        if why:
            skipped.append({"file": f.name, "reason": why})
            continue
        try:
            w = bind_run_provenance(w, run_id)
        except ValueError as e:
            skipped.append({"file": f.name, "reason": str(e)})
            continue
        # Provenance is part of the signed body, so recheck its content address
        # and compact payload limit after adding the immutable Actions run id.
        why = reject_reason(w)
        if why:
            skipped.append({"file": f.name, "reason": why})
            continue
        b = w["body"]
        kind = evidence_kind(b)
        if require_evidence and kind == "none":
            skipped.append({"file": f.name, "reason": "no evidence bundle — aggregate-only cards stopped landing after the 2026-09-13 evidence ruling"})
            continue
        if require_evidence and kind == "hub-legacy":
            skipped.append({"file": f.name, "reason": "legacy evidence is preserved but cannot enter the reproducible signing path"})
            continue
        key = (str(b["model"]), str(b["axis"]))
        if key in have:
            skipped.append({"file": f.name, "reason": f"already-signed {have[key]}"})
            continue
        # Evidence is copied only for a card that can actually enter the inbox.
        # Artifacts place each card beside its bank and item transcript (for
        # example under mill-out/).  The card search is recursive, so admission
        # must resolve the bound bundle from that same directory.
        ev_why = land_evidence(w, f.parent, evidence_dir, bank_allowlist)
        if ev_why:
            skipped.append({"file": f.name, "reason": ev_why})
            continue
        receipt = b.get("regulatory_at_measurement")
        if receipt is not None:
            try:
                digest = receipt.get("report_sha256") if isinstance(receipt, dict) else None
                archive = f.parent / card_regulatory_screen.archive_name(digest) if digest else None
                if archive is not None and archive.is_symlink():
                    raise ValueError("Unsafe regulatory snapshot path")
                archive = archive if archive is not None and archive.is_file() else None
                card_regulatory_screen.verify_staged(receipt, archive)
                if archive is not None:
                    evidence_dir.mkdir(parents=True, exist_ok=True)
                    write_immutable(evidence_dir / archive.name, archive.read_bytes())
            except (OSError, ValueError, KeyError, TypeError) as error:
                skipped.append({"file": f.name, "reason": f"regulatory evidence admission failed: {error}"})
                continue
        inbox.mkdir(parents=True, exist_ok=True)
        dest = inbox / f"unsigned-{str(b['axis'])[:8]}-{str(w['id'])[:12]}.json"
        if dest.is_file():
            try:
                prev = json.loads(dest.read_text(encoding="utf-8"))
            except Exception:
                prev = {}
            if prev.get("id") == w.get("id"):
                skipped.append({"file": f.name, "reason": "already-landed same id"})
                continue
        dest.write_text(json.dumps(w, indent=2) + "\n", encoding="utf-8")
        landed.append(
            {
                "file": f.name,
                "model": key[0],
                "axis": key[1],
                "n": b["n"],
                "accuracy": b.get("accuracy"),
                "quotable": int(b["n"]) >= 30,
            }
        )
    return {
        "kind": "csoai.hub-queue-land/0.1",
        "staged_files": len(files),
        "landed": landed,
        "skipped": skipped,
        "axes": sorted({r["axis"] for r in landed}),
        "writes_board": False,
        "signed_here": False,
        "note": "Landed = copied to the OIDC sign inbox. Nothing is MEASURED until the signed card verifies VALID.",
    }


MAX_PR_BODY = 60000  # GitHub rejects PR bodies over 65,536 chars (mill-jobs-land run 39032449478)


def write_manifest(rep: dict, run_id: str, path: Path) -> str:
    """Full per-card landing manifest (what the PR body used to list). Returns its sha256."""
    doc = {"run_id": run_id, "staged_files": rep["staged_files"], "landed": rep["landed"],
           "skipped": rep["skipped"], "axes": rep["axes"], "signed_here": False, "writes_board": False}
    data = (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def short_pr_body(rep: dict, run_id: str, manifest_path: str, manifest_sha: str) -> str:
    per_axis = Counter(r["axis"] for r in rep["landed"])
    quotable = sum(1 for r in rep["landed"] if r.get("quotable"))
    lines = [
        f"Lands **{len(rep['landed'])}** UNSIGNED mill cards from run `{run_id}` "
        f"(staged {rep['staged_files']}, skipped {len(rep['skipped'])}; quotable n>=30: {quotable}).",
        "",
        "Per axis: " + ", ".join(f"{a} {n}" for a, n in sorted(per_axis.items())),
        "",
        f"Full per-card manifest (model, axis, n, accuracy, skips): `{manifest_path}` sha256 `{manifest_sha}`.",
        "",
        "Nothing here is MEASURED until a signed card verifies VALID under the live DID with n>=30 and a current "
        "v0.2 admission receipt. Human merge is the only gate.",
    ]
    return "\n".join(lines) + "\n"


def cap_body(body: str) -> str:
    if len(body) <= MAX_PR_BODY:
        return body
    return body[:MAX_PR_BODY] + "\n\n_(truncated to fit GitHub's PR body limit; see land-report.json)_\n"


def pr_body(rep: dict, mill_report: dict | None, run_id: str) -> str:
    lines = [
        f"Lands **{len(rep['landed'])}** UNSIGNED mill cards from `hub-queue-mill` run `{run_id}` into "
        "`public/interop/mill-cards-unsigned/` (the inbox `scripts/sign_mill_cards.py` reads).",
        "",
        "Sign: `hf-fin-shells-measure.yml` (target=mill) is dispatched for this branch — OIDC → `/api/board-sign`, "
        "signed cards are pushed back here as `public/interop/mill-cards-signed/signed-*.json`. "
        "The signer's run is titled `sign mill <this branch>`; head branch master means master's code signed.",
        "",
        "Nothing here is MEASURED. A hub-queue (id, axis) cell flips only after merge, and only if the signed card "
        "verifies VALID under the live DID with n≥30 and its current v0.2 admission receipt revalidates "
        "(`hub-queue-flip.yml`). n<30 is unquotable. TIE is never a win.",
        "",
        "| model | axis | n | accuracy | quotable |",
        "|---|---|---:|---:|---|",
    ]
    for r in rep["landed"]:
        lines.append(f"| `{r['model']}` | {r['axis']} | {r['n']} | {r['accuracy']} | {'yes' if r['quotable'] else 'no (n<30)'} |")
    if rep["skipped"]:
        lines += ["", f"Skipped {len(rep['skipped'])}:"]
        for r in rep["skipped"]:
            lines.append(f"- `{r['file']}` — {r['reason']}")
    if mill_report:
        hist = Counter(str(s.get("reason", ""))[:80] for s in mill_report.get("skips", []))
        grade_candidates, graded = mill_report_counts(mill_report)
        lines += [
            "",
            f"Mill run: queue_n={mill_report.get('queue_n')} picked={mill_report.get('picked')} "
            f"grade_candidates={grade_candidates if grade_candidates is not None else 'unknown'} "
            f"graded={graded if graded is not None else 'unknown'} "
            f"staged_unsigned={len(mill_report.get('staged_unsigned') or [])}",
            "",
            "Skip histogram:",
        ]
        for reason, n in hist.most_common():
            lines.append(f"- {n} × {reason}")
    lines += ["", "Opened by `hub-queue-land.yml`. Human merge is the only gate; this PR was opened with GITHUB_TOKEN so CI must be triggered by a push or `gh workflow run` if required."]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--staged", required=True, help="downloaded hub-queue-mill artifact dir")
    ap.add_argument("--inbox", default=str(INBOX))
    ap.add_argument("--signed", default=str(SIGNED))
    ap.add_argument("--run-id", default="")
    ap.add_argument("--pr-body", default="", help="write the PR body markdown here")
    ap.add_argument("--manifest", default="", help="write the full landing manifest here and keep the PR body short")
    ap.add_argument("--github-output", default="", help="append landed=/axis= lines here")
    ap.add_argument("--evidence", default=str(EVIDENCE), help="where item-evidence bundles land")
    ap.add_argument("--require-evidence", action="store_true",
                    help="fail closed on aggregate-only cards (post-2026-09-13 evidence ruling)")
    ap.add_argument("--bank-allowlist", default=str(BANK_ALLOWLIST),
                    help="frozen-bank allowlist a pod card's intake receipt must have been verified against")
    args = ap.parse_args()
    staged = Path(args.staged)
    rep = land(staged, Path(args.inbox), Path(args.signed), args.run_id,
               evidence_dir=Path(args.evidence), require_evidence=args.require_evidence,
               bank_allowlist=Path(args.bank_allowlist))
    mill_report = None
    mr = next(iter(staged.rglob("mill-report.json")), None)
    if mr is not None:
        try:
            mill_report = json.loads(mr.read_text(encoding="utf-8"))
        except Exception:
            mill_report = None
    (staged / "land-report.json").write_text(json.dumps(rep, indent=2) + "\n", encoding="utf-8")
    if args.pr_body:
        if args.manifest:
            msha = write_manifest(rep, args.run_id, Path(args.manifest))
            body = short_pr_body(rep, args.run_id, args.manifest, msha)
        else:
            body = pr_body(rep, mill_report, args.run_id)
        Path(args.pr_body).write_text(cap_body(body), encoding="utf-8")
    axis = rep["axes"][0] if len(rep["axes"]) == 1 else ("multi" if rep["axes"] else "none")
    if args.github_output:
        with open(args.github_output, "a", encoding="utf-8") as fh:
            fh.write(f"landed={len(rep['landed'])}\naxis={axis}\n")
    print(json.dumps({"staged_files": rep["staged_files"], "landed": len(rep["landed"]), "skipped": len(rep["skipped"]), "axis": axis}))
    for s in rep["skipped"]:
        print("SKIP", s["file"], s["reason"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
