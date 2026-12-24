"""Qualify complete panels before recording or mirroring a pulse.

This checks the runner's records, without changing the grader or granting
authority. Each requested lane needs at least one complete live provider.
"""
import argparse
import json
import sys
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def analyze(folder, expected_lane):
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
    details = {}
    for name, rows in groups.items():
        stats = providers[name]
        require(len(rows) == stats["n"] <= n, "row count mismatch")
        require(sum(r["correct"] for r in rows) == stats["correct"], "correct count mismatch")
        blank = sum(not r["raw"].strip() for r in rows)
        errors = sum(r["transport_error"] is not None for r in rows)
        unparsed = sum(r["prediction"] not in labels for r in rows)
        gradeable = sum(r["transport_error"] is None and bool(r["raw"].strip())
                        and r["prediction"] in labels for r in rows)
        # Same historical grader remains in summary; this separately reports
        # actual usable row coverage, including zero gradeable despite LIVE.
        details[name] = {
            "transport_status": stats["status"], "assigned": n,
            "rows": len(rows), "blank_rows": blank, "transport_errors": errors,
            "unparsed_rows": unparsed, "gradeable_rows": gradeable,
            "coverage": "NOT_MEASURED" if not gradeable else "PARTIAL",
        }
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
        details[name]["coverage"] = "COMPLETE"
    def rollup(names):
        count = sum(details[k]["coverage"] == "COMPLETE" for k in names)
        return {
            "configured_providers": len(names), "complete_providers": count,
            "transport_live_providers": sum(k in live for k in names),
            "status": "COMPLETE" if count == len(names) and names else
                      "DEGRADED" if count else "UNMEASURED",
        }
    return {"lane": expected_lane, "run_id": summary["run_id"],
            "lane_guard_qualified": complete > 0, "all_configured": rollup(list(details)),
            "workers_ai": rollup([k for k in details if k.startswith("cf:")]),
            "providers": details, "comparable_to_board": False}


def qualify(folder, expected_lane):
    report = analyze(folder, expected_lane)
    complete = report["all_configured"]["complete_providers"]
    require(complete > 0, "no complete live provider")
    return complete


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--coverage-only", action="store_true",
                        help="retain separate coverage diagnostics without changing lane acceptance")
    args = parser.parse_args()
    try:
        requested = Path("pulse-lanes.txt").read_text().splitlines()
        require(requested and len(requested) == len(set(requested)), "invalid lane roster")
        require(set(requested) == {p.name for p in Path("out-lanes").iterdir()}, "missing or extra lane")
    except (OSError, ValueError) as exc:
        if not args.coverage_only:
            raise
        Path("pulse-panel-coverage.json").write_text(json.dumps({
            "profile": "gspc-panel-coverage-v1", "scope": "invalid roster; no measurement",
            "status": "INVALID_ROSTER", "error_type": type(exc).__name__, "lanes": []}, indent=2))
        return 0  # retain diagnostics; original guard still fails after upload
    failed = False
    coverage = []
    for lane in ["governance"] + requested:
        folder = Path("out") if lane == "governance" else Path("out-lanes") / lane
        try:
            report = analyze(folder, lane)
            coverage.append(report)
            if args.coverage_only:
                print(lane, "coverage", report["workers_ai"]["status"],
                      report["workers_ai"]["complete_providers"], "complete Workers AI providers")
            else:
                require(report["lane_guard_qualified"], "no complete live provider")
                print(lane, "complete providers", report["all_configured"]["complete_providers"])
        except (OSError, LookupError, ValueError, TypeError, AttributeError) as exc:
            print("::error::Incomplete pulse for", lane, type(exc).__name__)
            failed = True
            coverage.append({"lane": lane, "status": "INVALID_ARTIFACT",
                             "error_type": type(exc).__name__, "comparable_to_board": False})
    if args.coverage_only:
        Path("pulse-panel-coverage.json").write_text(json.dumps({
            "profile": "gspc-panel-coverage-v1",
            "scope": "row-readback; no retroactive score change or board comparison",
            "lanes": coverage}, indent=2))
        return 0  # the unchanged acceptance gate runs after upload
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
