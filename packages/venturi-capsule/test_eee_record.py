# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: 2026 CSOAI
import gzip, json, pathlib, tempfile, unittest

import venturi_capsule as v
from adapters import eee_record as e

C = "a" * 40


def rec(rid, score, score_type="continuous"):
    return {"evaluation_results": [{"evaluation_result_id": rid, "score_details": {"score": score},
                                    "metric_config": {"score_type": score_type}}]}


def lines(rid, scores):
    return [{"evaluation_result_id": rid, "evaluation": {"score": s}} for s in scores]


def manifest(d, commit, rows):
    d = pathlib.Path(d); d.mkdir(parents=True, exist_ok=True)
    with gzip.open(d / "manifest.jsonl.gz", "wt") as f:
        for p, oid in sorted(rows.items()):
            f.write(json.dumps({"path": p, "oid": oid, "size": 1, "lfs": False}) + "\n")
    (d / "manifest.meta.json").write_text(json.dumps({"repo": "evaleval/EEE_datastore", "commit": commit,
                                                      "frozen_at": "2026-12-01T00:00:00Z", "sidecar_dir": str(d / "cache")}))
    return str(d / "manifest.jsonl.gz")


class Recompute(unittest.TestCase):
    def test_match(self):
        self.assertEqual(e.recompute(rec("r", 0.5), lines("r", [1, 0, 1, 0]))[0], "MATCH")

    def test_mismatch(self):
        state, per = e.recompute(rec("r", 0.75), lines("r", [1, 0, 1, 0]))
        self.assertEqual(state, "MISMATCH"); self.assertEqual(per[0]["n_items"], 4)

    def test_percentage_scale_one_success_in_100_is_one_percent(self):
        record = rec("r", 1.0)
        record["evaluation_results"][0]["metric_config"]["max_score"] = 100
        state, rows = e.recompute(record, lines("r", [1] + [0] * 99))
        self.assertEqual(state, "MATCH")
        self.assertEqual(rows[0]["scale"], 100)

    def test_percentage_scale_half_percent(self):
        record = rec("r", 0.5)
        record["evaluation_results"][0]["metric_config"]["max_score"] = 100
        state, rows = e.recompute(record, lines("r", [1] + [0] * 199))
        self.assertEqual(state, "MATCH")
        self.assertEqual(rows[0]["scale"], 100)

    def test_percentage_scale_does_not_clear_false_one_percent_at_full_success(self):
        record = rec("r", 1.0)
        record["evaluation_results"][0]["metric_config"]["max_score"] = 100
        state, rows = e.recompute(record, lines("r", [1] * 100))
        self.assertEqual(state, "MISMATCH")
        self.assertEqual(rows[0]["scale"], 100)

    def test_no_rows_is_uncheckable_never_pass(self):
        self.assertEqual(e.recompute(rec("r", 0.5), lines("other", [1]))[0], "UNCHECKABLE")

    def test_non_numeric_is_uncheckable(self):
        self.assertEqual(e.recompute(rec("r", 0.5), lines("r", [None, 1]))[0], "UNCHECKABLE")


class Modes(unittest.TestCase):
    def test_frozen_without_sidecar_is_uncheckable(self):
        with tempfile.TemporaryDirectory() as t:
            src = manifest(t + "/a", C, {"data/b/m/x.json": "1" * 40})
            caps = list(e.capsules(src, {}))
            self.assertEqual([c["measurement_state"] for c in caps], ["UNCHECKABLE"])
            self.assertTrue(all(c["capsule_id"] == v.capsule_id(c) for c in caps))

    def test_frozen_with_sidecar_recomputes(self):
        with tempfile.TemporaryDirectory() as t:
            src = manifest(t + "/a", C, {"data/b/m/x.json": "1" * 40, "data/b/m/x_samples.jsonl": "2" * 40})
            cache = pathlib.Path(t) / "a" / "cache" / "data" / "b" / "m"; cache.mkdir(parents=True)
            (cache / "x.json").write_text(json.dumps(rec("r", 0.5)))
            (cache / "x_samples.jsonl").write_text("\n".join(json.dumps(l) for l in lines("r", [1, 0])))
            self.assertEqual([c["measurement_state"] for c in e.capsules(src, {})], ["MATCH"])

    def test_fluid_only_changes(self):
        with tempfile.TemporaryDirectory() as t:
            a = manifest(t + "/a", C, {"data/b/1.json": "1" * 40, "data/b/2.json": "2" * 40, "data/b/3.json": "3" * 40})
            b = manifest(t + "/b", "b" * 40, {"data/b/1.json": "1" * 40, "data/b/2.json": "9" * 40, "data/b/4.json": "4" * 40})
            stats = {}
            states = sorted(c["measurement_state"] for c in e.capsules(a, stats, aux=b))
            self.assertEqual(states, ["ADDED", "CHANGED", "REMOVED"])
            self.assertEqual(stats["n_unchanged"], 1)


if __name__ == "__main__":
    unittest.main()
