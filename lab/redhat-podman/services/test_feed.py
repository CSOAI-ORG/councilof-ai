"""Forced-change test for the provider-watch feed export and the local alert. No network."""
import json
import tempfile
from pathlib import Path

import provider_watch_feed as f
import watcher

with tempfile.TemporaryDirectory() as d:
    wd = Path(d)
    f.FEED = wd / "provider-diff"
    t = "http://localhost:8091/api/scoreboard?only=rows"
    a = json.dumps({"label": "TEST", "rows": []}).encode()
    b = json.dumps({"label": "TEST", "rows": [{"card_id": "x"}]}).encode()
    assert watcher.compare_and_record(t, a, "T1", wd) is None
    rec = watcher.compare_and_record(t, b, "T2", wd)
    assert rec
    feed = f.export_change(rec, f.FEED)
    assert feed["validator_result"] == "accepted", feed
    leaf = json.loads((f.FEED / feed["leaf"]).read_text())
    assert leaf["sig_ed25519"] is None and leaf["payload"]["prev_sha256"] == rec["old_sha256"]
    assert leaf["payload"]["new_sha256"] == rec["new_sha256"] and rec["summary"] not in json.dumps(leaf)
    st = json.loads((f.FEED / "state.json").read_text())
    assert st["schema"] == "csoai.provider-diff.state/0.1"
    ev = st["targets"][feed["target_id"]]["events"]
    assert len(ev) == 1 and ev[0]["kind"] == "CHANGED" and ev[0]["prev_bytes_sha256"] == rec["old_sha256"]
    al = f.write_alert(rec, feed, wd)
    assert json.loads((wd / "alerts.jsonl").read_text().splitlines()[0]) == al
    print("test_feed: PASS", json.dumps({"feed": feed, "alert": al}, sort_keys=True))
