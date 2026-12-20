"""Qualify complete panels before recording or mirroring a pulse.

This checks the runner's records, without changing the grader or granting
authority. Each requested lane needs at least one complete live provider.
"""
import json
import sys
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def qualify(folder, expected_lane):
    summary = json.loads((folder / "summary.json").read_bytes())
    require(summary["lane"] == expected_lane, "wrong lane")
    require(isinstance(summary["run_id"], str) and summary["run_id"], "missing run")
    panel = summary["panel"]
    n, limit = panel["n"], panel["limit"]
    size = summary["bank"]["unique_pairs"]
    require(all(type(i) is int for i in (n, size, limit)), "invalid dimensions")
    require(limit >= 0 and n > 0 and n == min(size, limit or size), "partial panel")
    labels = set(summary["labels"])
    require(len(labels) >= 2 and "UNPARSED" not in labels, "invalid labels")
    providers = summary["providers"]
    groups = {name: [] for name in providers}
    for line in (folder / "rows.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        require(row["run_id"] == summary["run_id"] and row["lane"] == expected_lane,
                "wrong row binding")
        require(row["gold"] in labels and row["scenario"].strip(), "invalid item")
        require(row["correct"] is (row["prediction"] == row["gold"]), "wrong grade")
        groups[row["model"]].append(row)
    live = sorted(k for k, v in providers.items() if v["status"] == "LIVE")
    require(live == summary["live_providers"], "live roster mismatch")
    complete = 0
    for name, rows in groups.items():
        stats = providers[name]
        require(len(rows) == stats["n"] <= n, "row count mismatch")
        require(sum(r["correct"] for r in rows) == stats["correct"], "correct count mismatch")
        if name not in live or len(rows) != n:
            continue
        if any(r["transport_error"] is not None or not r["raw"].strip()
               or r["prediction"] not in labels for r in rows):
            continue
        require(len({r["scenario"] for r in rows}) == n, "duplicate scenario")
        require(stats["n_graded"] == n and stats["unparsed"] == stats["transport_errors"] == 0,
                "summary disagrees with rows")
        require(stats["accuracy"] == round(stats["correct"] / n, 4), "accuracy mismatch")
        complete += 1
    require(complete > 0, "no complete live provider")
    return complete


def main():
    requested = Path("pulse-lanes.txt").read_text().splitlines()
    require(requested and len(requested) == len(set(requested)), "invalid lane roster")
    require(set(requested) == {p.name for p in Path("out-lanes").iterdir()}, "missing or extra lane")
    failed = False
    for lane in ["governance"] + requested:
        folder = Path("out") if lane == "governance" else Path("out-lanes") / lane
        try:
            print(lane, "complete providers", qualify(folder, lane))
        except (OSError, LookupError, ValueError, TypeError, AttributeError) as exc:
            print("::error::Incomplete pulse for", lane, type(exc).__name__)
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
