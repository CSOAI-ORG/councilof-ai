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
