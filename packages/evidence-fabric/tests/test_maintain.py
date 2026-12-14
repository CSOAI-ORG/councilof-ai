# SPDX-License-Identifier: Apache-2.0
"""Offline maintenance interruption checks; live probes and external effects are not run."""
import copy
from datetime import datetime
import fcntl
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

FABRIC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FABRIC))
import event as E
import maintain


class MaintenanceCheckpoints(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.src = self.root / "example" / "batch"
        self.dst = self.root / "example" / "batch.d7"
        self.src.mkdir(parents=True)
        self.today = "2020-09-08"
        self.event = E.build(
            subject={"kind": "package", "locator": "pkg:pypi/example"},
            claim={"text": "The retained registry observation can be compared.", "read_at": "2020-09-08T12:00:00Z"},
            method={"id": "fixture", "version": "1", "holder": "csoai"},
            declared={"version": "1"}, observed={"status": "not queried"},
            state="UNMEASURED", limits=["Offline test fixture; no registry request was made."],
        )
        E.write_jsonl(str(self.src / "events.jsonl"), [self.event])
        parent = E.batch_record("example", str(self.src / "events.jsonl"), "2020-09-01T00:00:00Z")
        self.write(self.src / "batch.json", parent)
        self.write(self.src / "batch.signed.json", {"fixture": "discovery marker only; not a verified signature"})
        self.write(self.src / "release-targets.json", [])
        maintain.plan(str(self.root))
        self.row = {"batch": "example/batch", "check": "d7", "next_read_utc": "2020-09-08T00:00:00Z"}
        self.real_subprocess_run = subprocess.run

    @staticmethod
    def write(path, value):
        path.write_text(json.dumps(value) + "\n", encoding="utf-8")

    def artifact_bytes(self):
        return {str(p.relative_to(self.root)): p.read_bytes() for p in self.root.rglob("*")
                if p.is_file() and p.name != ".maintenance.lock"}

    def make_checkpoint(self, metadata=True):
        self.dst.mkdir()
        shutil.copyfile(self.src / "release-targets.json", self.dst / "release-targets.json")
        E.write_jsonl(str(self.dst / "release.events.jsonl"), [self.event])
        E.write_jsonl(str(self.dst / "events.jsonl"), [self.event])
        batch = E.batch_record("example", str(self.dst / "events.jsonl"), "2020-09-08T12:00:00Z")
        if metadata:
            batch["maintenance_of"] = {"batch": "example/batch", "check": "d7", "scheduled_utc": "2020-09-08T00:00:00Z"}
        self.write(self.dst / "batch.json", batch)
        return batch

    def offline_probe(self, args, **kwargs):
        if Path(args[1]).name == "release_parity.py":
            kwargs["stdout"].write(json.dumps(self.event) + "\n")
            return subprocess.CompletedProcess(args, 0)
        if Path(args[1]).name == "batch.py":
            return self.real_subprocess_run(args, **kwargs)
        self.fail("Unexpected external operation: " + repr(args))

    def test_existence_only_checkpoint_stays_due_and_is_preserved(self):
        self.make_checkpoint(metadata=False)
        before = self.artifact_bytes()
        self.assertEqual(maintain.due(str(self.root), self.today)[0]["checkpoint"]["state"], "INVALID")
        with patch.object(maintain.subprocess, "run", side_effect=AssertionError("must not rerun")):
            result = maintain.run(str(self.root), self.today, None)
        self.assertEqual(result[0]["state"], "LOCAL_REVIEW_REQUIRED")
        self.assertIsNone(result[0]["out"])
        self.assertEqual(before, self.artifact_bytes())

    def test_parent_check_and_scheduled_date_must_all_match(self):
        batch = self.make_checkpoint()
        for field, value in (("batch", "different/batch"), ("check", "d30"), ("scheduled_utc", "2020-09-09T00:00:00Z")):
            with self.subTest(field=field):
                changed = copy.deepcopy(batch)
                changed["maintenance_of"][field] = value
                self.write(self.dst / "batch.json", changed)
                result = maintain.checkpoint(str(self.root), self.row)
                self.assertEqual(result["state"], "INVALID")
                self.assertIn("parent/check/date", result["errors"][0])

    def test_parent_plan_binding_change_is_not_silently_adopted(self):
        self.make_checkpoint()
        parent = json.loads((self.src / "batch.json").read_text())
        parent["events_file"]["sha256"] = "0" * 64
        self.write(self.src / "batch.json", parent)
        self.assertEqual(maintain.checkpoint(str(self.root), self.row)["state"], "INVALID")

    def test_digest_bytes_count_ids_and_states_use_canonical_event_code(self):
        batch = self.make_checkpoint()
        mutations = [
            ("digest", lambda b: b["events_file"].update(sha256="0" * 64)),
            ("bytes", lambda b: b["events_file"].update(bytes=1)),
            ("count", lambda b: b["events_file"].update(n_events=2)),
            ("bool count", lambda b: b["events_file"].update(n_events=True)),
            ("event ids", lambda b: b.update(event_ids=["sha256:" + "0" * 64])),
            ("state counts", lambda b: b.update(state_counts={"CONSISTENT": 1})),
        ]
        for name, change in mutations:
            with self.subTest(name=name):
                changed = copy.deepcopy(batch)
                change(changed)
                self.write(self.dst / "batch.json", changed)
                self.assertEqual(maintain.checkpoint(str(self.root), self.row)["state"], "INVALID")

    def test_malformed_checkpoint_is_reported_without_rewriting(self):
        self.make_checkpoint()
        for raw in ("{", "[]", "null"):
            with self.subTest(raw=raw):
                (self.dst / "batch.json").write_text(raw)
                before = self.artifact_bytes()
                result = maintain.pending(str(self.root), self.today)[0]
                self.assertEqual(result["state"], "LOCAL_REVIEW_REQUIRED")
                self.assertTrue(result["checkpoint"]["errors"])
                self.assertEqual(before, self.artifact_bytes())

    def test_event_changes_and_omitted_probe_output_are_detected(self):
        self.make_checkpoint()
        changed = copy.deepcopy(self.event)
        changed["claim"]["text"] = "A different retained observation."
        changed["event_id"] = E.compute_event_id(changed)
        E.write_jsonl(str(self.dst / "release.events.jsonl"), [self.event, changed])
        result = maintain.checkpoint(str(self.root), self.row)
        self.assertEqual(result["state"], "INVALID")
        self.assertIn("complete retained", result["errors"][0])
        (self.dst / "release.events.jsonl").unlink()
        self.assertEqual(maintain.checkpoint(str(self.root), self.row)["state"], "INVALID")

    def test_changed_saved_target_is_not_a_completed_reread(self):
        self.make_checkpoint()
        self.write(self.dst / "release-targets.json", ["different target"])
        self.assertEqual(maintain.checkpoint(str(self.root), self.row)["state"], "INVALID")

    def test_complete_signed_local_output_is_preserved_and_external_work_stays_unverified(self):
        self.make_checkpoint()
        for name in maintain.DOWNSTREAM_FILES:
            self.write(self.dst / name, {"fixture": "presence alone"})
        before = self.artifact_bytes()
        with patch.object(maintain.subprocess, "run", side_effect=AssertionError("must not rerun")):
            self.assertEqual(maintain.due(str(self.root), self.today), [])
            self.assertEqual(maintain.run(str(self.root), self.today, None), [])
            result = maintain.pending(str(self.root), self.today)[0]
        self.assertEqual(result["state"], "DOWNSTREAM_RECONCILIATION_REQUIRED")
        self.assertTrue(all(s == "PRESENT_UNVERIFIED" for s in result["artifacts"].values()))
        self.assertEqual(result["signature_verification"], "NOT_CHECKED")
        self.assertEqual(result["upload_status"], "UNVERIFIED")
        self.assertEqual(result["recipient_acceptance"], "UNMEASURED")
        self.assertEqual(before, self.artifact_bytes())

    def test_unsigned_complete_output_is_pending_without_a_fresh_probe(self):
        self.make_checkpoint()
        result = maintain.pending(str(self.root), self.today)[0]
        self.assertEqual(result["checkpoint"]["state"], "LOCAL_COMPLETE")
        self.assertEqual(result["artifacts"]["batch.signed.json"], "ABSENT_LOCALLY")
        self.assertIn("before any retry", result["next_action"])

    def test_interruption_between_batch_and_metadata_retains_visible_staging(self):
        before = {p.name: p.read_bytes() for p in self.src.iterdir() if p.is_file()}
        with patch.object(maintain.subprocess, "run", side_effect=self.offline_probe), \
                patch.object(maintain, "_write_json_atomic", side_effect=RuntimeError("interrupted before metadata")):
            with self.assertRaisesRegex(RuntimeError, "interrupted"):
                maintain.run(str(self.root), self.today, None)
        self.assertFalse(self.dst.exists())
        stages = list(self.src.parent.glob(".batch.d7.pending-*"))
        self.assertEqual(len(stages), 1)
        self.assertTrue((stages[0] / "batch.json").exists())
        result = maintain.pending(str(self.root), self.today)[0]
        self.assertEqual(result["state"], "LOCAL_REVIEW_REQUIRED")
        self.assertEqual(result["staging"][0]["checkpoint"]["state"], "INVALID")
        retained = self.artifact_bytes()
        with patch.object(maintain.subprocess, "run", side_effect=AssertionError("must not repeat probe")):
            self.assertEqual(maintain.run(str(self.root), self.today, None)[0]["state"], "LOCAL_REVIEW_REQUIRED")
        self.assertEqual(retained, self.artifact_bytes())
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.src.iterdir() if p.is_file()})

    def test_interruption_before_directory_publication_keeps_complete_stage(self):
        with patch.object(maintain.subprocess, "run", side_effect=self.offline_probe), \
                patch.object(maintain.os, "rename", side_effect=OSError("interrupted before publication")):
            with self.assertRaisesRegex(OSError, "interrupted"):
                maintain.run(str(self.root), self.today, None)
        self.assertFalse(self.dst.exists())
        result = maintain.pending(str(self.root), self.today)[0]
        self.assertEqual(result["staging"][0]["checkpoint"]["state"], "LOCAL_COMPLETE")
        self.assertEqual(result["upload_status"], "UNVERIFIED")

    def test_new_run_publishes_complete_checkpoint_once_using_real_batch_assembler(self):
        with patch.object(maintain.subprocess, "run", side_effect=self.offline_probe):
            result = maintain.run(str(self.root), self.today, None)
        self.assertEqual(result[0]["state"], "LOCAL_COMPLETE")
        self.assertEqual(result[0]["out"], "example/batch.d7")
        self.assertEqual(maintain.checkpoint(str(self.root), self.row)["state"], "LOCAL_COMPLETE")
        self.assertEqual(list(self.src.parent.glob(".batch.d7.pending-*")), [])
        self.assertTrue((self.dst / "render" / "otel.json").is_file())
        before = self.artifact_bytes()
        with patch.object(maintain.subprocess, "run", side_effect=AssertionError("already complete")):
            self.assertEqual(maintain.run(str(self.root), self.today, None), [])
        self.assertEqual(before, self.artifact_bytes())

    def test_future_check_today_waits_without_staging_then_runs_at_scheduled_time(self):
        parent = json.loads((self.src / "batch.json").read_text())
        parent["as_of"] = "2020-09-01T18:30:00Z"
        self.write(self.src / "batch.json", parent)
        maintain.plan(str(self.root))
        row = dict(self.row, next_read_utc="2020-09-08T18:30:00Z")
        before = self.artifact_bytes()
        with patch.object(maintain.datetime, "datetime", wraps=datetime) as clock, \
                patch.object(maintain.subprocess, "run", side_effect=self.offline_probe) as execute:
            for now in ("2020-09-08T06:00:00Z", "2020-09-08T18:29:59.999999Z"):
                with self.subTest(now=now):
                    clock.now.return_value = datetime.fromisoformat(now.replace("Z", "+00:00"))
                    result = maintain.run(str(self.root), self.today, None)
                    self.assertEqual(result[0]["state"], "NOT_YET_DUE", result)
                    self.assertIsNone(result[0]["out"])
                    execute.assert_not_called()
                    self.assertFalse(self.dst.exists())
                    self.assertEqual(list(self.src.parent.glob(".batch.d7.pending-*")), [])
                    self.assertEqual(before, self.artifact_bytes())
                    self.assertEqual(maintain.due(str(self.root), self.today)[0]["state"], "DUE")
                    self.assertEqual(maintain.pending(str(self.root), self.today)[0]["state"], "DUE")
            clock.now.return_value = datetime.fromisoformat("2020-09-08T18:30:00+00:00")
            completed = maintain.run(str(self.root), self.today, None)
        self.assertEqual(completed[0]["state"], "LOCAL_COMPLETE")
        self.assertEqual(completed[0]["out"], "example/batch.d7")
        self.assertEqual(maintain.checkpoint(str(self.root), row)["state"], "LOCAL_COMPLETE")
        self.assertEqual(list(self.src.parent.glob(".batch.d7.pending-*")), [])
        self.assertEqual(maintain.due(str(self.root), self.today), [])

    def test_future_schedule_keeps_existing_interrupted_output_visible(self):
        parent = json.loads((self.src / "batch.json").read_text())
        parent["as_of"] = "2020-09-01T18:30:00Z"
        self.write(self.src / "batch.json", parent)
        maintain.plan(str(self.root))
        stage = self.src.parent / ".batch.d7.pending-fixture"
        stage.mkdir()
        self.write(stage / "batch.json", {"fixture": "interrupted work"})
        before = self.artifact_bytes()
        with patch.object(maintain.datetime, "datetime", wraps=datetime) as clock, \
                patch.object(maintain.subprocess, "run", side_effect=AssertionError("must not rerun")):
            clock.now.return_value = datetime.fromisoformat("2020-09-08T06:00:00+00:00")
            result = maintain.run(str(self.root), self.today, None)
        self.assertEqual(result[0]["state"], "LOCAL_REVIEW_REQUIRED")
        self.assertIsNone(result[0]["out"])
        inventory = maintain.pending(str(self.root), self.today)[0]
        self.assertEqual(inventory["state"], "LOCAL_REVIEW_REQUIRED")
        self.assertEqual(inventory["staging"][0]["directory"], "example/.batch.d7.pending-fixture")
        self.assertEqual(before, self.artifact_bytes())

    def test_missing_census_dependency_does_not_publish_partial_target_coverage(self):
        (self.src / "a2a-card.txt").write_text("https://example.org/card.json\n")
        maintain.plan(str(self.root))
        with patch.object(maintain.subprocess, "run", side_effect=AssertionError("no partial probes")):
            result = maintain.run(str(self.root), self.today, None)
        self.assertEqual(result[0]["state"], "CENSUS_DIR_REQUIRED")
        self.assertFalse(self.dst.exists())
        self.assertEqual(list(self.src.parent.glob(".batch.d7.pending-*")), [])

    def test_overlapping_worker_does_not_start_another_probe(self):
        with (self.root / ".maintenance.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with patch.object(maintain.subprocess, "run", side_effect=AssertionError("already running")):
                result = maintain.run(str(self.root), self.today, None)
        self.assertEqual(result, [{"out": None, "state": "MAINTENANCE_ALREADY_RUNNING"}])

    def test_pending_summary_is_bounded_and_prioritises_local_review(self):
        row = maintain.pending(str(self.root), self.today)[0]
        rows = [dict(copy.deepcopy(row), directory="example/batch-" + str(i)) for i in range(20)]
        rows[-1].update(state="LOCAL_REVIEW_REQUIRED", checkpoint={"state": "INVALID", "errors": ["x" * 1000]})
        summary = maintain.pending_summary(rows)
        self.assertEqual(summary["total"], 20)
        self.assertEqual(summary["omitted"], 10)
        self.assertEqual(len(summary["examples"]), 10)
        self.assertEqual(summary["examples"][0]["state"], "LOCAL_REVIEW_REQUIRED")
        self.assertEqual(len(summary["examples"][0]["errors"][0]), 240)

    def test_existing_cron_reports_pending_on_failure_and_held_work_without_external_effects(self):
        fixture = self.root / "cron-fixture"
        (fixture / "fleet").mkdir(parents=True)
        fake_bin = fixture / "bin"
        fake_bin.mkdir()
        (fixture / "fleet" / "build-pod.env").write_text(
            "BUILD_POD_KEY=unused-fixture\nBUILD_POD_PORT=22\nBUILD_POD_HOST=fixture.invalid\n")
        ssh = fake_bin / "ssh"
        ssh.write_text("#!" + sys.executable + "\n" +
                       "import json, os, pathlib, sys\n"
                       "command = sys.argv[-1]\n"
                       "with open(pathlib.Path(os.environ['MAINTENANCE_TEST_ROOT']) / 'calls', 'a') as out:\n"
                       "    out.write(command + '\\n')\n"
                       "if 'maintain.py pending ' in command:\n"
                       "    print(json.dumps({'counts': {'LOCAL_REVIEW_REQUIRED': 1}}))\n"
                       "elif 'maintain.py run ' in command:\n"
                       "    if os.environ['MAINTENANCE_TEST_MODE'] == 'failed':\n"
                       "        sys.exit(7)\n"
                       "    print(json.dumps([{'out': None, 'state': 'LOCAL_REVIEW_REQUIRED'}]))\n"
                       "else:\n"
                       "    sys.exit(97)\n")
        ssh.chmod(0o700)
        df = fake_bin / "df"
        df.write_text("#!/bin/sh\nprintf 'Filesystem 1M-blocks Used Available Use%% Mounted\\nfixture 10000 0 10000 0%% /\\n'\n")
        df.chmod(0o700)
        script = fixture / "cron.sh"
        # Point fixture-only paths at a task variable; never change HOME or execute SSH.
        script.write_text((FABRIC / "ops" / "maintain-cron.sh").read_text().replace("$HOME", "$MAINTENANCE_TEST_ROOT"))
        for mode, code in (("failed", 1), ("held", 0)):
            with self.subTest(mode=mode):
                log = fixture / "lanes" / "logs" / "stack-evidence-maintain.log"
                log.parent.mkdir(parents=True, exist_ok=True)
                log.write_text("")
                (fixture / "calls").write_text("")
                env = dict(os.environ, MAINTENANCE_TEST_ROOT=str(fixture), MAINTENANCE_TEST_MODE=mode,
                           PATH=str(fake_bin) + os.pathsep + os.environ.get("PATH", ""))
                result = self.real_subprocess_run(["bash", str(script)], env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, code, result.stderr)
                self.assertIn('PENDING {"counts": {"LOCAL_REVIEW_REQUIRED": 1}}', log.read_text())
                self.assertNotIn("NOTHING due", log.read_text())
                if mode == "held":
                    self.assertIn("NO_NEW_LOCAL_BATCH", log.read_text())
                calls = (fixture / "calls").read_text().splitlines()
                self.assertEqual(sum("maintain.py run " in call for call in calls), 1)
                self.assertEqual(sum("maintain.py pending " in call for call in calls), 1)
                self.assertNotIn("sign_record", "\n".join(calls))
                self.assertNotIn("upload_folder", "\n".join(calls))


if __name__ == "__main__":
    unittest.main()
