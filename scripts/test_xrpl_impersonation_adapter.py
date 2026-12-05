"""Offline tests for the XRPL impersonation-watch adapter (brief G3.2).

Run:  python3 scripts/test_xrpl_impersonation_adapter.py
No network. Replays fixture pages from scripts/adapters/fixtures/xrpl-impersonation/.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

from adapters import xrpl_impersonation as xi  # noqa: E402

FIXTURES = REPO / "scripts" / "adapters" / "fixtures" / "xrpl-impersonation"

FORBIDDEN = re.compile(
    r"\b(oracle|risk|risky|safe|unsafe|compliant|non-compliant|rating|ratings)\b|(?<!UN)MEASURED",
    re.IGNORECASE,
)
VERDICT_WORDS = re.compile(r"\b(fake|scam|fraud|fraudulent)\b", re.IGNORECASE)


def fixture_fetch(url: str) -> bytes:
    offset = url.split("offset=")[1]
    path = FIXTURES / f"xrpscan-tokens-{offset}.json"
    if not path.is_file():
        raise RuntimeError(f"no fixture for {url}")
    return path.read_bytes()


def canon(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def check(cond: bool, label: str) -> None:
    if not cond:
        raise AssertionError(label)
    print(f"  ok - {label}")


def check_publication_preflight() -> None:
    clean = json.dumps([{"code": "RLUSD", "issuer": xi.VERIFIED["RLUSD"]}]).encode()
    synthetic_contact = "fixture.claimant" + chr(64) + "xrpl-adapter-fixture.org"
    blocked = json.dumps(
        [{"code": "RLUSD", "issuer": xi.VERIFIED["RLUSD"], "contact": synthetic_contact}]
    ).encode()

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        retained = {
            xi.SNAPSHOT_REL: b"retained snapshot",
            xi.MANIFEST_REL: b"retained manifest",
            xi.MIRRORS_REL / "xrpscan-tokens-0.json": b"retained mirror",
            xi.MIRRORS_REL / "xrpscan-tokens-0.json.meta.json": b"retained sidecar",
        }
        for rel, content in retained.items():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_bytes(content)

        def fetch_live(url: str) -> bytes:
            return blocked if "offset=100" in url else clean

        with patch.object(xi, "_default_fetch", fetch_live), patch.dict("os.environ", {"THIRD_PARTY_GUARD_IDS": ""}):
            held = xi.collect(root, scan_limit=200)
        check(held["sidecar"] == {
            "status": xi.PRIVACY_HOLD, "pack": xi.PACK, "reason": "PUBLICATION_PRIVACY_FINDING",
        } and held["leaves"] == [], "late finding yields a diagnostic-only hold")
        check(
            {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()} == retained,
            "the entire batch leaves existing mirrors, snapshot and manifest byte-identical",
        )

        with patch.object(xi, "_default_fetch", return_value=clean), patch.object(
            xi, "_preflight_mirrors", side_effect=OSError
        ):
            uncheckable = xi.collect(root, scan_limit=100)
        check(
            uncheckable["sidecar"]["reason"] == "PUBLICATION_PREFLIGHT_UNCHECKABLE"
            and not uncheckable["leaves"]
            and {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()} == retained,
            "unavailable scanner also holds without writes",
        )

        with patch.object(xi, "_default_fetch", return_value=clean), patch.dict(
            "os.environ", {"THIRD_PARTY_GUARD_IDS": ""}
        ):
            accepted = xi.collect(root, scan_limit=100)
        mirror = root / xi.MIRRORS_REL / "xrpscan-tokens-0.json"
        snapshot = json.loads((root / xi.SNAPSHOT_REL).read_bytes())
        digest = snapshot["scan_coverage"]["page_digests"][0]
        check(
            accepted["sidecar"]["status"] == "PROBED"
            and mirror.read_bytes() == clean
            and digest["sha256"] == hashlib.sha256(clean).hexdigest()
            and digest["raw_archive"] == "mirrors/xrpscan-tokens-0.json",
            "clean input retains its original bytes, digest and public archive reference",
        )


def main() -> None:
    result = xi.collect(root=REPO, fetch=fixture_fetch, scan_limit=300)
    sidecar = result["sidecar"]
    leaves = result["leaves"]

    print("sidecar:")
    check(sidecar["status"] == "PROBED", "status PROBED")
    check(sidecar["pages_ok"] == 3 and sidecar["pages_uncheckable"] == 0, "3 pages ok, 0 uncheckable")
    check(sidecar["n_scanned"] == 9, "n_scanned is the 9 fixture rows, not the 300-row request capacity")
    check(sidecar["hits"] == 4, "4 watched-code hits (RLUSD x2, AUDD x1, XSGD x1)")
    check(sidecar["not_in_verified_set"] == 2, "exactly 2 NOT_IN_VERIFIED_SET (RLUSD + XSGD)")
    check(sidecar["unmeasured"] == 0, "0 UNMEASURED — all four codes have archived verified issuers")
    check(sidecar["mirrors_written"] == 0, "replay writes no mirrors")

    print("leaf shapes:")
    # 1 summary + 2 mismatches
    check(len(leaves) == 3, "3 leaves total")
    for leaf in leaves:
        check(set(leaf) == {"surface", "subject", "as_of", "source_urls", "payload", "unmeasured", "tags"},
              f"leaf envelope keys ({leaf['payload']['kind']})")
        check(leaf["surface"] == "public.notice", "surface public.notice")
        check(isinstance(leaf["source_urls"], list) and leaf["source_urls"], "source_urls non-empty")
        check(isinstance(leaf["unmeasured"], list), "unmeasured list present")
        check(len(canon(leaf["payload"])) <= 3072, f"payload <=3072 bytes ({leaf['payload']['kind']})")

    kinds = [leaf["payload"]["kind"] for leaf in leaves]
    check(kinds[0] == "csoai.xrpl-impersonation-scan/0.1", "first leaf is the summary")
    summary = leaves[0]["payload"]
    check(summary["status"] == "PROBED", "summary status PROBED")
    check(summary["counts"]["RLUSD"] == {"matches": 1, "not_in_verified_set": 1, "unmeasured": 0},
          "RLUSD counts 1 match / 1 not-in-verified-set")
    check(summary["counts"]["AUDD"]["matches"] == 1, "AUDD fixture uses the verified issuer -> MATCH")
    check(summary["counts"]["XSGD"]["not_in_verified_set"] == 1, "XSGD 10B issuer counted as not-in-verified-set")
    check("long_tail" in summary["scan_coverage"], "long-tail caveat recorded")
    check(summary["scan_coverage"]["page_digest_count"] == 3, "3 page digests pinned")

    print("digest-pinned coverage + uncheckable pages:")
    def flaky_fetch(url: str) -> bytes:
        if "offset=100" in url:
            raise OSError("page dropped")
        return fixture_fetch(url)
    flaky = xi.collect(root=REPO, fetch=flaky_fetch, scan_limit=300)
    fs = flaky["sidecar"]
    check(fs["status"] == "PROBED", "flaky run still PROBED")
    check(fs["pages_ok"] == 2 and fs["pages_uncheckable"] == 1, "1 page UNCHECKABLE, scan continues")
    cov = flaky["leaves"][0]["payload"]["scan_coverage"]
    check(cov["uncheckable_offsets"] == [100], "uncheckable offset named")
    check(cov["page_digest_count"] == 2, "only fetched pages digest-pinned")

    print("exact row accounting:")
    def partial_fetch(url: str) -> bytes:
        offset = int(url.split("offset=")[1])
        if offset == 0:
            return json.dumps([{"code": "OTHER", "issuer": "rFixture"}]).encode()
        return b"[]"
    partial = xi.collect(root=REPO, fetch=partial_fetch, scan_limit=200)
    check(partial["sidecar"]["n_scanned"] == 1, "partial final page counts actual rows, not page capacity")

    print("classification:")
    mismatch = next(leaf for leaf in leaves if leaf["payload"]["kind"] == "csoai.xrpl-impersonation-mismatch/0.1")
    mp = mismatch["payload"]
    check(mp["status"] == "DISCOVERED", "mismatch status DISCOVERED")
    check(mp["code"] == "RLUSD" and mp["issuer"] == "rGovFdpM9LHE5U6DJVR3mLcpAMAxTJffWH", "mismatch identity")
    check(mp["verified_issuer"] == "rMxCKbEDwqr76QuheSUMdEGf4B9xJ8m5De", "verified issuer carried")
    check("UNMEASURED" in mp["wording"], "mismatch wording keeps legitimacy UNMEASURED")
    check(mp["first_seen_in_window"] == "2025-01-09T10:29:28.090Z", "first_seen_in_window from createdAt")
    check(f"https://xrpscan.com/token/{mp['code']}.{mp['issuer']}" in mismatch["source_urls"],
          "xrpscan token URL in source_urls")

    xsgd = next(leaf for leaf in leaves
                if leaf["payload"]["kind"] == "csoai.xrpl-impersonation-mismatch/0.1"
                and leaf["payload"]["code"] == "XSGD")
    xp = xsgd["payload"]
    check(xp["issuer"] == "rXSGdyyEPVeBV6oux4gh6W3rDVM2FyKGe", "XSGD 10B mismatch identity")
    check(xp["verified_issuer"] == "rK67JczCpaYXVtfw3qJVmqwpSfa1bYTptw", "XSGD verified issuer carried")
    check("entry-1" in xsgd["tags"], "XSGD mismatch tagged entry-1")
    check("issuer-site-published" in xp["verified_method"], "verified method disclosed on the card")
    check("UNMEASURED" in xp["wording"], "XSGD wording keeps legitimacy UNMEASURED")
    check(xp["classification"] == "NOT_IN_VERIFIED_SET", "brief vocabulary on the card")

    print("never-raises:")
    def dark_fetch(url: str) -> bytes:
        raise OSError("network dark")

    with tempfile.TemporaryDirectory() as tmp:
        dark = xi.collect(root=tmp, fetch=dark_fetch, scan_limit=200)
        check(dark["leaves"] == [] and dark["sidecar"]["status"] == "ABSENT", "dark + no snapshot -> ABSENT")
        # committed snapshot present -> SNAPSHOT_REPLAY with leaves
        snap_dir = Path(tmp) / xi.SNAPSHOT_REL.parent
        snap_dir.mkdir(parents=True, exist_ok=True)
        replay_src = xi.collect(root=REPO, fetch=fixture_fetch, scan_limit=300)
        # rebuild a snapshot dict the way collect() persists it: rerun live-ish by hand
        snapshot = {
            "schema": "csoai.xrpl-impersonation-scan/0.2",
            "generated_at": "2026-09-12T00:00:00Z",
            "scan_coverage": {"source": "api.xrpscan.com/api/v1/tokens", "window": "top-300 by holders ranking",
                              "n_scanned": 300, "pages_ok": 3, "pages_uncheckable": 0, "long_tail": xi.LONG_TAIL_NOTE},
            "verified_issuers": xi.VERIFIED,
            "hits": [], "mismatches": [], "unmeasured": [],
        }
        (snap_dir / "latest.json").write_text(json.dumps(snapshot))
        dark2 = xi.collect(root=tmp, fetch=dark_fetch, scan_limit=200)
        check(dark2["sidecar"]["status"] == "SNAPSHOT_REPLAY", "dark + snapshot -> SNAPSHOT_REPLAY")
        check(len(dark2["leaves"]) == 1 and dark2["leaves"][0]["payload"]["replay_from_snapshot"] is True,
              "replay summary leaf flagged")
    check(replay_src["sidecar"]["status"] == "PROBED", "replay source run unaffected")

    print("doctrine:")
    for leaf in leaves + dark2["leaves"]:
        blob = json.dumps(leaf, ensure_ascii=False)
        hits = FORBIDDEN.findall(blob)
        check(not hits, f"no forbidden words in leaf {leaf['payload']['kind']}: {hits}")
        check(not VERDICT_WORDS.search(blob), f"no fake/scam/fraud in leaf {leaf['payload']['kind']}")

    print("publication privacy:")
    check_publication_preflight()
    print("\nALL CHECKS PASSED")


if __name__ == "__main__":
    main()
