# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: 2026 CSOAI
import gzip, json, pathlib, sys, tempfile, unittest

import venturi_capsule as v
from adapters import subject_refetch as s

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "scripts" / "freeze"))
import subject_refetch as reader  # noqa: E402


def snap(d, rows, reader_id="csoai.subject-refetch-reader/1", taken="2026-12-01T00:00:00Z"):
    d = pathlib.Path(d); d.mkdir(parents=True, exist_ok=True)
    with gzip.open(d / "snapshot.jsonl.gz", "wt") as f:
        for r in rows:
            f.write(json.dumps({"url": "https://example.org/" + r["item_id"], "bank_file_sha256": "c" * 64,
                                "fetched_at": taken, **r}) + "\n")
    (d / "snapshot.meta.json").write_text(json.dumps({"reader": reader_id, "taken_at": taken}))
    return str(d / "snapshot.jsonl.gz")


def row(item, state="REACHABLE", text="a" * 64, volatile=False):
    return {"axis": "regulator-transparency", "item_id": item, "state": state, "http_status": 200 if state == "REACHABLE" else 503,
            "text_sha256": text if state == "REACHABLE" else None, "content_sha256": text if state == "REACHABLE" else None,
            "volatile": volatile}


class Reader(unittest.TestCase):
    def test_scripts_and_tags_removed_whitespace_collapsed(self):
        raw = b"<html><script>var x=1</script><style>p{}</style><p>Hello&nbsp; <b>world</b></p>\n\n</html>"
        self.assertEqual(reader.page_text(raw), "Hello world")


class Classify(unittest.TestCase):
    def test_states(self):
        A = lambda **k: {"state": "REACHABLE", "text_sha256": "a", **k}
        self.assertEqual(s.classify(A(), A()), "UNCHANGED")
        self.assertEqual(s.classify(A(), A(text_sha256="b")), "CHANGED")
        self.assertEqual(s.classify(A(), {"state": "UNREACHABLE"}), "UNREACHABLE")
        self.assertEqual(s.classify({"state": "UNREACHABLE"}, A()), "REACHABLE_AGAIN")
        self.assertEqual(s.classify(A(volatile=True), A(text_sha256="b")), "VOLATILE")
        self.assertEqual(s.classify(None, A()), "ADDED")
        self.assertEqual(s.classify(A(), None), "REMOVED")


class Modes(unittest.TestCase):
    def test_frozen_one_per_subject(self):
        with tempfile.TemporaryDirectory() as t:
            caps = list(s.capsules(snap(t + "/a", [row("1"), row("2", "UNREACHABLE")]), {}))
            self.assertEqual(sorted(c["measurement_state"] for c in caps), ["REACHABLE", "UNREACHABLE"])
            self.assertTrue(all(c["capsule_id"] == v.capsule_id(c) for c in caps))

    def test_fluid_only_changes_and_volatile_not_signed(self):
        with tempfile.TemporaryDirectory() as t:
            a = snap(t + "/a", [row("1"), row("2"), row("3", volatile=True), row("4")])
            b = snap(t + "/b", [row("1"), row("2", text="b" * 64), row("3", text="c" * 64), row("4", "UNREACHABLE")])
            stats = {}
            caps = list(s.capsules(a, stats, aux=b))
            self.assertEqual(sorted(c["measurement_state"] for c in caps), ["CHANGED", "UNREACHABLE"])
            self.assertEqual(stats["states"]["VOLATILE"], 1)
            self.assertEqual(stats["states"]["UNCHANGED"], 1)

    def test_different_readers_refused(self):
        with tempfile.TemporaryDirectory() as t:
            a = snap(t + "/a", [row("1")]); b = snap(t + "/b", [row("1")], reader_id="other/9")
            with self.assertRaises(ValueError):
                list(s.capsules(a, {}, aux=b))


if __name__ == "__main__":
    unittest.main()
