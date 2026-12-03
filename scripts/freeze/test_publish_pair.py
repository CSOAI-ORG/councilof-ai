# SPDX-License-Identifier: Apache-2.0
"""Offline failure controls for the existing HF capsule publisher."""
import tempfile
from pathlib import Path
import unittest

from publish_pair import publish_pair


class FakeApi:
    def __init__(self, fail_on=None):
        self.calls = []
        self.fail_on = fail_on

    def create_repo(self, repo_id, **kwargs):
        self.calls.append(("create", repo_id))

    def upload_folder(self, *, path_in_repo, **kwargs):
        self.calls.append(("upload", path_in_repo))
        if self.fail_on == path_in_repo:
            raise RuntimeError("simulated failed upload")


class PublishTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.w = Path(self.tmp.name)
        (self.w / "today").mkdir()
        (self.w / "batch").mkdir()
        (self.w / "batch" / "record.json").write_text("{}")

    def prepare(self, kind):
        (self.w / "today" / f"{kind}.jsonl.gz").write_bytes(b"frozen")
        (self.w / "today" / f"{kind}.meta.json").write_text("{}")

    def publish(self, api, kind, mode="FLUID", have_batch=True):
        return publish_pair(
            api, repo_id="csoai/test-publisher", workdir=self.w,
            day="2026-12-03", kind=kind, mode=mode, have_batch=have_batch,
        )

    def test_eee_batch_precedes_manifest(self):
        self.prepare("manifest")
        api = FakeApi()
        self.publish(api, "manifest", "FROZEN")
        self.assertEqual(api.calls, [
            ("create", "csoai/test-publisher"),
            ("upload", "batches/2026-12-03-frozen"),
            ("upload", "manifests/2026-12-03"),
        ])

    def test_subject_batch_precedes_snapshot(self):
        self.prepare("snapshot")
        api = FakeApi()
        self.publish(api, "snapshot")
        self.assertEqual([x[1] for x in api.calls if x[0] == "upload"], [
            "batches/2026-12-03-fluid",
            "snapshots/2026-12-03",
        ])

    def test_failed_eee_batch_never_advances_manifest(self):
        self.prepare("manifest")
        api = FakeApi(fail_on="batches/2026-12-03-fluid")
        with self.assertRaisesRegex(RuntimeError, "simulated failed upload"):
            self.publish(api, "manifest")
        self.assertEqual([x[1] for x in api.calls if x[0] == "upload"], [
            "batches/2026-12-03-fluid",
        ])

    def test_failed_subject_batch_never_advances_snapshot(self):
        self.prepare("snapshot")
        api = FakeApi(fail_on="batches/2026-12-03-fluid")
        with self.assertRaisesRegex(RuntimeError, "simulated failed upload"):
            self.publish(api, "snapshot")
        self.assertEqual([x[1] for x in api.calls if x[0] == "upload"], [
            "batches/2026-12-03-fluid",
        ])

    def test_no_delta_fluid_advances_baseline_without_batch(self):
        self.prepare("manifest")
        api = FakeApi()
        self.publish(api, "manifest", have_batch=False)
        self.assertEqual([x[1] for x in api.calls if x[0] == "upload"], [
            "manifests/2026-12-03",
        ])

    def test_no_first_frozen_batch_never_publishes(self):
        self.prepare("manifest")
        api = FakeApi()
        with self.assertRaisesRegex(ValueError, "without its batch"):
            self.publish(api, "manifest", "FROZEN", False)
        self.assertEqual(api.calls, [])

    def test_missing_batch_file_never_publishes(self):
        self.prepare("snapshot")
        (self.w / "batch" / "record.json").unlink()
        api = FakeApi()
        with self.assertRaisesRegex(ValueError, "record.json"):
            self.publish(api, "snapshot")
        self.assertEqual(api.calls, [])

    def test_missing_baseline_file_never_publishes(self):
        self.prepare("manifest")
        (self.w / "today" / "manifest.meta.json").unlink()
        api = FakeApi()
        with self.assertRaisesRegex(ValueError, "missing frozen source"):
            self.publish(api, "manifest")
        self.assertEqual(api.calls, [])

    def test_invalid_date_rejected_before_any_write(self):
        self.prepare("manifest")
        api = FakeApi()
        with self.assertRaises(ValueError):
            publish_pair(
                api, repo_id="csoai/test-publisher", workdir=self.w,
                day="2026-02-30", kind="manifest", mode="FLUID",
                have_batch=True,
            )
        self.assertEqual(api.calls, [])


if __name__ == "__main__":
    unittest.main()
