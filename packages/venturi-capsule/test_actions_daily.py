# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: 2026 CSOAI
"""actions_daily.py: the runner's plan (pending lines) and the carry step refuse what they cannot state truthfully."""
import hashlib, json, pathlib, tempfile, unittest

import actions_daily as ad

B = "/evac-bulk/measurement-capsules-v0.2-"


def batch(day, name, adapter, rec_sha="0" * 64, root="1" * 64):
    return {"dir": f"{B}{day}-{name}", "adapter": adapter, "record_sha256": rec_sha, "merkle_root": root, "n_capsules": 1}


HEAD = {"batches": [batch("2026-10-25", "self_parity", "self_parity"), batch("2026-10-24", "tool_drift", "tool_drift"),
                    batch("2026-09-26", "contract_parity.r2", "contract_parity"),
                    batch("2026-09-26", "mill_cross_runtime", "mill_cross_runtime", root="5" * 64),
                    batch("2026-09-26", "mill_cross_runtime-batch2", "mill_cross_runtime", root="7" * 64),
                    batch("2026-11-04", "operations", "operations")]}


class Pending(unittest.TestCase):
    def test_one_line_per_carried_adapter_in_plan_order(self):
        lines = ad.pending_lines(HEAD)
        self.assertEqual([l.split("=", 1)[0] for l in lines],
                         ["self_parity_daily_source", "tool_drift_daily_source", "contract_parity_daily_source", "operations_daily_source"])
        self.assertIn("the 2026-10-25 batch is carried", lines[0])
        self.assertIn("the 2026-09-26 batch is carried", lines[2])  # a .r2 revision is the adapter's own batch
        self.assertTrue(all(l.split("=", 1)[1].startswith("NOT_UPDATED: ") for l in lines))
        self.assertTrue(all("venturi" not in l.lower() for l in lines))  # chain.py refuses to publish the internal name

    def test_mill_and_siblings_get_no_line(self):
        self.assertFalse(any(l.startswith("mill_cross_runtime") for l in ad.pending_lines(HEAD)))

    def test_an_adapter_with_no_stated_source_host_stops_the_run(self):
        with self.assertRaises(ad.Stop):
            ad.pending_lines({"batches": [batch("2026-11-01", "new_thing", "new_thing")]})

    def test_a_dir_without_a_date_stops_the_run(self):
        with self.assertRaises(ad.Stop):
            ad.pending_lines({"batches": [{"dir": "/x/other", "adapter": "self_parity"}]})


class Carry(unittest.TestCase):
    def setUp(self):
        self.t = pathlib.Path(tempfile.mkdtemp())
        self.site, self.bulk, self.seed = self.t / "site", self.t / "bulk", self.t / "seed"
        self.old_seed, ad.SEED = ad.SEED, self.seed

    def tearDown(self):
        ad.SEED = self.old_seed

    def put(self, d, rec):
        d.mkdir(parents=True)
        caps = b'{"capsule_id":"x"}\n'
        rec = dict(rec, capsules_file={"path": "capsules.jsonl.gz", "sha256": hashlib.sha256(caps).hexdigest()})
        raw = json.dumps(rec).encode()
        (d / "record.json").write_bytes(raw)
        (d / "capsules.jsonl.gz").write_bytes(caps)
        return hashlib.sha256(raw).hexdigest()

    def head(self, rec_sha):
        return {"batches": [batch("2026-11-04", "operations", "operations", rec_sha=rec_sha)]}

    def test_restores_from_the_site_when_the_record_matches(self):
        h = self.put(self.site / "operations", {"n": 1})
        dirs = ad.restore_batches(self.head(h), self.bulk, self.site, ad.load_layout())
        self.assertEqual([d.name for d in dirs], ["measurement-capsules-v0.2-2026-11-04-operations"])
        self.assertEqual(hashlib.sha256((dirs[0] / "record.json").read_bytes()).hexdigest(), h)

    def test_falls_back_to_the_seed_when_the_site_is_behind(self):
        self.put(self.site / "operations", {"n": "older"})
        h = self.put(self.seed / "measurement-capsules-v0.2-2026-11-04-operations", {"n": "head"})
        dirs = ad.restore_batches(self.head(h), self.bulk, self.site, ad.load_layout())
        self.assertEqual(hashlib.sha256((dirs[0] / "record.json").read_bytes()).hexdigest(), h)

    def test_refuses_when_neither_holds_the_head_record(self):
        self.put(self.site / "operations", {"n": "older"})
        with self.assertRaises(ad.Stop) as e:
            ad.restore_batches(self.head("f" * 64), self.bulk, self.site, ad.load_layout())
        self.assertIn("HEAD_BATCH_NOT_ON_SITE", e.exception.why)


class Seed(unittest.TestCase):
    def test_the_seed_batch_is_the_one_the_2026_11_04_head_names(self):
        d = ad.HERE / "seed" / "measurement-capsules-v0.2-2026-11-04-operations"
        raw = (d / "record.json").read_bytes()
        # record_sha256 of the operations batch in measurement-index-v0.2-2026-11-04.json (HF csoai/evidence-index)
        self.assertEqual(hashlib.sha256(raw).hexdigest(), "47dbd4dd842822e17b14ca9375e1f419791995c28adffdfc5d3ce3dbe27d1b23")
        rec = json.loads(raw)
        self.assertEqual(rec["merkle_root"], "1ab9ce6ad69896966f0d52560ae340086aab1f3de6b4050606d8f4108bdbb58e")
        self.assertEqual(hashlib.sha256((d / "capsules.jsonl.gz").read_bytes()).hexdigest(), rec["capsules_file"]["sha256"])


if __name__ == "__main__":
    unittest.main()


class Fresh(unittest.TestCase):
    """12 Dec 2026: an adapter source produced on the runner replaces only that adapter's main carried batch."""

    def dirs(self):
        return [pathlib.Path(b["dir"]) for b in HEAD["batches"]]

    def test_fresh_adapter_gets_no_not_updated_line(self):
        lines = ad.pending_lines(HEAD, fresh={"self_parity"})
        self.assertFalse(any(l.startswith("self_parity_") for l in lines))
        self.assertTrue(any(l.startswith("tool_drift_") for l in lines))

    def test_swap_replaces_the_main_batch_only(self):
        new = pathlib.Path(f"{B}2026-12-12-self_parity")
        out = ad.apply_fresh(self.dirs(), HEAD, {"self_parity": new})
        names = [p.name for p in out]
        self.assertNotIn("measurement-capsules-v0.2-2026-10-25-self_parity", names)
        self.assertIn(new.name, names)
        self.assertEqual(len(out), len(HEAD["batches"]))

    def test_siblings_and_revisions_of_other_adapters_stay(self):
        new = pathlib.Path(f"{B}2026-12-12-mill_cross_runtime")
        out = [p.name for p in ad.apply_fresh(self.dirs(), HEAD, {"mill_cross_runtime": new})]
        self.assertIn("measurement-capsules-v0.2-2026-09-26-mill_cross_runtime-batch2", out)
        self.assertNotIn("measurement-capsules-v0.2-2026-09-26-mill_cross_runtime", out)
        self.assertIn("measurement-capsules-v0.2-2026-09-26-contract_parity.r2", out)

    def test_nothing_fresh_changes_nothing(self):
        self.assertEqual(ad.apply_fresh(self.dirs(), HEAD, {}), self.dirs())

    def test_bad_spec_stops(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(ad.Stop):
                ad.build_fresh("unknown_adapter=/x", "2026-12-12", t, t, True, "github-oidc")
            with self.assertRaises(ad.Stop):
                ad.build_fresh("self_parity", "2026-12-12", t, t, True, "github-oidc")

    def test_unsigned_source_is_carried_with_a_stated_reason(self):
        with tempfile.TemporaryDirectory() as t:
            src = pathlib.Path(t) / "sp" / "2026-12-12"; src.mkdir(parents=True)
            (src / "record.json").write_text("{}\n")
            adapter, dst, why = ad.build_fresh(f"self_parity={src}", "2026-12-12", pathlib.Path(t) / "bulk",
                                               pathlib.Path(t) / "work", False, "github-oidc")
            self.assertEqual(adapter, "self_parity")
            self.assertIsNone(dst)
            self.assertTrue(why.startswith("FRESH_BUILD_FAILED"), why)
            self.assertFalse((pathlib.Path(t) / "bulk").exists() and any((pathlib.Path(t) / "bulk").iterdir()))


class RestoreFromDataBranch(unittest.TestCase):
    """12 Dec 2026: a head batch present only on an unmerged data branch is restored from it, pinned by record_sha256."""

    def _head_with_one_batch(self, t, record_bytes, capsules_bytes):
        import hashlib
        name = "measurement-capsules-v0.2-2026-12-13-self_parity"
        rec = {"capsules_file": {"path": "capsules.jsonl", "sha256": hashlib.sha256(capsules_bytes).hexdigest()}}
        record = json.dumps(rec).encode() if record_bytes is None else record_bytes
        head = {"batches": [{"adapter": "self_parity", "dir": f"/x/{name}", "record_sha256": hashlib.sha256(record).hexdigest()}]}
        return head, name, record

    def _layout(self):
        class L:
            @staticmethod
            def batch_slug(batches, b):
                return "self_parity"
        return L

    def test_restored_from_extra_tree(self):
        with tempfile.TemporaryDirectory() as t:
            t = pathlib.Path(t); caps = b'{"c":1}\n'
            head, name, record = self._head_with_one_batch(t, None, caps)
            br = t / "branch" / "v0.2" / "self_parity"; br.mkdir(parents=True)
            (br / "record.json").write_bytes(record); (br / "capsules.jsonl").write_bytes(caps)
            out = ad.restore_batches(head, t / "bulk", t / "site" / "v0.2", self._layout(), extra=[t / "branch" / "v0.2"])
            self.assertEqual([p.name for p in out], [name])
            self.assertEqual((out[0] / "record.json").read_bytes(), record)

    def test_altered_bytes_on_extra_tree_are_refused(self):
        with tempfile.TemporaryDirectory() as t:
            t = pathlib.Path(t); caps = b'{"c":1}\n'
            head, name, record = self._head_with_one_batch(t, None, caps)
            br = t / "branch" / "v0.2" / "self_parity"; br.mkdir(parents=True)
            (br / "record.json").write_bytes(record + b" "); (br / "capsules.jsonl").write_bytes(caps)
            with self.assertRaises(ad.Stop):
                ad.restore_batches(head, t / "bulk", t / "site" / "v0.2", self._layout(), extra=[t / "branch" / "v0.2"])

    def test_without_extra_the_old_stop_still_applies(self):
        with tempfile.TemporaryDirectory() as t:
            t = pathlib.Path(t)
            head, name, record = self._head_with_one_batch(t, None, b"x")
            with self.assertRaises(ad.Stop):
                ad.restore_batches(head, t / "bulk", t / "site" / "v0.2", self._layout())


class ExistingDayArtifactRestore(unittest.TestCase):
    def test_already_published_day_uses_retained_sources_when_site_lags(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            root = pathlib.Path(root)
            bulk = root / 'bulk'; bulk.mkdir()
            day = '2026-12-13'
            (bulk / ad.INDEX_NAME.format(day)).write_text('{}')
            source = root / 'retained' / 'v0.2'
            args = SimpleNamespace(date=day, bulk=bulk, work=root/'work', site=root/'site',
                                   no_fetch=True, dry_run=False, restore_from=[str(source)])
            with patch.object(ad, 'load_layout'), patch.object(ad, 'verify_chain'), \
                 patch.object(ad, 'restore_batches') as restore, \
                 patch.object(ad, 'vc', return_value=SimpleNamespace(returncode=0)), \
                 patch.object(ad, 'lay_out', return_value={}):
                self.assertEqual(ad.run(args)['state'], 'LAID_OUT')
                self.assertEqual(restore.call_args.kwargs['extra'], [str(source)])
