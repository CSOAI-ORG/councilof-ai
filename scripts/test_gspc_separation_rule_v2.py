#!/usr/bin/env python3
"""Tests for scripts/gspc_separation_rule_v2.py (stdlib unittest).

Run: python3 scripts/test_gspc_separation_rule_v2.py
With GSPC_ROWS_DIR=<dir holding rows/*.jsonl and SHA256SUMS>, it also regenerates the board module
and checks it is byte-identical to functions/api/_gspc_rows_rule_v2.ts.
"""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gspc_separation_rule_v2 as v2  # noqa: E402


class Stats(unittest.TestCase):
    def test_holm_step_down(self):
        h = v2.holm({"a": 0.001, "b": 0.02, "c": 0.04})
        self.assertEqual(h["a"], (1, 0.05 / 3, True))
        self.assertEqual(h["b"], (2, 0.025, True))
        self.assertEqual(h["c"], (3, 0.05, True))
        h = v2.holm({"a": 0.001, "b": 0.03, "c": 0.001})
        self.assertTrue(h["a"][2] and h["c"][2])
        self.assertTrue(h["b"][2])  # rank 3, threshold 0.05, both earlier ranks passed
        h = v2.holm({"a": 0.02, "b": 0.001})
        self.assertTrue(h["b"][2])
        self.assertTrue(h["a"][2])  # rank 2, threshold 0.05
        h = v2.holm({"a": 0.03, "b": 0.03})
        self.assertFalse(h["a"][2] or h["b"][2])  # 0.03 > 0.025 stops at rank 1

    def test_newcombe_contains_point_and_is_bounded(self):
        for t in [(10, 5, 2, 3), (0, 0, 0, 20), (20, 0, 0, 0), (3, 7, 1, 9), (0, 12, 0, 0)]:
            lo, hi = v2.newcombe_paired(*t)
            n = sum(t)
            d = (t[1] - t[2]) / n
            self.assertLessEqual(lo, d + 1e-12)
            self.assertGreaterEqual(hi, d - 1e-12)
            self.assertGreaterEqual(lo, -1.0)
            self.assertLessEqual(hi, 1.0)

    def test_newcombe_swap_symmetry(self):
        lo, hi = v2.newcombe_paired(10, 6, 2, 5)
        lo2, hi2 = v2.newcombe_paired(10, 2, 6, 5)
        self.assertAlmostEqual(lo, -hi2, places=12)
        self.assertAlmostEqual(hi, -lo2, places=12)

    def test_newcombe_narrows_with_n(self):
        lo1, hi1 = v2.newcombe_paired(10, 6, 2, 5)
        lo2, hi2 = v2.newcombe_paired(100, 60, 20, 50)
        self.assertLess(hi2 - lo2, hi1 - lo1)


class Split(unittest.TestCase):
    def test_deterministic_and_stratified(self):
        items = {f"item {i}": ("A" if i % 3 else "B") for i in range(40)}
        d1, h1 = v2.split("axis-x", items)
        d2, h2 = v2.split("axis-x", items)
        self.assertEqual((d1, h1), (d2, h2))
        self.assertEqual(len(d1) + len(h1), 40)
        self.assertFalse(set(d1) & set(h1))
        nA = sum(1 for v in items.values() if v == "A")
        self.assertEqual(sum(1 for t in d1 if items[t] == "A"), int(0.3 * nA + 0.5))

    def test_split_depends_on_axis(self):
        items = {f"item {i}": "A" for i in range(30)}
        self.assertNotEqual(v2.split("a", items)[0], v2.split("b", items)[0])


class Baselines(unittest.TestCase):
    def test_b4_learns_a_keyword(self):
        texts = [f"red thing {i}" for i in range(10)] + [f"blue thing {i}" for i in range(10)]
        golds = ["R"] * 10 + ["B"] * 10
        self.assertEqual(sum(v2.b4_loo(texts, golds)), 20)

    def test_b4_is_near_chance_on_crossed_design(self):
        # label = XOR of two balanced words: unigram NB cannot exceed chance by much
        texts, golds = [], []
        for i in range(10):
            for x in ("alpha", "beta"):
                for y in ("gamma", "delta"):
                    texts.append(f"{x} {y} case {i}")
                    golds.append("1" if (x == "alpha") != (y == "gamma") else "0")
        self.assertLessEqual(sum(v2.b4_loo(texts, golds)) / len(texts), 0.6)

    def test_b1_loo_majority(self):
        self.assertEqual(v2.b1_loo(["a", "a", "b"]), [True, True, False])


class Regenerate(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("GSPC_ROWS_DIR"), "GSPC_ROWS_DIR not set")
    def test_module_is_reproducible(self):
        doc = v2.compute(os.path.join(os.environ["GSPC_ROWS_DIR"], "rows"))
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "functions/api"))
            path = v2.write_ts(tmp, doc)
            got = open(path, "rb").read()
        want = open(os.path.join(HERE, "..", "functions/api/_gspc_rows_rule_v2.ts"), "rb").read()
        self.assertEqual(got, want)


if __name__ == "__main__":
    unittest.main(verbosity=2)
