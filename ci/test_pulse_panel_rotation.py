"""Offline contract: workflow shell passes rotating offsets to the unchanged runner."""
import ast
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = {
    "frontier": ("gspc-continuous.yml", "Run frontier pulse"),
    "groq": ("gspc-continuous-groq.yml", "Run Groq pulse"),
}
BANK_SIZES = {
    "governance": 237, "safety": 36, "continuity": 33, "provenance": 32,
    "cross-reality": 32, "detector-interop": 33, "art5-safeguard": 36,
    "conformance": 35, "openness": 32, "machinery-conformity": 33, "affect": 41,
}
LABELS = ["PROHIBITED", "HIGH_RISK", "LIMITED_RISK", "MINIMAL_RISK"]


def workflow_shell(kind):
    name, step = WORKFLOWS[kind]
    source = (ROOT / ".github" / "workflows" / name).read_text()
    after = source.split("      - name: " + step + "\n", 1)[1]
    block = after.split("        run: |\n", 1)[1].split("\n      - ", 1)[0]
    return "\n".join(line[10:] for line in block.splitlines() if line.startswith("          "))


def actual_panel():
    # Exercise the exact function from the repo runner without importing any
    # provider code. The runner remains unchanged by this patch.
    tree = ast.parse((ROOT / "ci" / "frontier-runner.py").read_text())
    func = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                and node.name == "build_panel")
    namespace = {"LABELS": LABELS}
    exec(compile(ast.Module(body=[func], type_ignores=[]),
                 "<existing build_panel>", "exec"), namespace)
    return namespace["build_panel"]


STUB = '''import json, os, sys
if sys.argv[1] == "-c":
    os.execv(sys.executable, [sys.executable, *sys.argv[1:]])
with open(os.environ["CAPTURE"], "a") as f:
    f.write(json.dumps(sys.argv[1:]) + "\\n")
'''


def run_shell(kind, number, limit="30", lane_limit="10", lanes="", mode="standard",
              observe="false"):
    # The only process capable of reaching provider code is replaced by a
    # recorder. The offset calculation itself executes real Python.
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        shim = d / "python"
        shim.write_text("#!" + sys.executable + "\n" + STUB)
        shim.chmod(0o700)
        capture = d / "calls.jsonl"
        env = dict(os.environ, PATH=str(d) + os.pathsep + os.environ["PATH"],
                   CAPTURE=str(capture), GITHUB_RUN_NUMBER=str(number), LIMIT=limit,
                   LANE_LIMIT=lane_limit, REQ=lanes, MODE=mode,
                   OBSERVE_CF_RESPONSE=observe)
        subprocess.run(["bash", "-e", "-c", workflow_shell(kind)], cwd=d, env=env,
                       check=True, capture_output=True, text=True)
        return [json.loads(line) for line in capture.read_text().splitlines()]


def measurement(call):
    lane = call[call.index("--lane") + 1] if "--lane" in call else "governance"
    return lane, int(call[call.index("--limit") + 1]), int(call[call.index("--offset") + 1])


class TestPulsePanelRotation(unittest.TestCase):
    def test_default_full_coverage_and_unchanged_call_count(self):
        build = actual_panel()
        banks = {lane: [(str(i), LABELS[i % len(LABELS)]) for i in range(n)]
                 for lane, n in BANK_SIZES.items()}
        for kind in WORKFLOWS:
            # Any 10 consecutive default runs cover n=237 at 30/run and the
            # largest frozen lane n=41 at 10 each of 5 lane appearances.
            seen = {lane: set() for lane in banks}
            for number in range(159, 169):
                calls = run_shell(kind, number)
                self.assertEqual(len(calls), 6)
                rows = [measurement(call) for call in calls]
                self.assertEqual(rows[0], ("governance", 30, (number - 1) * 30))
                self.assertEqual(len({lane for lane, _, _ in rows[1:]}), 5)
                for lane, limit, offset in rows:
                    if lane != "governance":
                        self.assertEqual(limit, 10)
                        self.assertEqual(offset, ((number - 1) // 2) * 10)
                    panel = build(banks[lane], limit, offset)
                    self.assertEqual(len(panel), min(limit, len(banks[lane])))
                    self.assertEqual(len(panel), len(set(panel)))
                    seen[lane].update(panel)
            self.assertEqual({lane: len(rows) for lane, rows in seen.items()}, BANK_SIZES)

    def test_explicit_lanes_and_full_bank(self):
        for kind in WORKFLOWS:
            calls = run_shell(kind, 44, limit="0", lane_limit="0", lanes="affect safety")
            self.assertEqual([measurement(c) for c in calls],
                             [("governance", 0, 0), ("affect", 0, 0), ("safety", 0, 0)])
            for n in (44, 45):
                calls = run_shell(kind, n, limit="0005", lane_limit="08", lanes="safety affect")
                self.assertEqual([measurement(c) for c in calls],
                                 [("governance", 5, (n - 1)*5),
                                  ("safety", 8, (n-1)*8), ("affect", 8, (n-1)*8)])

    def test_retry_keeps_same_panel_and_probe_unchanged(self):
        for kind in WORKFLOWS:
            first = [measurement(c) for c in run_shell(kind, 71)]
            repeat = [measurement(c) for c in run_shell(kind, 71)]
            self.assertEqual(first, repeat)
        self.assertEqual(run_shell("frontier", 71, mode="cf-generation-probe-v1"),
                         [["ci/cf_generation_probe.py", "--profile", "cf-generation-probe-v1"]])
        calls = run_shell("frontier", 71, observe="true")
        self.assertIn("--observe-cf-response", calls[0])
        self.assertTrue(all("--observe-cf-response" not in c for c in calls[1:]))

    def test_invalid_lane_does_not_trigger_unknown_lane(self):
        for kind in WORKFLOWS:
            with self.assertRaises(subprocess.CalledProcessError):
                run_shell(kind, 77, lanes="not-a-real-lane")

if __name__ == "__main__":
    unittest.main()
