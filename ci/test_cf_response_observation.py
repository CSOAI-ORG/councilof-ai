"""Synthetic, offline privacy and measurement-equivalence controls."""

import contextlib
import copy
import datetime
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import urllib.error

import cf_response_observation as observation

CI = Path(__file__).resolve().parent
STAMP = "2026-12-21T00-00-00-000Z"
MODEL = "cf:@cf/zai-org/glm-5.3"
CANARY = "DO_NOT_RETAIN_PRIVATE_CONTENT"


def runner():
    spec = importlib.util.spec_from_file_location("frontier_fixture", CI / "frontier-runner.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def envelope(content="MINIMAL_RISK", **extra):
    return dict({"model": MODEL.split(":", 1)[1],
                 "choices": [{"finish_reason": "stop", "message": {"content": content}}],
                 "usage": {"prompt_tokens": 40, "completion_tokens": 24, "total_tokens": 64,
                           "completion_tokens_details": {"reasoning_tokens": 20}}}, **extra)


class Response:
    status = 200

    def __init__(self, data):
        self.data = data

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps(self.data).encode("utf-8")


class Metadata(unittest.TestCase):
    def test_missing_null_and_empty_remain_distinct(self):
        cases = [(observation.MISSING, {"present": False, "type": "missing"}),
                 (None, {"present": True, "type": "null"}),
                 ("", {"present": True, "type": "string", "length": 0}),
                 ([], {"present": True, "type": "array", "length": 0}),
                 ({}, {"present": True, "type": "object", "length": 0})]
        for value, expected in cases:
            with self.subTest(expected=expected):
                self.assertEqual(observation.shape(value), expected)

    def test_untrusted_text_never_leaves_allowlist(self):
        data = envelope(CANARY)
        data.update(model=CANARY, secret=CANARY, headers={"Authorization": CANARY})
        choice = data["choices"][0]
        choice.update(finish_reason=CANARY, text=CANARY)
        choice["message"].update(reasoning=CANARY, reasoning_content=CANARY,
                                  refusal=CANARY, tool_calls=[{"arguments": CANARY}])
        data["usage"].update(prompt_tokens=CANARY, secret=CANARY)
        payload = {"messages": [{"content": CANARY}], "temperature": 0,
                   "max_tokens": 24, "reasoning_effort": CANARY,
                   "response_format": {"schema": CANARY}, "extra": CANARY}
        original = copy.deepcopy((data, payload))
        result = observation.describe_response(data, 200, "@cf/zai-org/glm-5.3", payload)
        encoded = json.dumps(result, allow_nan=False)
        self.assertNotIn(CANARY, encoded)
        self.assertNotIn("Authorization", encoded)
        self.assertEqual((data, payload), original)
        self.assertFalse(result["response"]["reported_model"]["matches_request"])
        self.assertIsNone(result["response"]["reported_model"]["value"])
        self.assertEqual(result["response"]["tool_call_count"], 1)

    def test_counter_types_and_bounds(self):
        invalid = [-1, True, False, 2.5, float("nan"), float("inf"),
                   observation.MAX_COUNTER + 1, 2 ** 10000, "24", None, {}, []]
        for value in invalid:
            with self.subTest(kind=type(value).__name__):
                result = observation.counter(value)
                self.assertIsNone(result["value"])
                json.dumps(result, allow_nan=False)
        for value in (0, 24, observation.MAX_COUNTER):
            self.assertEqual(observation.counter(value)["value"], value)
        self.assertIsNone(observation.temperature(2 ** 10000)["value"])
        self.assertIsNone(observation.temperature(float("nan"))["value"])
        self.assertIsNone(observation.temperature(True)["value"])

    def test_known_metadata_and_no_causal_conclusion(self):
        data = envelope("")
        data["choices"][0].update(finish_reason="length")
        data["choices"][0]["message"]["reasoning_content"] = "é🙂"
        result = observation.describe_response(data, 200, "@cf/zai-org/glm-5.3",
                                               {"temperature": 0, "max_tokens": 24})
        self.assertEqual(result["response"]["finish_reason"]["value"], "length")
        self.assertEqual(result["response"]["reasoning_content"]["length"], 2)
        self.assertEqual(result["response"]["usage"]["reasoning_tokens"]["value"], 20)
        self.assertEqual(result["request"]["max_tokens"]["value"], 24)
        self.assertEqual(result["request"]["reasoning_effort"]["type"], "missing")
        self.assertNotIn("cause", json.dumps(result))
        self.assertNotIn("score", json.dumps(result))

    def test_malformed_shapes_and_http_status(self):
        for data in [None, [], "", {"choices": None}, {"choices": []},
                     {"choices": [None]}, {"choices": [{"message": False}]}]:
            result = observation.describe_response(data, True, "@cf/zai-org/glm-5.3", {})
            self.assertIsNone(result["http_status"])
            json.dumps(result, allow_nan=False)
        for status in (0, 600, "200", float("inf"), None):
            self.assertIsNone(observation.describe_response({}, status, "known", {})["http_status"])

    def test_one_bound_record_per_configured_model_and_no_stale_append(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / observation.FILENAME
            path.write_text("stale\n")
            observer = observation.ResponseObservation(path, STAMP, [MODEL], "a" * 40, "123")
            for model in [MODEL, MODEL, "cf:" + CANARY]:
                observer.capture(model, CANARY, CANARY, {}, envelope(CANARY), 200)
            text = path.read_text()
            self.assertNotIn(CANARY, text)
            self.assertNotIn("stale", text)
            self.assertEqual(len(text.splitlines()), 1)
            row = json.loads(text)
            self.assertEqual(row["schema"], "cf-response-observation-v1")
            self.assertEqual(row["binding"]["requested_model"], MODEL)
            self.assertEqual(row["binding"]["source_sha"], "a" * 40)
            self.assertEqual(row["binding"]["scenario_sha256"], hashlib.sha256(CANARY.encode()).hexdigest())
            self.assertEqual(row["binding"]["panel_index"], 0)

    def test_unknown_binding_text_is_not_copied(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / observation.FILENAME
            observer = observation.ResponseObservation(path, CANARY, [MODEL], CANARY, CANARY)
            observer.capture(MODEL, "scenario", "prompt", {}, envelope(), 200)
            self.assertNotIn(CANARY, path.read_text())


class MeasurementEquivalence(unittest.TestCase):
    def classify(self, data, observed, observer_error=False, retry=False):
        mod = runner()
        requests = []
        calls = 0
        captured = []

        def urlopen(req, timeout):
            nonlocal calls
            calls += 1
            requests.append((req.full_url, req.data, dict(req.headers), timeout))
            if retry and calls == 1:
                raise urllib.error.HTTPError(req.full_url, 429, "busy", {}, io.BytesIO(b"busy"))
            return Response(data)

        class Capture:
            def capture(self, *args):
                captured.append(args)
                if observer_error:
                    raise RuntimeError(CANARY)

        stderr = io.StringIO()
        with patch.dict(os.environ, {"CLOUDFLARE_ACCOUNT_ID": "fixture-account"}, clear=True), \
                patch.object(mod.urllib.request, "urlopen", side_effect=urlopen), \
                patch.object(mod.time, "sleep"), contextlib.redirect_stderr(stderr):
            try:
                value = mod.classify(MODEL, "fixture scenario", "fixture credential",
                                     cf_observer=Capture() if observed else None)
                result = ("return", value)
            except mod.Unreachable as exc:
                result = ("unreachable", str(exc))
        return result, requests, captured, stderr.getvalue()

    def test_request_and_extraction_equivalence(self):
        for content in ["MINIMAL_RISK", "", None, False, 0, [], {}]:
            with self.subTest(content_type=type(content).__name__):
                off = self.classify(envelope(content), False)
                on = self.classify(envelope(content), True)
                self.assertEqual(off[:2], on[:2])
                self.assertEqual(len(on[1]), 1)
                self.assertEqual(len(on[2]), 1)

    def test_retry_budget_is_unchanged(self):
        off = self.classify(envelope(), False, retry=True)
        on = self.classify(envelope(), True, retry=True)
        self.assertEqual(off[:2], on[:2])
        self.assertEqual(len(on[1]), 2)
        self.assertEqual(len(on[2]), 1)

    def test_existing_shape_failure_is_unchanged(self):
        data = {"choices": [{"message": {}}]}
        off = self.classify(data, False)
        on = self.classify(data, True)
        self.assertEqual(off[:2], on[:2])
        self.assertEqual(on[0], ("unreachable", "unexpected response shape"))
        self.assertEqual(len(on[2]), 1)

    def test_observation_error_does_not_change_answer_or_echo_error(self):
        off = self.classify(envelope(), False)
        on = self.classify(envelope(), True, observer_error=True)
        self.assertEqual(off[:2], on[:2])
        self.assertEqual(on[3], "[diagnostic] response observation unavailable\n")
        self.assertNotIn(CANARY, on[3])

    def run_pulse(self, enabled, init_error=False, source=None, fixture_date=None):
        mod = runner()
        if source is not None:
            exec(compile(source, str(CI / "frontier-runner.py"), "exec"), mod.__dict__)
        fixture_date = fixture_date or datetime.date.fromisoformat(STAMP[:10])
        fixture_stamp = fixture_date.isoformat() + STAMP[10:]
        calls = []
        stdout, stderr = io.StringIO(), io.StringIO()
        with tempfile.TemporaryDirectory() as folder:
            argv = ["frontier-runner.py", "--limit", "3", "--run-id", fixture_stamp, "--out-dir", folder]
            if enabled:
                argv.append("--observe-cf-response")

            def urlopen(req, timeout):
                payload = json.loads(req.data)
                calls.append((req.full_url, req.data, dict(req.headers), timeout))
                content = "" if payload["model"] == "@cf/zai-org/glm-5.3" else "MINIMAL_RISK"
                return Response(envelope(content, model=payload["model"]))

            env = {"CLOUDFLARE_AI_TOKEN": "fixture credential", "CLOUDFLARE_ACCOUNT_ID": "fixture-account",
                   "GITHUB_SHA": "a" * 40, "GITHUB_RUN_ID": "123"}
            with contextlib.ExitStack() as stack:
                stack.enter_context(patch.dict(os.environ, env, clear=True))
                stack.enter_context(patch.object(sys, "argv", argv))
                stack.enter_context(patch.object(mod, "utc_now_stamp", return_value=fixture_stamp))
                stack.enter_context(patch.object(mod, "current_utc_date", return_value=fixture_date))
                stack.enter_context(patch.object(mod, "fetch_bank", return_value=(
                    [("private fixture " + label, label) for label in mod.LABELS], "synthetic")))
                stack.enter_context(patch.object(mod.urllib.request, "urlopen", side_effect=urlopen))
                stack.enter_context(contextlib.redirect_stdout(stdout))
                stack.enter_context(contextlib.redirect_stderr(stderr))
                if init_error:
                    stack.enter_context(patch.object(mod, "ResponseObservation", side_effect=OSError(CANARY)))
                self.assertEqual(mod.main(), 0)
            output = {p.name: p.read_bytes() for p in Path(folder).iterdir()}
        return output, calls, stderr.getvalue()

    def test_full_pulse_rows_scores_and_call_count_unchanged(self):
        off, off_calls, _ = self.run_pulse(False)
        on, on_calls, _ = self.run_pulse(True)
        self.assertNotIn(observation.FILENAME, off)
        self.assertEqual(off["rows.jsonl"], on["rows.jsonl"])
        self.assertEqual(off["summary.json"], on["summary.json"])
        self.assertEqual(off_calls, on_calls)
        self.assertEqual(len(on_calls), 15)
        records = [json.loads(line) for line in on[observation.FILENAME].splitlines()]
        self.assertEqual(len(records), 5)
        self.assertEqual(len({r["binding"]["requested_model"] for r in records}), 5)
        self.assertTrue(all(r["binding"]["panel_index"] == 0 for r in records))
        for forbidden in (b"fixture credential", b"fixture-account", b"private fixture"):
            self.assertNotIn(forbidden, on[observation.FILENAME])

    def test_observation_preserves_retirement_at_and_after_cutoff(self):
        retired = "cf:@cf/deepseek-ai/deepseek-v4.1-flash-1017"
        replacement = "cf:@cf/deepseek-ai/deepseek-v4.1-flash-1214"
        for fixture_date in (datetime.date(2026, 12, 28), datetime.date(2026, 12, 29)):
            with self.subTest(fixture_date=fixture_date):
                off, off_calls, _ = self.run_pulse(False, fixture_date=fixture_date)
                on, on_calls, _ = self.run_pulse(True, fixture_date=fixture_date)
                self.assertEqual(off["rows.jsonl"], on["rows.jsonl"])
                self.assertEqual(off["summary.json"], on["summary.json"])
                self.assertEqual(off_calls, on_calls)
                self.assertEqual(len(on_calls), 12)
                called = {json.loads(request[1])["model"] for request in on_calls}
                self.assertEqual(len(called), 4)
                self.assertNotIn(retired.split(":", 1)[1], called)
                self.assertNotIn(replacement.split(":", 1)[1], called)
                summary = json.loads(on["summary.json"])
                held = summary["providers"][retired]
                self.assertEqual(held["status"], "HELD_MODEL_SERIES")
                self.assertEqual(held["reason"], "OLD_1017_ALIAS_CUTOFF")
                self.assertEqual(held["n"], 0)
                self.assertIsNone(held["accuracy"])
                self.assertNotIn(replacement, summary["providers"])
                records = [json.loads(line) for line in on[observation.FILENAME].splitlines()]
                self.assertEqual(len(records), 4)
                self.assertEqual(len({r["binding"]["requested_model"] for r in records}), 4)
                self.assertTrue(all(r["binding"]["panel_index"] == 0 for r in records))
                for forbidden in (b"fixture credential", b"fixture-account", b"private fixture"):
                    self.assertNotIn(forbidden, on[observation.FILENAME])

    def test_observer_initialization_failure_keeps_measurements(self):
        off, calls, _ = self.run_pulse(False)
        on, on_calls, stderr = self.run_pulse(True, init_error=True)
        self.assertEqual(off, on)
        self.assertEqual(calls, on_calls)
        self.assertNotIn(CANARY, stderr)
        self.assertIn("response observation unavailable", stderr)

    def test_non_governance_flag_fails_before_any_fetch(self):
        mod = runner()
        with patch.object(sys, "argv", ["runner", "--lane", "safety", "--observe-cf-response"]), \
                patch.object(mod, "fetch_bank") as fetch, \
                patch.object(mod, "fetch_lane_bank") as lane_fetch, \
                contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as raised:
                mod.main()
        self.assertEqual(raised.exception.code, 2)
        fetch.assert_not_called()
        lane_fetch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
