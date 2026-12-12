# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: 2026 CSOAI
"""The daily index does not repeat a home-directory path from a batch record's source block (SOURCE_PATH_RULE).

The record keeps its bytes (signed, OTS-stamped, pinned by record_sha256); only the index's copy of the source block is
given repository-relative. Capsule ids, the batch root, index_root and root_over_batch_merkle_roots are unchanged."""
import json, re, unittest

import venturi_capsule as v
from test_chain import ChainBase, ns

HOME = re.compile(r"(?<![A-Za-z0-9._~%+-])/(?:Users|home)/[A-Za-z0-9._-]+/")  # the site's local_home_path rule
REAL = "/home/ubuntu/lanes/cross-ledger-funds/public/interop/cross-ledger-benji-2026-09-25.json"


class PublicPath(unittest.TestCase):
    def test_paths(self):
        self.assertEqual(v.public_path(REAL), "public/interop/cross-ledger-benji-2026-09-25.json")
        self.assertEqual(v.public_path("/Users/someone/x/public/a/b.json"), "public/a/b.json")
        self.assertEqual(v.public_path("/home/runner/work/out/rows.jsonl.gz"), "rows.jsonl.gz")
        for same in ("/evac-bulk/xl-daily/2026-10-25/xl-daily-2026-10-25.json", "public/interop/a.json",
                     "https://example.org/home/user/x", "/homestead/a/b", None, 3, "VERIFIES"):
            self.assertEqual(v.public_path(same), same)

    def test_structure_and_pins_kept(self):
        src = {"records": [{"file": REAL, "sha256": "ab" * 32, "signature": "VERIFIES"}], "skipped_files": ["x.json"]}
        out = v.public_source(src)
        self.assertEqual(out["records"][0]["sha256"], "ab" * 32)
        self.assertEqual(out["skipped_files"], ["x.json"])
        self.assertEqual(set(out["records"][0]), set(src["records"][0]))
        self.assertEqual(src["records"][0]["file"], REAL)  # the input is not mutated
        self.assertIsNone(v.public_source(None))


class IndexSourcePaths(ChainBase):
    def setUp(self):
        super().setUp()
        # Rebuild the batch the way the cross_ledger adapter on the index host did: the record's source block names
        # each input by its path in a lane checkout under a home directory.
        import shutil
        from test_adapters import ALL_FIXTURES
        from adapters import cross_ledger
        shutil.rmtree(self.batch)
        names = ("cross-ledger-benji-2026-09-25.json", "cross-ledger-usdc-2026-09-25.json")
        source = {"records": [{"file": "/home/someone/lanes/cross-ledger-funds/public/interop/" + n, "asset": n[13:18],
                               "sha256": v.sha(n.encode()), "signature": "VERIFIES"} for n in names],
                  "skipped_files": ["institutional-evidence-links-2026-10-25.json"]}
        v.write_batch(self.batch, "cross_ledger", cross_ledger.KIND, ALL_FIXTURES["cross_ledger"](), {"source": source},
                      capture_for_run=None)
        v.sign(ns(out=str(self.batch)))
        self.raw_record = (self.batch / "record.json").read_bytes()

    def test_index_carries_no_home_path_and_roots_hold(self):
        self.day("2026-09-26")
        raw = self.f("2026-09-26").read_bytes()
        doc = json.loads(raw)
        # batches[].dir is where the batch sits on the machine running the index (/evac-bulk/ on the runner, a temp
        # dir here) and is not the source block's concern; everything else in the index is read.
        shown = dict(doc, batches=[{k: x for k, x in b.items() if k != "dir"} for b in doc["batches"]])
        self.assertIsNone(HOME.search(json.dumps(shown, ensure_ascii=False)))
        self.assertIn(b"/home/someone/", self.raw_record)  # the record keeps its signed bytes
        self.assertEqual((self.batch / "record.json").read_bytes(), self.raw_record)
        b = doc["batches"][0]
        self.assertEqual(b["record_sha256"], v.sha(self.raw_record))
        files = [r["file"] for r in b["source"]["records"]]
        self.assertTrue(files and all(f.startswith("public/interop/") for f in files))
        rec = json.loads(self.raw_record)
        self.assertEqual([r["sha256"] for r in b["source"]["records"]], [r["sha256"] for r in rec["source"]["records"]])
        self.assertEqual(b["merkle_root"], rec["merkle_root"])
        _, _, ids = v.verify_batch(self.batch)
        self.assertEqual(doc["index_root"], v.merkle_root(ids))
        self.assertEqual(doc["root_over_batch_merkle_roots"], v.merkle_root([rec["merkle_root"]]))
        self.assertEqual(doc["source_path_rule"], v.SOURCE_PATH_RULE)
        v.verify_index(ns(file=str(self.f("2026-09-26"))))  # the index verifies, signature included


if __name__ == "__main__":
    unittest.main()
