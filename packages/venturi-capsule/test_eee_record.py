# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: 2026 CSOAI
import gzip, hashlib, json, pathlib, tempfile, unittest

import venturi_capsule as v
from adapters import eee_record as e

C = "a" * 40


def rec(rid, score, score_type="continuous"):
    return {"evaluation_results": [{"evaluation_result_id": rid, "score_details": {"score": score},
                                    "metric_config": {"score_type": score_type}}]}


def lines(rid, scores):
    return [{"evaluation_result_id": rid, "evaluation": {"score": s}} for s in scores]


def byte_pin(raw, *, lfs=False):
    oid = (hashlib.sha256(raw).hexdigest() if lfs else
           hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest())
    return {"oid": oid, "size": len(raw), "lfs": lfs}


def manifest(d, commit, rows):
    d = pathlib.Path(d); d.mkdir(parents=True, exist_ok=True)
    with gzip.open(d / "manifest.jsonl.gz", "wt") as f:
        for p, oid in sorted(rows.items()):
            pin = oid if isinstance(oid, dict) else {"oid": oid, "size": 1, "lfs": False}
            f.write(json.dumps({"path": p, **pin}) + "\n")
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
            cache = pathlib.Path(t) / "a" / "cache" / "data" / "b" / "m"; cache.mkdir(parents=True)
            (cache / "x.json").write_text(json.dumps(rec("r", 0.5)))
            (cache / "x_samples.jsonl").write_text("\n".join(json.dumps(l) for l in lines("r", [1, 0])))
            src = manifest(t + "/a", C, {"data/b/m/x.json": byte_pin((cache / "x.json").read_bytes()),
                                          "data/b/m/x_samples.jsonl": byte_pin((cache / "x_samples.jsonl").read_bytes())})
            self.assertEqual([c["measurement_state"] for c in e.capsules(src, {})], ["MATCH"])

    def test_fluid_only_changes(self):
        with tempfile.TemporaryDirectory() as t:
            a = manifest(t + "/a", C, {"data/b/1.json": "1" * 40, "data/b/2.json": "2" * 40, "data/b/3.json": "3" * 40})
            b = manifest(t + "/b", "b" * 40, {"data/b/1.json": "1" * 40, "data/b/2.json": "9" * 40, "data/b/4.json": "4" * 40})
            stats = {}
            states = sorted(c["measurement_state"] for c in e.capsules(a, stats, aux=b))
            self.assertEqual(states, ["ADDED", "CHANGED", "REMOVED"])
            self.assertEqual(stats["n_unchanged"], 1)


class EvidencePins(unittest.TestCase):
    RECORD = "data/b/m/x.json"
    SIDECAR = "data/b/m/x_samples.jsonl"

    def prepared(self, t, *, lfs=False):
        cache = pathlib.Path(t) / "a" / "cache"
        data = {
            self.RECORD: json.dumps(rec("r", 0.5)).encode(),
            self.SIDECAR: "\n".join(json.dumps(l) for l in lines("r", [1, 0])).encode(),
        }
        for path, raw in data.items():
            f = cache / path
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(raw)
        src = manifest(t + "/a", C, {p: byte_pin(b, lfs=lfs) for p, b in data.items()})
        return src, cache

    def test_frozen_lfs_pin(self):
        with tempfile.TemporaryDirectory() as t:
            src, _ = self.prepared(t, lfs=True)
            self.assertEqual(list(e.capsules(src, {}))[0]["measurement_state"], "MATCH")

    def test_frozen_record_same_length_tamper(self):
        with tempfile.TemporaryDirectory() as t:
            src, cache = self.prepared(t)
            f = cache / self.RECORD
            f.write_bytes(f.read_bytes().replace(b'0.5', b'0.6'))
            self.assertEqual(list(e.capsules(src, {}))[0]["measurement_state"], "UNCHECKABLE")

    def test_frozen_sidecar_same_length_tamper(self):
        with tempfile.TemporaryDirectory() as t:
            src, cache = self.prepared(t, lfs=True)
            f = cache / self.SIDECAR
            f.write_bytes(f.read_bytes().replace(b'"score": 1', b'"score": 0'))
            self.assertEqual(list(e.capsules(src, {}))[0]["measurement_state"], "UNCHECKABLE")

    def test_frozen_truncated_valid_json(self):
        with tempfile.TemporaryDirectory() as t:
            src, cache = self.prepared(t)
            f = cache / self.SIDECAR
            f.write_bytes(f.read_bytes().splitlines()[0])
            self.assertEqual(list(e.capsules(src, {}))[0]["measurement_state"], "UNCHECKABLE")

    def test_frozen_symlink_cache_refused(self):
        with tempfile.TemporaryDirectory() as t:
            src, cache = self.prepared(t)
            f = cache / self.SIDECAR
            original = f.with_suffix(".original")
            f.rename(original)
            f.symlink_to(original)
            self.assertEqual(list(e.capsules(src, {}))[0]["measurement_state"], "UNCHECKABLE")

    def test_frozen_missing_sidecar(self):
        with tempfile.TemporaryDirectory() as t:
            src, cache = self.prepared(t)
            (cache / self.SIDECAR).unlink()
            self.assertEqual(list(e.capsules(src, {}))[0]["measurement_state"], "UNCHECKABLE")

    def test_frozen_malformed_pinned_json(self):
        with tempfile.TemporaryDirectory() as t:
            src, cache = self.prepared(t)
            raw = b"not json"
            (cache / self.SIDECAR).write_bytes(raw)
            src = manifest(t + "/a", C, {self.RECORD: byte_pin((cache / self.RECORD).read_bytes()),
                                             self.SIDECAR: byte_pin(raw)})
            self.assertEqual(list(e.capsules(src, {}))[0]["measurement_state"], "UNCHECKABLE")

    def test_partial_recompute_stays_uncheckable(self):
        record = rec("r", 0.5)
        record["evaluation_results"] += rec("missing", 0.5)["evaluation_results"]
        state, per = e.recompute(record, lines("r", [1, 0]))
        self.assertEqual(state, "UNCHECKABLE")
        self.assertEqual([x["state"] for x in per], ["MATCH", "UNCHECKABLE"])

    def test_mismatch_still_dominates_partial(self):
        record = rec("r", 0.5)
        record["evaluation_results"] += rec("missing", 0.5)["evaluation_results"]
        state, per = e.recompute(record, lines("r", [1, 1]))
        self.assertEqual(state, "MISMATCH")
        self.assertEqual([x["state"] for x in per], ["MISMATCH", "UNCHECKABLE"])

    def fluid(self, old, new):
        with tempfile.TemporaryDirectory() as t:
            a = manifest(t + "/a", C, old)
            b = manifest(t + "/b", "b" * 40, new)
            stats = {}
            return list(e.capsules(a, stats, aux=b)), stats

    def test_sidecar_only_change(self):
        old = {self.RECORD: "1" * 40, self.SIDECAR: "2" * 40}
        new = {self.RECORD: "1" * 40, self.SIDECAR: "3" * 40}
        caps, stats = self.fluid(old, new)
        self.assertEqual(stats["n_changed"], 1)
        self.assertEqual(stats["n_unchanged"], 0)
        c, = caps
        self.assertEqual(c["measurement_state"], "CHANGED")
        self.assertFalse(c["differential"]["record_changed"])
        self.assertTrue(c["differential"]["sidecar_changed"])
        self.assertEqual(c["sources"]["t1_sidecar_oid"], "2" * 40)
        self.assertEqual(c["sources"]["t2_sidecar_oid"], "3" * 40)
        self.assertEqual(c["capsule_id"], v.capsule_id(c))

    def test_sidecar_added(self):
        caps, stats = self.fluid({self.RECORD: "1" * 40},
                                 {self.RECORD: "1" * 40, self.SIDECAR: "2" * 40})
        self.assertEqual(stats["n_changed"], 1)
        self.assertIsNone(caps[0]["declared"]["sidecar"])
        self.assertEqual(caps[0]["observed"]["sidecar"]["oid"], "2" * 40)

    def test_sidecar_removed(self):
        caps, stats = self.fluid({self.RECORD: "1" * 40, self.SIDECAR: "2" * 40},
                                 {self.RECORD: "1" * 40})
        self.assertEqual(stats["n_changed"], 1)
        self.assertEqual(caps[0]["declared"]["sidecar"]["oid"], "2" * 40)
        self.assertIsNone(caps[0]["observed"]["sidecar"])

    def test_identical_pair_unchanged(self):
        same = {self.RECORD: "1" * 40, self.SIDECAR: "2" * 40}
        caps, stats = self.fluid(same, same)
        self.assertEqual(caps, [])
        self.assertEqual(stats["n_unchanged"], 1)


# Per-sample (score x rows) shapes of two Epoch AI records in evaleval/EEE_datastore at 7a8d7be (numbers only).
# Each row carries its sample's reduced score; errored epochs have no row, so samples have unequal row counts.
# claude-sonnet-4-6 / otis-mock-aime-2024-2025: published 0.857936507936508 (= log accuracy, inspect "mean" reducer).
SONNET46_OTIS = (
    "1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1/4x8 1x8 0x7 1x8 1x8 1x8 1x8 5/8x8 1x8 1x8 1x8 1x8 1x8 3/8x8 "
    "3/4x8 6/7x7 1x8 1/4x8 1/2x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 0x7 0x8 "
)
# gpt-5.4-2026-03-05 / gpqa-diamond: published 0.933, while the run's own log accuracy is 0.936397147691564
# (record flags epoch_log_score_matches_published = false). Must stay MISMATCH after the reducer fix.
GPT54_GPQA = (
    "1x8 1x8 1x8 1x8 1x8 1/2x8 1x8 1x8 1x8 1x8 1/8x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1/6x6 1x8 1x8 0x8 1x8 1x8 1x8 "
    "1x8 1x8 1x8 1x8 0x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 7/8x8 1x8 1x8 5/7x7 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 "
    "1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x1 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 7/8x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 "
    "1x8 1x8 1x8 1x8 1x8 1/8x8 1x8 1x8 1x8 1x5 1x8 1x8 1x8 1x8 7/8x8 0x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 "
    "1x8 7/8x8 1x8 1x8 1x8 1x2 1x8 3/4x8 1x8 1x8 1x8 5/7x7 1x8 1x8 1x8 1x8 1x8 1x8 1x3 1x8 1x8 1x8 0x8 1x8 1x8 1x8 "
    "0x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 3/4x8 1x8 1x8 1/2x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 "
    "1x8 1x8 5/8x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1/2x2 1x8 3/4x4 1x8 1x8 1x8 1x8 1x8 "
    "1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 1x8 7/8x8 1x8 7/8x8 1x8 0x8 "
)


def epoch_lines(rid, shape):
    out = []
    for i, tok in enumerate(shape.split()):
        score, n = tok.split("x")
        a, _, b = score.partition("/")
        s = int(a) / int(b) if b else float(a)
        out += [{"evaluation_result_id": rid, "sample_id": "s%d" % i, "evaluation": {"score": s}}] * int(n)
    return out


class EpochReducer(unittest.TestCase):
    def test_uneven_epochs_use_per_sample_mean(self):
        rows = epoch_lines("r", "1x3 0x1")          # flat row mean 0.75; per-sample mean 0.5
        state, per = e.recompute(rec("r", 0.5), rows)
        self.assertEqual(state, "MATCH")
        self.assertEqual(per[0]["n_samples"], 2)
        self.assertEqual(per[0]["n_items"], 4)

    def test_real_shape_sonnet46_otis_matches(self):
        rows = epoch_lines("r", SONNET46_OTIS)
        self.assertEqual(len(rows), 357)
        state, per = e.recompute(rec("r", 0.857936507936508), rows)
        self.assertEqual(state, "MATCH", per)
        flat = sum(r["evaluation"]["score"] for r in rows) / len(rows)
        self.assertGreater(abs(flat - 0.857936507936508), 1e-3)   # the old flat rule's MISMATCH

    def test_real_shape_gpt54_gpqa_stays_mismatch(self):
        rows = epoch_lines("r", GPT54_GPQA)
        self.assertEqual(len(rows), 1541)
        state, per = e.recompute(rec("r", 0.933), rows)
        self.assertEqual(state, "MISMATCH")
        self.assertAlmostEqual(float(per[0]["recomputed"]), 0.936397147691564, places=9)

    def test_rows_without_sample_id_keep_flat_mean(self):
        state, per = e.recompute(rec("r", 0.75), lines("r", [1, 1, 1, 0]))
        self.assertEqual(state, "MATCH")
        self.assertNotIn("n_samples", per[0])


if __name__ == "__main__":
    unittest.main()
