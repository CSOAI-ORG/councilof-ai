"""Summarise coverage of a frozen public METR release. Outputs contain no source rows."""
import collections
import hashlib
import json
import math
import subprocess

REV = "52cb829c7a2efb2d659285c4b1768d191d97f8d2"
BLOB = "0a22eb1fcadcbdafbbabcf84e1121d7b59cc57ee"
URL = f"https://raw.githubusercontent.com/METR/eval-analysis-public/{REV}/reports/time-horizon-1-1/data/raw/runs.jsonl"


def main():
    data = subprocess.check_output(["curl", "--fail", "--silent", "--show-error", "--location",
                                    "--proto", "=https", "--proto-redir", "=https", "--max-time", "90", URL])
    oid = hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
    if oid != BLOB:
        raise SystemExit("Source revision mismatch")
    records = [json.loads(line) for line in data.splitlines() if line.strip()]
    fields = sorted(set().union(*(row.keys() for row in records)))
    coverage = {}
    for field in ("alias","task_id","run_id","score_binarized","human_minutes"):
        present = [row[field] for row in records if row.get(field) is not None]
        coverage[field] = {"non_null":len(present),"null_or_absent":len(records)-len(present),
                           "distinct_non_null":len(set(present))}
    pairs = collections.Counter((row["alias"],row["task_id"]) for row in records
                                if row.get("alias") is not None and row.get("task_id") is not None)
    repetitions = collections.Counter(pairs.values())
    print(json.dumps({"source":URL,"git_blob":oid,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),
                      "rows":len(records),"fields":fields,"field_coverage":coverage,
                      "agent_task_groups":len(pairs),"groups_with_multiple_rows":sum(n>1 for n in pairs.values()),
                      "rows_lost_if_collapsed_to_one_per_group":sum(n-1 for n in pairs.values()),
                      "group_size_histogram":dict(sorted(repetitions.items())),
                      "binary_scores":sum(type(r.get("score_binarized")) in (float,int) and r["score_binarized"] in (0,1) for r in records),
                      "finite_positive_human_minutes":sum(type(r.get("human_minutes")) in (float,int) and math.isfinite(r["human_minutes"]) and r["human_minutes"]>0 for r in records),
                      "scope":"Coverage and key cardinality only; no re-estimation of any task time horizon."},sort_keys=True,indent=2))


if __name__ == "__main__":
    main()
