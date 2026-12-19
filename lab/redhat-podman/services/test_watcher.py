"""Forced-change test for the watcher's compare step. No network. Run: python test_watcher.py"""
import json
import tempfile
from pathlib import Path

import watcher

with tempfile.TemporaryDirectory() as d:
    wd = Path(d)
    t = "https://example.invalid/board"
    a = json.dumps({"rows": [1, 2], "as_of": "2026-12-16", "keep": True}).encode()
    b = json.dumps({"rows": [1, 2, 3], "as_of": "2026-12-17", "new_field": 1, "keep": True}).encode()
    assert watcher.compare_and_record(t, a, "T1", wd) is None, "first capture is a baseline, not a change"
    assert watcher.compare_and_record(t, a, "T2", wd) is None, "identical bytes are not a change"
    rec = watcher.compare_and_record(t, b, "T3", wd)
    assert rec and rec["old_sha256"] != rec["new_sha256"]
    assert rec["old_observed_at"] == "T2" and rec["new_observed_at"] == "T3"
    assert "rows (list[2]->list[3])" in rec["summary"] and "added: new_field" in rec["summary"], rec["summary"]
    lines = (wd / "changes.jsonl").read_text().splitlines()
    assert len(lines) == 1 and json.loads(lines[0]) == rec
    txt = watcher.summarize(b"a\nb\n", b"a\nc\nd\n")
    assert "lines +2 -1" in txt, txt
    print("test_watcher: PASS", json.dumps(rec, sort_keys=True))
