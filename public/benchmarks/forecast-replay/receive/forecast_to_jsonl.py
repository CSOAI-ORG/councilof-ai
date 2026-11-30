"""Translate a paired-brier-v1 Forecast Replay receipt to the documented NeMo JSONL fields."""
import argparse
import hashlib
import json
import math
from pathlib import Path


def convert(receipt):
    text = receipt["input_text"]
    if hashlib.sha256(text.encode("utf-8")).hexdigest() != receipt["input_sha256"]:
        raise ValueError("Input digest mismatch")
    source = json.loads(text, object_pairs_hook=unambiguous_object)
    cases = source["cases"]
    if not isinstance(source["question"], str) or not source["question"].strip() or not isinstance(cases, list) or not cases:
        raise ValueError("Supply a question and at least one case")
    result = receipt["result"]
    if (
        result["metric"] != "paired-brier-v1"
        or type(result["total"]) is not int
        or len(cases) != result["total"]
        or len(cases) != len(result["rows"])
    ):
        raise ValueError("Unsupported metric or row count")
    rows = {"reference": [], "candidate": []}
    excluded = []
    seen = set()
    for idx, (case, row) in enumerate(zip(cases, result["rows"])):
        if not all(isinstance(case.get(key), str) and case[key].strip() for key in ("id", "source")):
            raise ValueError("Each case needs a text ID and source")
        if case["id"] != row["id"] or case["id"] in seen:
            raise ValueError("Missing, mismatched or duplicate case identity")
        seen.add(case["id"])
        outcome = case["outcome"]
        if outcome is not None and (type(outcome) not in (int, float) or outcome not in (0, 1)):
            raise ValueError("Outcome must be binary or null")
        for arm in rows:
            value = case[arm]
            if value is not None and (type(value) not in (int, float) or not 0 <= value <= 1):
                raise ValueError("Probability out of range")
        absent = [key for key in ("reference","candidate","outcome") if case[key] is None]
        if sorted(absent) != sorted(row["missing"]):
            raise ValueError("Missingness mismatch")
        if absent:
            if any(row[arm+"_loss"] is not None for arm in rows):
                raise ValueError("Unexpected score on an unpaired row")
            excluded.append({"problem_idx":idx,"missing":absent})
            continue
        for arm in rows:
            p = case[arm]
            loss = (p-case["outcome"])**2
            reported_loss = row[arm + "_loss"]
            if type(reported_loss) not in (int, float) or not math.isclose(
                loss, reported_loss, abs_tol=1e-12, rel_tol=0
            ):
                raise ValueError("Reported loss does not reproduce")
            rows[arm].append({"problem_idx":idx,"reward":1-loss})
    for arm, records in rows.items():
        if type(result["paired"]) is not int or len(records) != result["paired"]:
            raise ValueError("Pair count mismatch")
        if records:
            mean = sum(1-r["reward"] for r in records)/len(records)
            reported_mean = result[arm]
            if type(reported_mean) not in (int, float) or not math.isclose(
                mean, reported_mean, abs_tol=1e-12, rel_tol=0
            ):
                raise ValueError("Mean loss mismatch")
        elif result[arm] is not None:
            raise ValueError("Unexpected aggregate for empty cohort")
    return rows, excluded


def manifest_for(receipt, rows, excluded):
    return {"source_input_sha256":receipt["input_sha256"],"metric":"reward = 1 - Brier loss",
            "identity":"zero-based row in the frozen input identified by source_input_sha256",
            "paired":len(rows["candidate"]),"excluded":excluded}


def unambiguous_object(fields):
    record = dict(fields)
    if len(record) != len(fields):
        raise ValueError("Duplicate JSON field")
    return record


def verify_export(receipt, directory):
    rows, excluded = convert(receipt)
    expected_manifest = manifest_for(receipt, rows, excluded)
    manifest = json.loads((directory / "manifest.json").read_bytes(), object_pairs_hook=unambiguous_object)
    if json.dumps(manifest, sort_keys=True) != json.dumps(expected_manifest, sort_keys=True):
        raise ValueError("Manifest does not match the source receipt")
    for arm, expected in rows.items():
        path = directory / arm / "results.jsonl"
        observed = {}
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            record = json.loads(line, object_pairs_hook=unambiguous_object)
            if not isinstance(record, dict):
                raise ValueError(f"{arm} line {number}: expected a JSON object")
            index, repeat, reward = record.get("problem_idx"), record.get("repeat", 0), record.get("reward")
            if type(index) is not int or type(repeat) is not int or repeat != 0:
                raise ValueError(f"{arm} line {number}: invalid case identity or repeat")
            if index in observed:
                raise ValueError(f"{arm} line {number}: repeated case {index}")
            if type(reward) not in (int, float) or not 0 <= reward <= 1:
                raise ValueError(f"{arm} line {number}: invalid reward")
            observed[index] = reward
        expected_rewards = {record["problem_idx"]: record["reward"] for record in expected}
        if observed != expected_rewards:
            first = next(idx for idx in sorted(set(observed) | set(expected_rewards))
                         if expected_rewards.get(idx) != observed.get(idx))
            raise ValueError(f"{arm}: case inventory or per-case reward differs at problem_idx {first}")
    return manifest


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("receipt",type=Path)
    cli.add_argument("output_dir",type=Path,help="New export directory, or existing directory with --verify")
    cli.add_argument("--verify",action="store_true",help="Check both exported arms and the exclusion manifest against the trusted receipt")
    args = cli.parse_args()
    receipt = json.loads(args.receipt.read_bytes(), object_pairs_hook=unambiguous_object)
    if args.verify:
        print(json.dumps(verify_export(receipt, args.output_dir)))
        return
    rows, excluded = convert(receipt)
    args.output_dir.mkdir(parents=True,exist_ok=False)
    for arm, items in rows.items():
        folder=args.output_dir/arm
        folder.mkdir()
        (folder/"results.jsonl").write_text("".join(json.dumps(row)+"\n" for row in items), encoding="utf-8")
    manifest = manifest_for(receipt, rows, excluded)
    (args.output_dir/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(manifest))


if __name__ == "__main__":
    main()

