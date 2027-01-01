def transport_parse_qualification(n, unparsed, transport, correct, planned):
    """Additive observability only; does not replace legacy scoring."""
    if not all(type(v) is int and v >= 0 for v in (n, unparsed, transport, correct, planned)) or not (correct <= n-unparsed and transport <= unparsed <= n <= planned):
        raise ValueError("inconsistent counters")
    parsed = n - unparsed
    return {
        "panel_planned": planned, "recorded_attempt_rows": n,
        "missing_panel_rows": planned-n, "transport_error_rows": transport,
        "unparsed_nontransport_rows": unparsed-transport,
        "parsed_label_rows": parsed, "correct_label_rows": correct,
        "panel_complete": n == planned,
        "parse_panel_complete": n == planned and parsed == planned and planned > 0,
        "qualification": "NO_ROWS" if n == 0 else "PARSE_COMPLETE" if parsed == planned else "INCOMPLETE",
    }


def qualify_artifact(folder, expected_lane):
    """Read an existing pulse folder, independently reconcile counts, emit no raw rows."""
    import json
    import hashlib
    from pathlib import Path
    from pulse_guard import analyze
    folder = Path(folder)
    guard = analyze(folder, expected_lane)
    summary = json.loads((folder / "summary.json").read_bytes())
    details = {}
    for model, counters in guard["providers"].items():
        stats = summary["providers"][model]
        n, unparsed, transport = counters["rows"], counters["unparsed_rows"], counters["transport_errors"]
        # Early credential/series holds intentionally omit transport and graded counts.
        if unparsed != stats.get("unparsed", 0) or transport != stats.get("transport_errors", 0):
            raise ValueError("summary count disagrees with row readback")
        legacy = n if expected_lane == "governance" else n-unparsed
        if stats.get("n_graded", 0) != legacy:
            raise ValueError("legacy denominator disagrees with row readback")
        details[model] = transport_parse_qualification(n, unparsed, transport, stats["correct"], counters["assigned"])
        details[model]["legacy_n_graded"] = legacy
    return {"profile": "gspc-transport-parse-review-v1", "lane": expected_lane,
            "source_sha256": {name: hashlib.sha256((folder / name).read_bytes()).hexdigest()
                              for name in ("summary.json", "rows.jsonl")},
            "providers": details, "comparable_to_board": False, "no_dispatch": True}


def main(argv=None):
    import argparse
    import json
    from pathlib import Path
    parser = argparse.ArgumentParser(description="Offline qualification of an existing pulse artifact; no inference")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--lane", required=True)
    args = parser.parse_args(argv)
    try:
        result = qualify_artifact(args.folder, args.lane)
    except (OSError, LookupError, ValueError, TypeError, AttributeError):
        parser.error("invalid or inconsistent pulse artifact")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
