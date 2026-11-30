"""Matched receiver controls for one paired Forecast Replay trial (stdlib only)."""
import argparse
import ast
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
from typing import Any

from forecast_to_jsonl import convert, verify_export

READER_SHA = "59a4ce1518872300996584bde7c16845e7b50a5e852acf0aa6063433b516f2a5"


def pinned_reader(path):
    tree = ast.parse(path.read_text())
    func = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "load_paired_records")
    code = ast.get_source_segment(path.read_text(), func)
    if hashlib.sha256(code.encode()).hexdigest() != READER_SHA:
        raise ValueError("Unexpected upstream pairing reader")
    names = {"Path": Path, "Any": Any, "json": json}
    exec(compile(code, "pinned-upstream-reader", "exec"), names)
    return names["load_paired_records"]


def trial_files(case, folder):
    path = folder / "candidate" / "results.jsonl"
    records = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    if len(records) != 2 or records[0]["reward"] == records[1]["reward"]:
        raise ValueError("This study requires two differently scored paired cases")
    if case == "reverse_order":
        records.reverse()
    elif case == "drop_row":
        records.pop()
    elif case == "duplicate":
        records.append(records[0].copy())
    elif case == "duplicate_changed":
        records.append(dict(records[0], reward=0.0))
    elif case == "string_index":
        records[0]["problem_idx"] = str(records[0]["problem_idx"])
    elif case == "swap_case_rewards":
        records[0]["reward"], records[1]["reward"] = records[1]["reward"], records[0]["reward"]
    elif case == "foreign_index":
        records[0]["problem_idx"] = max(r["problem_idx"] for r in records) + 1
    elif case == "wrong_source" or case == "lost_exclusion":
        mpath = folder / "manifest.json"
        m = json.loads(mpath.read_text())
        if case == "wrong_source":
            m["source_input_sha256"] = "0" * 64
        else:
            m["excluded"].pop()
        mpath.write_text(json.dumps(m))
    lines = [json.dumps(r) for r in records]
    if case == "incomplete_line":
        lines.append('{"problem_idx":')
    path.write_text("\n".join(lines) + "\n")



def check_boolean_receipt_fields():
    cases = [{
        "id": "synthetic-zero",
        "source": "urn:synthetic:zero",
        "outcome": 0,
        "reference": 0,
        "candidate": 1,
    }]
    input_text = json.dumps({"question": "Synthetic transport control?", "cases": cases})
    result = {
        "metric": "paired-brier-v1",
        "total": 1,
        "paired": 1,
        "reference": 0,
        "candidate": 1,
        "rows": [{
            "id": "synthetic-zero",
            "missing": [],
            "reference_loss": 0,
            "candidate_loss": 1,
        }],
    }
    receipt = {
        "input_text": input_text,
        "input_sha256": hashlib.sha256(input_text.encode()).hexdigest(),
        "result": result,
    }
    convert(receipt)
    for field in ("total", "paired", "reference", "candidate", "reference_loss", "candidate_loss"):
        changed = deepcopy(receipt)
        target = changed["result"]
        if field.endswith("_loss"):
            target = target["rows"][0]
        target[field] = bool(target[field])
        try:
            convert(changed)
        except ValueError:
            continue
        raise ValueError("Unexpected boolean receipt field: " + field)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("trusted_receipt", type=Path)
    cli.add_argument("original_export", type=Path)
    cli.add_argument("--upstream-reader", type=Path, help="Optional pinned comparison.py from NeMo (see README)")
    args = cli.parse_args()
    check_boolean_receipt_fields()
    native = pinned_reader(args.upstream_reader) if args.upstream_reader else None
    source = args.trusted_receipt.read_bytes()
    receipt = json.loads(source)
    verify_export(receipt, args.original_export)
    cases = ["original","reverse_order","drop_row","duplicate","duplicate_changed","string_index",
             "swap_case_rewards","foreign_index","incomplete_line","wrong_source","lost_exclusion"]
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        for case in cases:
            location = Path(tmp) / case
            shutil.copytree(args.original_export, location)
            trial_files(case, location)
            result = {"case":case,"expected":"MATCH" if case in ("original","reverse_order") else "HOLD"}
            try:
                verify_export(receipt, location)
                result["checked_import"] = "MATCH"
            except (ValueError, OSError) as e:
                result.update(checked_import="HOLD", reason=str(e))
            if result["checked_import"] != result["expected"]:
                raise ValueError("Unexpected disposition for " + case)
            if native:
                paired = native(location / "candidate")
                result["upstream_candidate_rows_returned"] = len(paired)
                result["upstream_candidate_mean_reward"] = sum(v["reward"] for v in paired.values()) / len(paired)
            results.append(result)
    print(json.dumps({"study":"GSPC-PAIR-IMPORT-20261129","source_receipt_sha256":hashlib.sha256(source).hexdigest(),
                      "upstream_reader_sha256":READER_SHA if native else None,"cases":results},indent=2))


if __name__ == "__main__":
    main()
