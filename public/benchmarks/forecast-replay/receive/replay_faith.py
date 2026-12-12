"""Run the pinned FAITH metric flattener on two synthetic, case-level outcomes."""
import ast
import hashlib
import json
import subprocess

URL = "https://raw.githubusercontent.com/cisco-foundation-ai/faith/35e6a713108b7a6fe37ca14f5a9185b4b58a803a/src/faith/ingestion/parser.py"
EXPECTED = "494727da4fd14c69200f5cf98dd2c4a7966a9bfaf718a32f8b262cf36f08ca31"


def main():
    source = subprocess.check_output(["curl", "--fail", "--silent", "--show-error", "--location",
                                      "--proto", "=https", "--proto-redir", "=https", "--max-time", "45", URL]).decode()
    node = next(n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == "_flatten_metrics")
    function = ast.get_source_segment(source, node)
    if hashlib.sha256(function.encode()).hexdigest() != EXPECTED:
        raise ValueError("Unexpected upstream helper")
    namespace = {}
    exec(compile(function, "pinned-faith-flattener", "exec"), namespace)
    summaries = []
    original = {"case-a": 0, "case-b": 1}
    received = {"case-a": 1, "case-b": 0}
    for sample in (original, received):
        summaries.append(namespace["_flatten_metrics"]({"accuracy": {"mean": sum(sample.values()) / len(sample)}}))
    differences = sorted(case for case in original if original[case] != received[case])
    if summaries != [{"accuracy.mean": 0.5}] * 2 or differences != ["case-a", "case-b"]:
        raise ValueError("Unexpected trial outcome")
    print(json.dumps({"fixture": "two synthetic cases", "flattened": summaries,
                      "case_outcomes_changed": differences, "consumer_scope": "metric flattening only"}, sort_keys=True))


if __name__ == "__main__":
    main()
