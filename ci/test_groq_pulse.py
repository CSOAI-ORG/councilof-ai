import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

CI = Path(__file__).resolve().parent


def load_pulse():
    spec = importlib.util.spec_from_file_location("_test_groq_pulse", CI / "groq-pulse.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Response:
    def __init__(self, data):
        self.body = json.dumps(data).encode("utf-8")
        self.status = 200

    def read(self):
        return self.body

    def getcode(self):
        return 200

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class GroqPulseTests(unittest.TestCase):
    def run_pulse(self, env):
        pulse = load_pulse()
        runner = pulse.install(pulse.load_runner())
        calls = []

        def urlopen(req, timeout):
            payload = json.loads(req.data)
            calls.append((req.full_url, payload))
            return Response({"choices": [{"message": {"content": "MINIMAL_RISK"}}]})

        with tempfile.TemporaryDirectory() as folder, contextlib.ExitStack() as stack:
            stack.enter_context(patch.dict(os.environ, env, clear=True))
            stack.enter_context(patch.object(sys, "argv", ["groq-pulse.py", "--limit", "2",
                                                           "--run-id", "groq-test", "--out-dir", folder]))
            stack.enter_context(patch.object(runner, "fetch_bank", return_value=(
                [("fixture " + label, label) for label in runner.LABELS], "synthetic")))
            stack.enter_context(patch.object(runner.urllib.request, "urlopen", side_effect=urlopen))
            stack.enter_context(patch.object(pulse.time, "sleep"))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            self.assertEqual(runner.main(), 0)
            summary = json.loads((Path(folder) / "summary.json").read_text())
        return summary, calls

    def test_groq_roster_only_and_live(self):
        summary, calls = self.run_pulse({"GROQ_API_KEY": "fixture"})
        self.assertEqual(set(summary["providers"]), set(load_pulse().PROVIDERS))
        self.assertEqual(len(summary["live_providers"]), 4)
        self.assertEqual(len(calls), 8)
        self.assertTrue(all(url == "https://api.groq.com/openai/v1/chat/completions" for url, _ in calls))
        qwen = [p for _, p in calls if p["model"] == "qwen/qwen3.8-27b"]
        self.assertTrue(all(p["max_tokens"] == 512 and p["temperature"] == 0 for p in qwen))

    def test_missing_key_blocks_without_calls(self):
        summary, calls = self.run_pulse({})
        self.assertEqual(calls, [])
        self.assertTrue(all(p["status"] == "BLOCKED_CREDENTIAL" for p in summary["providers"].values()))


if __name__ == "__main__":
    unittest.main()
