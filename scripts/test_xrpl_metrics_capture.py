#!/usr/bin/env python3
"""Local capture preserves the exact input without promoting its source clock.

All response bodies are synthetic. No network, signer, public tree or historical
card is used. Captured output must equal the ordinary adapter projection.
"""
from __future__ import annotations

import hashlib
import json
import os
import stat
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from adapters import xrpl

SOURCE_TIME = "2026-08-28T09:06:28.399Z"


def metrics_bytes(source_time=SOURCE_TIME):
    data = {
        "updatedAt": source_time,
        "assetCount": 1,
        "totalTvl": 123.5,
        "assets": [{
            "symbol": "EURQ",
            "issuerAddress": "rDk1xiArDMjDqnrR2yWypwQAKg4mKnQYvs",
            "issuer": "Example émetteur",
            "holders": 8,
            "supply": "42.5000",
            "assetClass": "Stablecoin",
            "verifiedVia": "Bidirectional domain match",
            "verifiedDomain": "example.test",
        }],
    }
    # Deliberate CRLF, indentation and UTF-8: reserialization is not retention.
    return (json.dumps(data, ensure_ascii=False, indent=3).replace("\n", "\r\n") + "\r\n").encode("utf-8")


def json_file(path):
    return json.loads(path.read_text(encoding="utf-8"))


def encoded_projection(out):
    return json.dumps(out, sort_keys=True, ensure_ascii=False).encode("utf-8")


class XrplMetricsCaptureTest(unittest.TestCase):
    def test_exact_response_is_bound_to_unchanged_projection_and_separate_clock(self):
        raw = metrics_bytes()
        with patch.object(xrpl, "_get", return_value=(200, raw)):
            ordinary = xrpl.collect()
        with tempfile.TemporaryDirectory() as d:
            capture = Path(d) / "capture"
            before = datetime.now(timezone.utc)
            with patch.object(xrpl, "_get", return_value=(200, raw)) as fetch:
                out = xrpl.collect(capture_dir=capture)
            after = datetime.now(timezone.utc)
            fetch.assert_called_once_with(xrpl.METRICS_URL)
            self.assertEqual(raw, (capture / "response.body").read_bytes())
            receipt = json_file(capture / "capture.json")
            projection = json_file(capture / "projection.json")
            output_raw = (capture / "adapter-output.json").read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), receipt["body_sha256"])
            self.assertEqual(len(raw), receipt["body_bytes"])
            self.assertEqual(receipt["body_sha256"], projection["body_sha256"])
            self.assertEqual(hashlib.sha256(output_raw).hexdigest(), projection["adapter_output_sha256"])
            self.assertEqual(json.loads(output_raw), out)
            self.assertEqual(encoded_projection(ordinary), encoded_projection(out))
            received_at = datetime.fromisoformat(receipt["received_at"].replace("Z", "+00:00"))
            self.assertLessEqual(before, received_at)
            self.assertLessEqual(received_at, after)
            self.assertEqual(SOURCE_TIME, projection["source_updated_at"])
            self.assertEqual("NOT_ESTABLISHED", projection["per_asset_measurement_time"])
            self.assertEqual("NOT_PUBLISHED_BY_CAPTURE", receipt["publication_state"])
            self.assertEqual({SOURCE_TIME}, {leaf["as_of"] for leaf in out["leaves"]})
            self.assertNotIn(str(capture), json.dumps(out))
            if os.name == "posix":
                self.assertEqual(0o700, stat.S_IMODE(capture.stat().st_mode))
                for path in capture.iterdir():
                    self.assertEqual(0o600, stat.S_IMODE(path.stat().st_mode))

    def test_malformed_success_is_retained_before_existing_parse_failure(self):
        for raw, error in ((b'{"broken":', json.JSONDecodeError),
                           (b"\xff\xfe", UnicodeDecodeError),
                           (b"[]", TypeError)):
            with self.subTest(raw=raw), tempfile.TemporaryDirectory() as d:
                capture = Path(d) / "capture"
                with patch.object(xrpl, "_get", return_value=(200, raw)) as fetch:
                    with self.assertRaises(error):
                        xrpl.collect(capture_dir=capture)
                fetch.assert_called_once_with(xrpl.METRICS_URL)
                self.assertEqual(raw, (capture / "response.body").read_bytes())
                self.assertEqual(200, json_file(capture / "capture.json")["http_status"])
                self.assertEqual({"response.body", "capture.json"}, {p.name for p in capture.iterdir()})

    def test_non_200_and_transport_failure_keep_unknown_source_time_and_projection(self):
        for code, raw in ((503, b"upstream unavailable\r\n"), (0, b"connection timed out")):
            with self.subTest(code=code), tempfile.TemporaryDirectory() as d:
                capture = Path(d) / "capture"
                with patch.object(xrpl, "_get", return_value=(code, raw)):
                    ordinary = xrpl.collect()
                    out = xrpl.collect(capture_dir=capture)
                self.assertEqual(encoded_projection(ordinary), encoded_projection(out))
                self.assertEqual(raw, (capture / "response.body").read_bytes())
                receipt = json_file(capture / "capture.json")
                self.assertEqual(code, receipt["http_status"])
                self.assertEqual("http_response_body" if code else "transport_diagnostic", receipt["body_kind"])
                projection = json_file(capture / "projection.json")
                self.assertIsNone(projection["source_updated_at"])
                self.assertFalse(projection["metrics_ok"])
                self.assertEqual({None}, {leaf["as_of"] for leaf in out["leaves"]})
                self.assertTrue(all("xrpl.fi_row" in leaf["unmeasured"] for leaf in out["leaves"]))

    def test_feed_clock_change_does_not_establish_new_per_asset_measurement(self):
        with tempfile.TemporaryDirectory() as d:
            captures = []
            outputs = []
            for i, source_time in enumerate((SOURCE_TIME, "2026-11-22T06:00:16.264Z", None)):
                capture = Path(d) / str(i)
                with patch.object(xrpl, "_get", return_value=(200, metrics_bytes(source_time))):
                    outputs.append(xrpl.collect(capture_dir=capture))
                captures.append(json_file(capture / "projection.json"))
                self.assertEqual(source_time, captures[-1]["source_updated_at"])
                self.assertEqual("NOT_ESTABLISHED", captures[-1]["per_asset_measurement_time"])
                self.assertEqual({source_time}, {leaf["as_of"] for leaf in outputs[-1]["leaves"]})
            payloads = [next(l["payload"] for l in o["leaves"] if l["payload"]["symbol"] == "EURQ")
                        for o in outputs]
            self.assertEqual(payloads[0], payloads[1])
            self.assertEqual(payloads[0], payloads[2])
            self.assertEqual(3, len({c["body_sha256"] for c in captures}))

    def test_capture_in_checkout_or_symlink_into_checkout_is_rejected_before_fetch(self):
        repo = HERE.parent
        with tempfile.TemporaryDirectory() as d:
            alias = Path(d) / "checkout-alias"
            alias.symlink_to(repo, target_is_directory=True)
            for path in (repo / "public" / "private-capture", alias / "private-capture"):
                with self.subTest(path=path), patch.object(xrpl, "_get") as fetch:
                    with self.assertRaisesRegex(ValueError, "outside the repository"):
                        xrpl.collect(capture_dir=path)
                    fetch.assert_not_called()
                    self.assertFalse(path.exists())

    def test_existing_capture_is_never_overwritten_or_refetched(self):
        with tempfile.TemporaryDirectory() as d:
            capture = Path(d) / "capture"
            with patch.object(xrpl, "_get", return_value=(200, metrics_bytes())):
                xrpl.collect(capture_dir=capture)
            saved = {p.name: p.read_bytes() for p in capture.iterdir()}
            with patch.object(xrpl, "_get") as fetch:
                with self.assertRaisesRegex(ValueError, "refusing overwrite"):
                    xrpl.collect(capture_dir=capture)
            fetch.assert_not_called()
            self.assertEqual(saved, {p.name: p.read_bytes() for p in capture.iterdir()})

    def test_other_git_checkout_is_rejected_before_fetch(self):
        with tempfile.TemporaryDirectory() as d:
            other_repo = Path(d) / "other-checkout"
            (other_repo / "public").mkdir(parents=True)
            # Git worktrees use a .git file rather than a directory.
            (other_repo / ".git").write_text("gitdir: example\n")
            with patch.object(xrpl, "_get") as fetch:
                with self.assertRaisesRegex(ValueError, "outside every Git checkout"):
                    xrpl.collect(capture_dir=other_repo / "public" / "capture")
            fetch.assert_not_called()
            self.assertFalse((other_repo / "public" / "capture").exists())

    def test_file_collision_is_detected_without_overwriting_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            capture = Path(d) / "capture"
            def fetched(_url):
                (capture / "response.body").write_bytes(b"existing evidence")
                return 200, metrics_bytes()
            with patch.object(xrpl, "_get", side_effect=fetched):
                with self.assertRaises(FileExistsError):
                    xrpl.collect(capture_dir=capture)
            self.assertEqual(b"existing evidence", (capture / "response.body").read_bytes())
            self.assertFalse((capture / "capture.json").exists())

    def test_directory_symlink_swap_during_fetch_cannot_redirect_capture(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            capture = base / "capture"
            retained = base / "original-capture"
            public = base / "other-site" / "public"
            public.mkdir(parents=True)
            raw = metrics_bytes()
            def fetched(_url):
                capture.rename(retained)
                capture.symlink_to(public, target_is_directory=True)
                return 200, raw
            with patch.object(xrpl, "_get", side_effect=fetched):
                out = xrpl.collect(capture_dir=capture)
            self.assertEqual([], list(public.iterdir()))
            self.assertEqual(raw, (retained / "response.body").read_bytes())
            self.assertEqual(out, json_file(retained / "adapter-output.json"))
            self.assertEqual({"response.body", "capture.json", "adapter-output.json", "projection.json"},
                             {p.name for p in retained.iterdir()})

    def test_ancestor_symlink_swap_before_open_cannot_redirect_capture(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            safe = base / "safe-parent"
            (safe / "leafparent").mkdir(parents=True)
            public = base / "other-site" / "public"
            (public / "leafparent").mkdir(parents=True)
            capture = safe / "leafparent" / "capture"
            real_open = os.open
            swapped = False
            def open_after_swap(path, flags, *args, **kwargs):
                nonlocal swapped
                if path == "safe-parent" and not swapped:
                    safe.rename(base / "original-parent")
                    safe.symlink_to(public, target_is_directory=True)
                    swapped = True
                return real_open(path, flags, *args, **kwargs)
            with patch.object(xrpl.os, "open", side_effect=open_after_swap):
                with patch.object(xrpl, "_get") as fetch:
                    with self.assertRaises(OSError):
                        xrpl.collect(capture_dir=capture)
                    fetch.assert_not_called()
            self.assertTrue(swapped)
            self.assertEqual([], list((public / "leafparent").iterdir()))
            self.assertFalse((base / "original-parent" / "leafparent" / "capture").exists())

    def test_requested_capture_write_failure_halts_instead_of_silent_evidence_loss(self):
        with tempfile.TemporaryDirectory() as d:
            with patch.object(xrpl, "_get", return_value=(200, metrics_bytes())) as fetch:
                with patch.object(xrpl, "_capture_bytes", side_effect=PermissionError("capture denied")):
                    with self.assertRaises(PermissionError):
                        xrpl.collect(capture_dir=Path(d) / "capture")
            fetch.assert_called_once_with(xrpl.METRICS_URL)

    def test_default_collection_has_no_capture_filesystem_side_effect(self):
        with patch.object(xrpl, "_get", return_value=(200, metrics_bytes())) as fetch:
            with patch.object(xrpl, "_private_capture_directory") as mkdir:
                with patch.object(xrpl, "_capture_bytes") as write:
                    out = xrpl.collect()
        fetch.assert_called_once_with(xrpl.METRICS_URL)
        mkdir.assert_not_called()
        write.assert_not_called()
        self.assertEqual(16, len(out["leaves"]))


if __name__ == "__main__":
    unittest.main()
