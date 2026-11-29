#!/usr/bin/env python3
"""Offline controls: a failed listing cannot replace the last mirror receipt."""
import contextlib
import io
import json
import pathlib
import tempfile
import unittest
from unittest import mock

import mirror_fanout as mf


class MirrorRefreshTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="mirror-refresh-control-")
        self.addCleanup(self.directory.cleanup)
        self.root = pathlib.Path(self.directory.name)
        self.artifact = self.root / "public/root.json"
        self.artifact.parent.mkdir(parents=True)
        self.artifact.write_bytes(b'{"source":"fixture"}\n')
        self.manifest = self.root / mf.DEFAULT_MANIFEST_OUT
        self.manifest.parent.mkdir(parents=True)
        self.previous = b'{"as_of":"retained fixture; not a production measurement"}\n'
        self.manifest.write_bytes(self.previous)
        self.proof = pathlib.Path(str(self.manifest) + ".ots")
        self.previous_proof = b"retained proof bytes; fixture does not assert a valid stamp"
        self.proof.write_bytes(self.previous_proof)

    def run_cli(self, fetch, *extra):
        output, errors = io.StringIO(), io.StringIO()
        with mock.patch.object(mf, "anonymous_fetch", side_effect=fetch) as spy:
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
                rc = mf.main(["--root", str(self.root), "--artifact", "public/root.json",
                              "--surface", "huggingface", *extra])
        return rc, output.getvalue(), errors.getvalue(), spy

    def assert_retained(self):
        self.assertEqual(self.manifest.read_bytes(), self.previous)
        self.assertEqual(self.proof.read_bytes(), self.previous_proof)

    @staticmethod
    def response(body, status=200, error=None):
        return lambda url, **kw: mf.FetchResult(url, status, body, error)

    def test_http_401_holds_refresh_and_preserves_manifest_and_proof(self):
        rc, output, errors, spy = self.run_cli(
            self.response(None, 401, "HTTP 401 Unauthorized"))
        self.assertEqual(rc, 2)
        self.assertIn("HELD", errors)
        self.assertIn("huggingface listing unavailable", errors)
        self.assertIn("401", errors)
        self.assertNotIn(mf.NOT_PUBLISHED, output)
        self.assertEqual(spy.call_count, 1)
        self.assert_retained()

    def test_malformed_successful_listing_holds_previous_bytes(self):
        for body in (b"{}", b"not json", b'[{"type":"file","path":7}]'):
            with self.subTest(body=body):
                rc, _, errors, _ = self.run_cli(self.response(body))
                self.assertEqual(rc, 2)
                self.assertIn("listing unavailable", errors)
                self.assert_retained()

    def test_valid_empty_listing_is_not_an_access_failure(self):
        rc, _, errors, spy = self.run_cli(self.response(b"[]"), "--out", "candidate.json")
        self.assertEqual(rc, 0, errors)
        result = json.loads((self.root / "candidate.json").read_bytes())
        self.assertEqual(result["totals"]["artifacts"], 1)
        self.assertEqual(result["totals"][mf.NOT_PUBLISHED], 1)
        self.assertIsNone(result["artifacts"][0]["mirrors"][0]["url"])
        self.assertEqual(spy.call_count, 1)
        self.assert_retained()

    def test_missing_input_cannot_reduce_coverage(self):
        self.artifact.unlink()
        rc, _, errors, spy = self.run_cli(self.response(b"[]"))
        self.assertEqual(rc, 2)
        self.assertIn("missing artifact", errors)
        spy.assert_not_called()
        self.assert_retained()

    def test_later_listing_failure_cannot_publish_a_partial_manifest(self):
        def fetch(url, **kwargs):
            if url.startswith("https://huggingface.co/api/"):
                return mf.FetchResult(url, 200, b"[]", None)
            if url.startswith("https://www.kaggle.com/api/"):
                return mf.FetchResult(url, 401, None, "HTTP 401 Unauthorized")
            raise AssertionError("unexpected external fetch in offline control")
        rc, _, errors, spy = self.run_cli(fetch, "--surface", "kaggle")
        self.assertEqual(rc, 2)
        self.assertIn("kaggle listing unavailable", errors)
        self.assertEqual(spy.call_count, 2)
        self.assert_retained()

    def test_all_listing_parsers_distinguish_valid_empty_from_missing_schema(self):
        for parser, empty in (
            (mf.hf_listing, b"[]"),
            (mf.kaggle_listing, b'{"datasetFiles":[]}'),
            (mf.zenodo_listing, b'{"files":[]}'),
        ):
            with self.subTest(parser=parser.__name__):
                # These injected responses make no network or Zenodo calls.
                valid = parser(self.response(empty))
                self.assertEqual(valid.names, set())
                self.assertIsNone(valid.error)
                invalid = parser(self.response(b"{}"))
                self.assertIsNotNone(invalid.error)

    def test_complete_success_retains_the_normal_write_contract(self):
        source = self.artifact.read_bytes()
        def fetch(url, **kwargs):
            if url.startswith("https://huggingface.co/api/"):
                return mf.FetchResult(url, 200, b'[{"type":"file","path":"root.json"}]', None)
            if url.endswith("/resolve/main/root.json"):
                return mf.FetchResult(url, 200, source, None)
            raise AssertionError("unexpected external fetch in offline control")
        rc, _, errors, spy = self.run_cli(fetch, "--out", "candidate.json")
        self.assertEqual(rc, 0, errors)
        result = json.loads((self.root / "candidate.json").read_bytes())
        self.assertEqual(result["totals"][mf.VERIFIED], 1)
        self.assertEqual(result["artifacts"][0]["sha256"], mf.sha256_bytes(source))
        self.assertEqual(spy.call_count, 2)
        self.assert_retained()


if __name__ == "__main__":
    unittest.main()
