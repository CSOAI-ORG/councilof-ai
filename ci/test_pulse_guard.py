import json
import tempfile
import unittest
from pathlib import Path

from pulse_guard import qualify


class Coverage(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.stats = dict(status="LIVE", n=2, correct=1, n_graded=2, unparsed=0,
                          transport_errors=0, accuracy=0.5)
        self.summary = dict(lane="safety", run_id="r", labels=["A", "B"],
                            providers={"lab": self.stats, "off": dict(
                                status="BLOCKED_CREDENTIAL", n=0, correct=0)},
                            bank=dict(unique_pairs=5), panel=dict(n=2, limit=2),
                            live_providers=["lab"])
        self.rows = [dict(scenario=str(i), lane="safety", run_id="r", model="lab",
                          raw="A", prediction="A", gold=g, correct=g == "A",
                          transport_error=None) for i, g in enumerate("AB")]

    def run_check(self):
        (self.folder / "summary.json").write_text(json.dumps(self.summary))
        (self.folder / "rows.jsonl").write_text("".join(json.dumps(r)+"\n" for r in self.rows))
        return qualify(self.folder, "safety")

    def test_complete_with_blocked_peer(self):
        self.assertEqual(self.run_check(), 1)

    def test_empty(self):
        self.rows.clear()
        self.summary["providers"].pop("lab")
        self.summary["live_providers"] = []
        self.assertRaises(ValueError, self.run_check)

    def test_short(self):
        self.rows.pop()
        self.stats.update(n=1, n_graded=1, accuracy=1)
        self.assertRaises(ValueError, self.run_check)

    def test_row_checks(self):
        for key, value in dict(scenario="1", lane="other", run_id="stale",
                               raw="", transport_error="timeout", correct=False).items():
            with self.subTest(key=key):
                original = self.rows[0][key]
                self.rows[0][key] = value
                self.assertRaises(ValueError, self.run_check)
                self.rows[0][key] = original

    def test_unparsed(self):
        self.rows[1]["prediction"] = "UNPARSED"
        self.assertRaises(ValueError, self.run_check)

    def test_summary(self):
        self.stats["accuracy"] = 1
        self.assertRaises(ValueError, self.run_check)
