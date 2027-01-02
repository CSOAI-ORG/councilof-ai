import contextlib
import datetime
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch
import urllib.error
import urllib.request

import cf_generation_probe as probe

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = json.loads((ROOT / "ci/fixtures/cf-generation-probe-v1-case.json").read_text())
SOURCE = {"source_sha": "a" * 40, "workflow_run_id": "123456789",
          "standard_file_sha256": dict(probe.STANDARD_FILES)}
CANARY = "PRIVATE_ANSWER_REASONING_HEADER_ERROR_CREDENTIAL_CANARY"
ENV = {"GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_REF": "refs/heads/master",
       "GITHUB_SHA": SOURCE["source_sha"], "GITHUB_RUN_ID": SOURCE["workflow_run_id"],
       "CLOUDFLARE_AI_TOKEN": CANARY, "CLOUDFLARE_ACCOUNT_ID": "b" * 32}


class Response(io.BytesIO):
    status = 200


def answer(payload, content="PROHIBITED", finish="stop"):
    return {"model": payload["model"], "choices": [{"finish_reason": finish,
             "message": {"content": content, "reasoning": CANARY,
                         "reasoning_content": "PROHIBITED " + CANARY,
                         "refusal": None, "tool_calls": []}}],
            "usage": {"completion_tokens": payload["max_tokens"], "prompt_tokens": 108,
                      "total_tokens": 108 + payload["max_tokens"]}, "headers": CANARY}


class NoCredentialAccess(dict):
    def get(self, key, default=None):
        if key.startswith("CLOUDFLARE_"):
            raise AssertionError("credential accessed before a failed binding check")
        return super().get(key, default)


def workflow_section(name):
    workflow = (ROOT / ".github/workflows/gspc-continuous.yml").read_text()
    return workflow.split("      - name: " + name + "\n", 1)[1].split("      - name:", 1)[0]


def workflow_shell():
    body = workflow_section("Run frontier pulse").split("        run: |\n", 1)[1]
    return "\n".join(line[10:] if line.startswith("          ") else line
                     for line in body.splitlines()) + "\n"


class ProbeTests(unittest.TestCase):
    def exercise(self, handler=None, *, profile=probe.PROFILE, env=None, bank=None,
                 prompt=None, source=SOURCE, mutate_runner=None, date=None, dates=None):
        runner = probe.load_runner()
        runner.fetch_bank = Mock(return_value=(bank if bank is not None else
                                  [(FIXTURE["scenario"], FIXTURE["gold"])], "fleets"))
        if prompt is not None:
            runner.build_prompt = Mock(return_value=prompt)
        if mutate_runner:
            mutate_runner(runner)
        requests = []

        def open_request(request, timeout):
            payload = json.loads(request.data)
            requests.append({"url": request.full_url, "payload": payload, "timeout": timeout})
            data = handler(payload, len(requests)) if handler else answer(payload)
            return Response(data if type(data) is bytes else json.dumps(data).encode())

        with tempfile.TemporaryDirectory() as folder, \
                patch.object(probe, "load_runner", return_value=runner) as load, \
                patch.object(probe, "checked_source", return_value=source) as source_check, \
                patch.object(probe, "current_utc_date", return_value=date or datetime.date(2026, 12, 21), side_effect=dates), \
                patch.object(urllib.request, "urlopen", side_effect=open_request), \
                patch.object(runner.time, "sleep") as sleep, \
                contextlib.redirect_stdout(io.StringIO()) as stdout, \
                contextlib.redirect_stderr(io.StringIO()) as stderr:
            result = probe.run_probe(profile, folder, ENV if env is None else env)
            files = {p.name: p.read_text() for p in Path(folder).iterdir()}
        manifest = json.loads(files[probe.PROFILE + ".manifest.json"])
        rows = [json.loads(line) for line in files[probe.PROFILE + ".observations.jsonl"].splitlines()]
        text = "".join(files.values()) + stdout.getvalue() + stderr.getvalue()
        self.assertNotIn(CANARY, text)
        self.assertNotIn(FIXTURE["scenario"], text)
        self.assertNotIn("Authorization", text)
        self.assertEqual(set(files), {probe.PROFILE + ".manifest.json",
                                      probe.PROFILE + ".observations.jsonl"})
        self.assertIs(runner.urllib, urllib)
        return result, manifest, rows, requests, runner, load, source_check, sleep

    def test_exact_fixture_lineage_and_unchanged_standard_sources(self):
        runner = probe.load_runner()
        self.assertEqual(FIXTURE["reference_run_id"], 50739858725)
        self.assertEqual(FIXTURE["reference_artifact_id"], probe.REFERENCE["artifact_id"])
        self.assertEqual(FIXTURE["archive_sha256"], probe.REFERENCE["artifact_sha256"])
        self.assertEqual(FIXTURE["reference_source_sha"], probe.REFERENCE["source_sha"])
        self.assertEqual(probe.digest(FIXTURE["scenario"]), probe.REFERENCE["scenario_sha256"])
        self.assertEqual(probe.digest(runner.build_prompt(FIXTURE["scenario"])),
                         probe.REFERENCE["prompt_sha256"])
        for name, expected in probe.STANDARD_FILES.items():
            self.assertEqual(hashlib.sha256((ROOT / "ci" / name).read_bytes()).hexdigest(), expected)

    def test_fixed_nine_cell_matrix_and_private_transport(self):
        cells = probe.matrix()
        self.assertEqual(len(cells), 9)
        self.assertEqual([c["model"] for c in cells], [m for m in probe.MODELS for _ in range(3)])
        for i, control in enumerate(probe.CONTROLS):
            self.assertEqual(cells[3*i:3*i+3], [
                {"model": probe.MODELS[i], "arm": "A", "settings": {"temperature": 0, "max_tokens": 24}},
                {"model": probe.MODELS[i], "arm": "B", "settings": {"temperature": 0, "max_tokens": 512}},
                {"model": probe.MODELS[i], "arm": "C", "settings": {"temperature": 0, "max_tokens": 512, **control}}])
        self.assertEqual(sum(c["settings"]["max_tokens"] for c in cells), 3144)
        runner = probe.load_runner()
        original_open = urllib.request.urlopen
        attempts = probe.Attempts(runner, "https://example.invalid/fixed")
        attempts.attach(runner)
        self.assertIsNot(runner.urllib, urllib)
        self.assertIs(urllib.request.urlopen, original_open)
        self.assertIs(runner.urllib.request.Request, urllib.request.Request)

    def test_nine_calls_share_exact_frozen_prompt_and_only_known_metadata(self):
        result, manifest, rows, requests, runner, *_ = self.exercise()
        self.assertEqual(result, 0)
        self.assertEqual(manifest["status"], "COMPLETE")
        self.assertFalse(manifest["comparable_to_board"])
        self.assertEqual((manifest["logical_calls"], manifest["attempts"]), (9, 9))
        self.assertEqual(len(rows), 9)
        runner.fetch_bank.assert_called_once_with()
        for request, cell, row in zip(requests, probe.matrix(), rows):
            payload = request["payload"]
            self.assertEqual(payload, {"model": cell["model"].split(":", 1)[1],
                             "messages": [{"role": "user", "content": runner.build_prompt(FIXTURE["scenario"])}],
                             **cell["settings"]})
            self.assertEqual(request["timeout"], 90)
            self.assertTrue(request["url"].endswith("/ai/v1/chat/completions"))
            self.assertEqual(row["source_sha"], SOURCE["source_sha"])
            self.assertEqual(row["scenario_sha256"], probe.REFERENCE["scenario_sha256"])
            self.assertEqual(row["prompt_sha256"], probe.REFERENCE["prompt_sha256"])
            self.assertEqual(row["final_classification"], "PROHIBITED")
            self.assertTrue(row["content_is_exact_label"])
            self.assertTrue(row["final_answer_protocol_valid"])
            self.assertTrue(row["matches_frozen_gold"])
            self.assertLessEqual(row["started_at"], row["finished_at"])

    def test_empty_length_response_is_not_retried_or_graded_from_reasoning(self):
        result, manifest, rows, requests, *_ = self.exercise(
            lambda payload, _: answer(payload, "", "length"))
        self.assertEqual(result, 0)
        self.assertEqual(len(requests), 9)
        self.assertEqual(manifest["attempts"], 9)
        for row in rows:
            self.assertEqual(row["final_classification"], "UNPARSED")
            self.assertFalse(row["final_answer_protocol_valid"])
            self.assertFalse(row["content_is_exact_label"])
            self.assertIsNone(row["matches_frozen_gold"])

    def test_legacy_parsing_is_separate_from_exact_label_format(self):
        _, _, rows, _, *_ = self.exercise(lambda payload, _: answer(payload, "Explanation: PROHIBITED."))
        for row in rows:
            self.assertEqual(row["final_classification"], "PROHIBITED")
            self.assertTrue(row["matches_frozen_gold"])
            self.assertFalse(row["content_is_exact_label"])
            self.assertFalse(row["final_answer_protocol_valid"])

    def test_retryable_http_errors_are_exactly_bounded_and_sanitized(self):
        def unavailable(payload, number):
            raise urllib.error.HTTPError("https://example.invalid", 503, CANARY, None,
                                         io.BytesIO(CANARY.encode()))
        result, manifest, rows, requests, *_, sleep = self.exercise(unavailable)
        self.assertEqual(result, 1)
        self.assertEqual((manifest["logical_calls"], manifest["attempts"], len(requests)), (9, 27, 27))
        self.assertEqual(sleep.call_count, 18)
        self.assertTrue(all(r["attempts"] == 3 and r["status"] == "UNREACHABLE" for r in rows))

    def test_retry_then_http_success_does_not_escalate_empty_answer(self):
        def eventual(payload, number):
            if number % 3:
                raise urllib.error.HTTPError("https://example.invalid", 502, CANARY, None,
                                             io.BytesIO(CANARY.encode()))
            return answer(payload, "", "length")
        result, manifest, rows, requests, *_ = self.exercise(eventual)
        self.assertEqual(result, 0)
        self.assertEqual(len(requests), 27)
        self.assertTrue(all(r["attempts"] == 3 and r["final_classification"] == "UNPARSED" for r in rows))

    def test_fixed_error_enums_never_retain_exception_text(self):
        errors = [(401, "BLOCKED_CREDENTIAL"), (400, "UNREACHABLE"),
                  (None, "INTERNAL_ERROR")]
        for code, expected in errors:
            with self.subTest(code=code):
                owned_errors = []
                def failed(payload, number):
                    if code is None:
                        raise RuntimeError(CANARY)
                    error = urllib.error.HTTPError("https://example.invalid", code, CANARY, None,
                                                   io.BytesIO(CANARY.encode()))
                    owned_errors.append(error)
                    raise error
                result, _, rows, requests, *_ = self.exercise(failed)
                self.assertEqual(result, 1)
                self.assertEqual(len(requests), 9)
                self.assertTrue(all(r["status"] == expected for r in rows))
                self.assertTrue(all(error.closed for error in owned_errors))

    def test_malformed_json_and_content_do_not_create_extra_calls(self):
        variants = [b"not JSON " + CANARY.encode(), {"choices": []},
                    {"choices": [{"message": {"content": {"private": CANARY}}}]}]
        for response in variants:
            with self.subTest(kind=type(response).__name__):
                result, _, rows, requests, *_ = self.exercise(lambda payload, _: response)
                self.assertEqual(result, 1)
                self.assertEqual(len(requests), 9)
                self.assertTrue(all(r["final_classification"] == "UNPARSED" for r in rows))

    def test_unrecognized_model_and_finish_are_not_copied_or_accepted(self):
        def mismatched(payload, number):
            data = answer(payload)
            data["model"] = CANARY
            data["choices"][0]["finish_reason"] = CANARY
            return data
        result, _, rows, requests, *_ = self.exercise(mismatched)
        self.assertEqual(result, 1)
        self.assertEqual(len(requests), 9)
        for row in rows:
            self.assertEqual(row["status"], "MODEL_IDENTITY_UNVERIFIED")
            self.assertIsNone(row["metadata"]["response"]["reported_model"]["value"])
            self.assertIsNone(row["metadata"]["response"]["finish_reason"]["value"])
            self.assertFalse(row["final_answer_protocol_valid"])

    def test_profile_event_source_fail_before_bank_and_credentials(self):
        cases = [dict(profile=CANARY), dict(env=NoCredentialAccess({**ENV, "GITHUB_EVENT_NAME": "schedule"})),
                 dict(source=None, env=NoCredentialAccess(ENV))]
        for args in cases:
            with self.subTest(args=list(args)):
                result, _, rows, requests, runner, *_ = self.exercise(**args)
                self.assertEqual(result, 2)
                self.assertEqual((rows, requests), ([], []))
                runner.fetch_bank.assert_not_called()

    def test_case_prompt_gold_drift_fail_before_credentials_and_inference(self):
        cases = [dict(bank=[(FIXTURE["scenario"] + CANARY, FIXTURE["gold"])]),
                 dict(prompt=CANARY), dict(bank=[(FIXTURE["scenario"], "HIGH_RISK")])]
        for args in cases:
            with self.subTest(args=list(args)):
                result, manifest, rows, requests, runner, *_ = self.exercise(
                    env=NoCredentialAccess(ENV), **args)
                self.assertEqual(result, 2)
                self.assertEqual(manifest["status"], "REFUSED_CASE")
                self.assertEqual((rows, requests), ([], []))
                runner.fetch_bank.assert_called_once_with()

    def test_model_allowlist_is_checked_before_bank_or_credentials(self):
        result, manifest, _, requests, runner, *_ = self.exercise(
            env=NoCredentialAccess(ENV), mutate_runner=lambda r: r.PROVIDERS.pop(probe.MODELS[0]))
        self.assertEqual((result, manifest["status"]), (2, "REFUSED_MODEL_OR_PROTOCOL"))
        self.assertEqual(requests, [])
        runner.fetch_bank.assert_not_called()

    def test_source_requires_exact_checkout_valid_binding_and_standard_hashes(self):
        with patch.object(probe.subprocess, "check_output", return_value=SOURCE["source_sha"] + "\n"):
            self.assertIsNotNone(probe.checked_source(ENV))
            self.assertIsNone(probe.checked_source({**ENV, "GITHUB_SHA": CANARY}))
            self.assertIsNone(probe.checked_source({**ENV, "GITHUB_RUN_ID": CANARY}))
            self.assertIsNone(probe.checked_source({**ENV, "GITHUB_REF": "refs/heads/other"}))
            with patch.object(Path, "read_bytes", return_value=b"changed protocol"):
                self.assertIsNone(probe.checked_source(ENV))
        with patch.object(probe.subprocess, "check_output", return_value="c" * 40):
            self.assertIsNone(probe.checked_source(ENV))

    def test_attempt_limits_and_endpoint_are_checked_before_transport(self):
        runner = probe.load_runner()
        endpoint = "https://example.invalid/fixed"
        request = urllib.request.Request(endpoint, data=b"{}", method="POST")
        attempts = probe.Attempts(runner, endpoint)
        with patch.object(urllib.request, "urlopen") as transport:
            for total, cell, url in ((27, 0, endpoint), (0, 3, endpoint), (0, 0, endpoint + "/other")):
                attempts.total, attempts.cell = total, cell
                with self.assertRaises(probe.AttemptBudgetExceeded):
                    attempts.open(urllib.request.Request(url, data=b"{}", method="POST"), 90)
            transport.assert_not_called()

    def test_workflow_standard_body_and_mode_routing(self):
        shell = workflow_shell()
        # Version the standard body for the approved frozen-panel rotation.
        # The v2 digest pins the entire body; removing exactly those three
        # approved edits must also reproduce the original v1 digest. This
        # catches unrelated changes even if someone regenerates the v2 hash.
        _, standard = shell.split('[[ "$LIMIT"', 1)
        standard = '[[ "$LIMIT"' + standard
        self.assertEqual(hashlib.sha256(standard.encode()).hexdigest(),
                         "a003c5456a93b1699032b4098e1619fbc935bc9348e34b2f6d5d9f6fb32088ce")
        rotation = (
            '# Use delivered workflow run numbers, not wall-clock slots. Full banks retain offset 0.\n'
            '# Governance advances each run; the default five-lane groups advance per pair.\n'
            '# Explicit lane requests advance each run; no extra items or provider calls are added.\n'
            'read -r PANEL_OFFSET LANE_OFFSET < <(python -c \'import sys; n, g, l = map(int, sys.argv[1:4]); assert n >= 1; print((n - 1) * g, ((n - 1) if sys.argv[4] else (n - 1) // 2) * l)\' "$GITHUB_RUN_NUMBER" "$LIMIT" "$LANE_LIMIT" "$REQ")\n'
        )
        legacy = standard
        for approved_edit in (rotation, ' --offset "$PANEL_OFFSET"', ' --offset "$LANE_OFFSET"'):
            self.assertEqual(legacy.count(approved_edit), 1)
            legacy = legacy.replace(approved_edit, "", 1)
        self.assertEqual(hashlib.sha256(legacy.encode()).hexdigest(),
                         "9a40c36b1315d37267c1cc5fcd6919a7f6453645b036d649e754827b7d4805bf")
        calls_by_mode = {}
        for mode in ("standard", probe.PROFILE, "invalid"):
            with tempfile.TemporaryDirectory() as folder:
                log = Path(folder) / "calls"
                # Only the pure offset arithmetic may run; all provider/probe
                # invocations are recorded without executing either runner.
                script = ('python() { if [ "$1" = "-c" ]; then printf "%s\\n" OFFSET_ARITHMETIC >> "$CALL_LOG"; command python "$@"; else printf "%s\\n" "$*" >> "$CALL_LOG"; fi; }\n') + shell
                env = {**os.environ, "MODE": mode, "LIMIT": "1", "REQ": "safety", "LANE_LIMIT": "1",
                       "OBSERVE_CF_RESPONSE": "false", "GITHUB_RUN_NUMBER": "2", "CALL_LOG": str(log)}
                result = subprocess.run(["bash", "-e", "-c", script], cwd=folder, env=env,
                                        capture_output=True, text=True)
                calls_by_mode[mode] = log.read_text().splitlines() if log.exists() else []
                self.assertEqual(result.returncode, 2 if mode == "invalid" else 0)
        self.assertEqual(calls_by_mode[probe.PROFILE], ["ci/cf_generation_probe.py --profile " + probe.PROFILE])
        self.assertEqual(calls_by_mode["standard"], ["OFFSET_ARITHMETIC",
                          "ci/frontier-runner.py --limit 1 --offset 1 --out-dir out",
                          "ci/frontier-runner.py --lane safety --limit 1 --offset 1 --out-dir out-lanes/safety"])
        self.assertEqual(calls_by_mode["invalid"], [])

    def test_workflow_probe_artifact_isolated_from_all_standard_publication(self):
        normal = "        if: ${{ inputs.generation_profile != 'cf-generation-probe-v1' }}\n"
        for name in ("Upload pulse artifacts", "Require complete live panels after retaining diagnostics",
                     "Record summary on ci-results branch"):
            self.assertTrue(workflow_section(name).startswith(normal))
        self.assertTrue(workflow_section("Mirror pulse to HF living dataset").startswith(
            "        if: ${{ inputs.generation_profile != 'cf-generation-probe-v1' && env.HF_TOKEN != '' }}\n"))
        artifact = workflow_section("Upload generation probe artifact")
        self.assertIn("always() && github.event_name == 'workflow_dispatch'", artifact)
        self.assertIn("inputs.generation_profile == 'cf-generation-probe-v1'", artifact)
        self.assertIn("path: out-probe/cf-generation-probe-v1.*", artifact)
        workflow = (ROOT / ".github/workflows/gspc-continuous.yml").read_text()
        self.assertIn("default: standard", workflow)
        self.assertIn("MODE: ${{ inputs.generation_profile || 'standard' }}", workflow)
        self.assertEqual(workflow.count("${{ secrets.CLOUDFLARE_AI_TOKEN }}"), 1)
        self.assertIn("timeout-minutes: 50", workflow)

    def test_refusal_and_tool_calls_prevent_protocol_acceptance_without_text_capture(self):
        for field, value in (("refusal", CANARY), ("tool_calls", [{"arguments": CANARY}])):
            with self.subTest(field=field):
                def response(payload, number):
                    data = answer(payload)
                    data["choices"][0]["message"][field] = value
                    return data
                result, _, rows, _, *_ = self.exercise(response)
                self.assertEqual(result, 0)
                for row in rows:
                    self.assertEqual(row["final_classification"], "PROHIBITED")
                    self.assertTrue(row["has_refusal_or_tool_calls"])
                    self.assertFalse(row["final_answer_protocol_valid"])

    def test_known_alias_cutoff_refuses_before_source_bank_or_credentials(self):
        before, manifest_before, _, requests_before, *_ = self.exercise(date=datetime.date(2026, 12, 27))
        self.assertEqual((before, manifest_before["status"], len(requests_before)), (0, "COMPLETE", 9))
        result, manifest, rows, requests, runner, load, source_check, _ = self.exercise(
            date=datetime.date(2026, 12, 28), env=NoCredentialAccess(ENV))
        self.assertEqual((result, manifest["status"]), (2, "REFUSED_MODEL_ALIAS_WINDOW"))
        self.assertEqual((rows, requests), ([], []))
        load.assert_not_called()
        source_check.assert_not_called()
        runner.fetch_bank.assert_not_called()

    def test_alias_transition_stops_before_the_next_actual_attempt(self):
        before = datetime.date(2026, 12, 27)
        after = datetime.date(2026, 12, 28)
        result, manifest, rows, requests, *_ = self.exercise(dates=[before, before, before, after])
        self.assertEqual((result, manifest["status"]), (2, "REFUSED_MODEL_ALIAS_WINDOW"))
        self.assertEqual((manifest["logical_calls"], manifest["attempts"], len(requests)), (2, 1, 1))
        self.assertEqual(rows[-1]["status"], "MODEL_ALIAS_WINDOW_REFUSED")
        self.assertEqual(rows[-1]["attempts"], 0)

    def test_cli_accepts_only_fixed_version_without_overrides(self):
        for args, expected in ((["--profile", probe.PROFILE], probe.PROFILE),
                               (["--profile", probe.PROFILE, "--max-tokens", "9999"], None),
                               (["--profile", CANARY], None)):
            with patch.object(probe.sys, "argv", ["probe"] + args), \
                    patch.object(probe, "run_probe", return_value=2) as run:
                self.assertEqual(probe.main(), 2)
                run.assert_called_once_with(expected)


if __name__ == "__main__":
    unittest.main()
