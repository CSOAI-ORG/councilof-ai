"""Replay public METR identities through the pinned NeMo per-arm reader, offline after download."""
import argparse
import ast
import collections
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
from typing import Any

from metr_coverage import BLOB, URL
READER_SHA = "59a4ce1518872300996584bde7c16845e7b50a5e852acf0aa6063433b516f2a5"


def native_reader(path):
    source = path.read_text()
    target = next(n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == "load_paired_records")
    code = ast.get_source_segment(source, target)
    if hashlib.sha256(code.encode()).hexdigest() != READER_SHA:
        raise ValueError("Unexpected upstream reader")
    ns = {"Path":Path,"Any":Any,"json":json}
    exec(compile(code, "pinned-nemo-function", "exec"), ns)
    return ns["load_paired_records"]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("comparison_py",type=Path)
    reader = native_reader(cli.parse_args().comparison_py)
    raw = subprocess.check_output(["curl","--fail","--silent","--show-error","--location",
                                   "--proto","=https","--proto-redir","=https","--max-time","90",URL])
    blob = hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    if blob != BLOB:
        raise ValueError("Unrecognised release")
    rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
    if len({r["run_id"] for r in rows}) != len(rows):
        raise ValueError("Duplicate source run ID")
    # The index is scoped to this release; the original identifiers travel with every row.
    def task(r):
        return json.dumps([r["task_id"],r.get("task_version")],separators=(",",":"))
    task_ids = {key:i for i,key in enumerate(sorted({task(r) for r in rows}))}
    arms = collections.defaultdict(list)
    for r in rows:
        arms[r["alias"]].append(r)
    read_rows = 0
    repeats_dropped = 0
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for alias, arm in sorted(arms.items()):
            counters = collections.Counter()
            expected = {}
            for r in sorted(arm,key=lambda r:str(r["run_id"])):
                idx = task_ids[task(r)]
                rep = counters[idx]
                counters[idx] += 1
                expected[idx,rep] = {"problem_idx":idx,"repeat":rep,"reward":r["score_binarized"],
                                     "metadata":{"origin_run_id":r["run_id"],"alias":alias,"task_id":r["task_id"],
                                                 "task_version":r.get("task_version"),"scaffold":r.get("scaffold"),
                                                 "human_minutes":r["human_minutes"]}}
            path=folder/"results.jsonl"
            with path.open("w", encoding="utf-8") as out:
                for record in expected.values():out.write(json.dumps(record)+"\n")
            observed=reader(folder)
            if observed!=expected:
                raise ValueError("Native reader changed a source binding")
            read_rows+=len(observed)
            with path.open("w", encoding="utf-8") as out:
                for record in expected.values():
                    out.write(json.dumps({k:v for k,v in record.items() if k!="repeat"})+"\n")
            repeats_dropped += len(expected)-len(reader(folder))
    if read_rows!=len(rows):
        raise ValueError("Run inventory mismatch")
    print(json.dumps({"study":"METR-NEMO-IDENTITY-20261129","release_blob":BLOB,"source_sha256":hashlib.sha256(raw).hexdigest(),
                      "reader_sha256":READER_SHA,"source_rows":len(rows),"alias_partitions":len(arms),
                      "task_version_identities":len(task_ids),"after_replay_exact_projected_rows":read_rows,
                      "before_omitted_repeat_rows_lost":repeats_dropped,"before_rows_returned":len(rows)-repeats_dropped,
                      "repeat_semantics":"Within-alias deterministic ordinal sorted by source run ID. No shared seed or paired cross-model comparison established.",
                      "scope":"Field projection and identity preservation only. Original source is required for fields outside the tested projection."},indent=2))


if __name__=="__main__":
    main()
