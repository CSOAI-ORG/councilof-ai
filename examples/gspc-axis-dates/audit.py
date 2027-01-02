"""Audit Council board age metadata offline. No grading or signature verification."""
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def parse(raw):
    if raw.lstrip().startswith("{"):
        frames = [raw]
    else:
        frames = [line[5:] for line in raw.splitlines() if line.startswith("data:")]
    require(len(frames) == 1, "expected one JSON or single-line SSE frame")
    msg = json.loads(frames[0], object_pairs_hook=unique)
    require(msg["jsonrpc"] == "2.0" and type(msg["id"]) is int and msg["id"] == 1
            and "error" not in msg and msg["result"]["isError"] is False, "RPC error")
    return msg["result"]["structuredContent"]


def audit(board, as_of):
    require(board["kind"] == "live-board-totals" and board["detail"] == "full"
            and board["state"] == "LIVE" and board["reachable"] is True
            and board["source"] == "https://councilof.ai/api/gspc"
            and board["not_a_certification"] is True, "unexpected source or scope")
    age = board["measurement_age"]
    day = date.fromisoformat(age["age_as_of_day"])
    fetch = datetime.fromisoformat(board["as_of"]["fetched_at"].replace("Z", "+00:00"))
    require(fetch.tzinfo is not None and fetch.astimezone(timezone.utc).date() == day
            and day == as_of, "capture day mismatch")
    counts = unique((item["name"], item["value"]) for item in board["counts"])
    require(all(type(n) is int and n >= 0 for n in counts.values()), "invalid counts")
    require(counts["axis_slots"] == counts["measured"] + counts["unmeasured"],
            "slot count mismatch")
    rows = unique((item["axis"], item) for item in age["per_axis"])
    require(len(rows) == counts["measured"] > 0, "expected one row per measured axis")
    buckets = {"0-30": 0, "31-90": 0, "91+": 0}
    queue = []
    dates = []
    for name, row in rows.items():
        require(isinstance(name, str) and name.strip() == name and name, "axis name")
        when = date.fromisoformat(row["evidence_date"])
        dates.append(when)
        days = (day - when).days
        require(type(row["age_days"]) is int and days >= 0 and days == row["age_days"],
                "axis date or age mismatch")
        lower = row["precision"] == "NOT_AFTER"
        require(row["precision"] in ("EXACT", "DAY", "NOT_AFTER")
                and row["age_is_minimum"] is lower, "date precision mismatch")
        buckets["0-30" if days <= 30 else "31-90" if days <= 90 else "91+"] += 1
        if days >= 89 or lower:
            queue.append({"axis": name, "days": days, "minimum": lower,
                          "over_90": True if days > 90 else None if lower else False})
    require(age["oldest"] == min(dates).isoformat() and age["newest"] == max(dates).isoformat(),
            "range mismatch")
    require(type(age["no_evidence_date"]) is int and age["no_evidence_date"] == 0
            and all(type(v) is int for v in age["axes_by_age_days"].values())
            and buckets == age["axes_by_age_days"], "age buckets mismatch or undated rows")
    return {"day": str(day), "recomputed": buckets, "measured": len(rows),
            "review": sorted(queue, key=lambda x: (-x["days"], x["axis"])),
            "scope": "Date consistency only. Review threshold is local."}


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage: python3 audit.py capture.sse YYYY-MM-DD")
    try:
        print(json.dumps(audit(parse(Path(sys.argv[1]).read_text(encoding="utf8")),
                               date.fromisoformat(sys.argv[2])), sort_keys=True))
    except (ValueError, TypeError, KeyError, AttributeError, OSError) as exc:
        sys.exit("HOLD " + str(exc))
