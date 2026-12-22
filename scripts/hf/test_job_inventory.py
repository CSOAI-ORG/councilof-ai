import contextlib
from enum import Enum
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

import yaml


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("job_inventory", Path(__file__).with_name("job_inventory.py"))
inventory = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(inventory)


def job(stage):
    return SimpleNamespace(status=SimpleNamespace(stage=stage))


class InventoryTests(unittest.TestCase):
    def test_scheduling_and_running_prevent_idle(self):
        read = mock.Mock(return_value=[job("SCHEDULING"), job("RUNNING"), job("PENDING")])
        result = inventory.inspect_jobs(read, "csoai")
        self.assertEqual(result, {"listed_jobs": 3, "active_jobs": 3, "terminal_jobs": 0})
        read.assert_called_once_with(namespace="csoai")

    def test_only_known_terminal_stages_allow_idle(self):
        result = inventory.inspect_jobs(
            lambda **_: [job(s) for s in ["COMPLETED", "CANCELED", "ERROR", "DELETED"]], "csoai"
        )
        self.assertEqual(result, {"listed_jobs": 4, "active_jobs": 0, "terminal_jobs": 4})

    def test_valid_empty_inventory_is_distinct_from_failed_inventory(self):
        self.assertEqual(inventory.inspect_jobs(lambda **_: [], "csoai")["active_jobs"], 0)
        with self.assertRaisesRegex(inventory.InventoryUnavailable, "LIST_JOBS_FAILED"):
            inventory.inspect_jobs(mock.Mock(side_effect=TimeoutError("private request context")), "csoai")

    def test_failure_after_partial_iteration_does_not_return_a_subtotal(self):
        def partial(**_):
            yield job("COMPLETED")
            yield job("ERROR")
            raise ConnectionError("private request context")

        with self.assertRaisesRegex(inventory.InventoryUnavailable, "LIST_JOBS_FAILED"):
            inventory.inspect_jobs(partial, "csoai")

    def test_unknown_or_future_stage_blocks_the_whole_inventory(self):
        for stage in ["RETRYING", "NOT_RUNNING", "running", " COMPLETED", "PAUSED"]:
            with self.subTest(stage=stage), self.assertRaisesRegex(
                inventory.InventoryUnavailable, "UNKNOWN_JOB_STAGE"
            ):
                inventory.inspect_jobs(lambda **_: [job("COMPLETED"), job(stage)], "csoai")

    def test_absent_and_malformed_stage_do_not_become_idle(self):
        for value in [None, "", 0, False, {}, []]:
            with self.subTest(stage=value), self.assertRaisesRegex(
                inventory.InventoryUnavailable, "MISSING_JOB_STAGE"
            ):
                inventory.inspect_jobs(lambda **_: [job(value)], "csoai")
        for value in [None, {}, SimpleNamespace(), SimpleNamespace(status=None)]:
            with self.subTest(record=value), self.assertRaises(inventory.InventoryUnavailable):
                inventory.inspect_jobs(lambda **_: [value], "csoai")

    def test_wrong_inventory_shape_never_becomes_empty(self):
        for value in [None, {}, {"jobs": []}, "", b"", 0, False]:
            with self.subTest(response=value), self.assertRaises(inventory.InventoryUnavailable):
                inventory.inspect_jobs(lambda **_: value, "csoai")

    def test_string_enum_and_mapping_stage_use_exact_values(self):
        class Stage(str, Enum):
            SCHEDULING = "SCHEDULING"
            COMPLETED = "COMPLETED"

        result = inventory.inspect_jobs(
            lambda **_: [job(Stage.SCHEDULING), {"status": {"stage": Stage.COMPLETED}}], "csoai"
        )
        self.assertEqual(result, {"listed_jobs": 2, "active_jobs": 1, "terminal_jobs": 1})

    def test_legacy_string_status_still_counts_pending_as_busy(self):
        result = inventory.inspect_jobs(lambda **_: [{"status": "PENDING"}], "csoai")
        self.assertEqual(result["active_jobs"], 1)

    def test_record_limit_refuses_instead_of_truncating_to_idle(self):
        with mock.patch.object(inventory, "MAX_JOB_RECORDS", 2):
            with self.assertRaisesRegex(inventory.InventoryUnavailable, "INVENTORY_LIMIT_EXCEEDED"):
                inventory.inspect_jobs(lambda **_: [job("COMPLETED")] * 3, "csoai")


class CommandTests(unittest.TestCase):
    def invoke(self, read, *, token="synthetic token", namespace="csoai", output=None, factory_error=None):
        factory = mock.Mock(return_value=SimpleNamespace(list_jobs=read), side_effect=factory_error)
        stdout, stderr = io.StringIO(), io.StringIO()
        args = ["--namespace", namespace]
        if output:
            args += ["--github-output", str(output)]
        with mock.patch.dict(os.environ, {"HF_TOKEN": token}, clear=True), mock.patch.dict(
            sys.modules, {"huggingface_hub": SimpleNamespace(HfApi=factory)}
        ), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = inventory.main(args)
        return code, stdout.getvalue(), stderr.getvalue(), factory

    def test_no_token_does_not_even_construct_client(self):
        code, out, _, factory = self.invoke(mock.Mock(), token="  ")
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)["reason"], "HF_TOKEN_ABSENT")
        factory.assert_not_called()

    def test_invalid_namespace_blocks_without_network(self):
        code, out, _, factory = self.invoke(mock.Mock(), namespace="csoai\nrunning=0")
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)["reason"], "INVALID_NAMESPACE")
        factory.assert_not_called()

    def test_failed_inventory_writes_unknown_and_omits_exception_payload(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "outputs"
            code, out, err, _ = self.invoke(
                mock.Mock(side_effect=RuntimeError("sensitive-sentinel")), output=target
            )
            self.assertEqual(code, 2)
            result = json.loads(out)
            self.assertEqual(result["inventory"], "unknown")
            self.assertIsNone(result["listed_jobs"])
            self.assertIsNone(result["active_jobs"])
            self.assertEqual(target.read_text(), "inventory=unknown\nrunning=unknown\n")
            self.assertNotIn("sensitive-sentinel", out + err + target.read_text())

    def test_client_construction_failure_has_bounded_diagnostic(self):
        code, out, err, _ = self.invoke(mock.Mock(), factory_error=RuntimeError("sensitive-sentinel"))
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)["reason"], "SDK_UNAVAILABLE")
        self.assertNotIn("sensitive-sentinel", out + err)

    def test_no_job_metadata_is_projected(self):
        sensitive = "sensitive-sentinel"
        record = job("COMPLETED")
        record.id = sensitive
        record.command = [sensitive]
        record.environment = {"value": sensitive}
        record.secrets = {"value": sensitive}
        record.status.message = sensitive
        code, out, err, _ = self.invoke(lambda **_: [record])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["active_jobs"], 0)
        self.assertNotIn(sensitive, out + err)

    def test_github_output_failure_cannot_report_success(self):
        with tempfile.TemporaryDirectory() as directory:
            code, out, err, _ = self.invoke(lambda **_: [], output=Path(directory))
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("launch blocked", err)


class WorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = yaml.safe_load((ROOT / ".github/workflows/hf-jobs-mill-launch.yml").read_text())
        cls.steps = cls.workflow["jobs"]["launch"]["steps"]
        cls.guard = next(step for step in cls.steps if step.get("id") == "busy")

    def test_actual_guard_shell_cannot_convert_failures_or_scheduling_to_zero(self):
        # Execute the real workflow command, replacing only the network SDK.
        # No launch step, provider request or actual HF client is executed.
        fake_sdk = '''
import os
from types import SimpleNamespace
class HfApi:
    def __init__(self, token):
        assert token == "synthetic token"
    def list_jobs(self, namespace):
        assert namespace == "csoai"
        mode = os.environ["INVENTORY_TEST_MODE"]
        if mode == "error":
            raise RuntimeError("sensitive-sentinel")
        if mode == "partial":
            def partial():
                yield SimpleNamespace(status=SimpleNamespace(stage="COMPLETED"))
                raise RuntimeError("sensitive-sentinel")
            return partial()
        if mode == "idle":
            return []
        return [SimpleNamespace(status=SimpleNamespace(stage=mode))]
'''
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "huggingface_hub.py").write_text(fake_sdk)
            for mode, expected_code, state, count in [
                ("SCHEDULING", 0, "known", "1"),
                ("RUNNING", 0, "known", "1"),
                ("idle", 0, "known", "0"),
                ("error", 2, "unknown", "unknown"),
                ("partial", 2, "unknown", "unknown"),
                ("NEW_STAGE", 2, "unknown", "unknown"),
            ]:
                with self.subTest(mode=mode):
                    output = root / (mode + "-outputs")
                    env = {
                        "PATH": os.environ["PATH"],
                        "PYTHONPATH": str(root),
                        "PYTHONDONTWRITEBYTECODE": "1",
                        "HF_TOKEN": "synthetic token",
                        "GITHUB_OUTPUT": str(output),
                        "INVENTORY_TEST_MODE": mode,
                    }
                    result = subprocess.run(
                        ["bash", "-e", "-o", "pipefail", "-c", self.guard["run"]],
                        cwd=ROOT, env=env, capture_output=True, text=True, timeout=10,
                    )
                    self.assertEqual(result.returncode, expected_code, result.stderr)
                    self.assertEqual(output.read_text(), f"inventory={state}\nrunning={count}\n")
                    self.assertNotIn("sensitive-sentinel", result.stdout + result.stderr)

    def test_downstream_work_requires_successful_known_idle_state(self):
        launch = next(step for step in self.steps if step.get("name", "").startswith("launch ("))
        axes = next(step for step in self.steps if step.get("id") == "axes")
        for step in [axes, launch]:
            for requirement in [
                "steps.busy.outcome == 'success'",
                "steps.busy.outputs.inventory == 'known'",
                "steps.busy.outputs.running == '0'",
            ]:
                self.assertIn(requirement, step["if"])
        self.assertEqual(self.guard["timeout-minutes"], 1)
        summary = next(step for step in self.steps if step.get("name") == "nothing launched (why)")
        self.assertIn("always()", summary["if"])
        self.assertIn("steps.busy.outcome != 'success'", summary["if"])


if __name__ == "__main__":
    unittest.main()
