import contextlib
import gzip
import hashlib
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import hf_freeze as h


class ReusePinnedTree(unittest.TestCase):
    def previous(self, root):
        root.mkdir()
        rows = [{'path': 'data/task/model/item.json', 'oid': 'a' * 40, 'lfs': False, 'size': 32}]
        body = b''.join(json.dumps(r).encode() + b'\n' for r in rows)
        (root / 'manifest.jsonl.gz').write_bytes(gzip.compress(body, mtime=0))
        (root / 'manifest.meta.json').write_text(json.dumps({
            'schema': 'csoai.hf-freeze/0.1', 'repo': 'evaleval/EEE_datastore', 'prefix': 'data/',
            'commit': 'b' * 40, 'n_files': 1, 'body_sha256': hashlib.sha256(body).hexdigest(),
            'frozen_at': '2026-12-14T00:00:00Z', 'sidecar_dir': '/previous/cache'}))
        return root / 'manifest.jsonl.gz'

    def test_unchanged_fresh_head_keeps_exact_tree_and_observes_again_without_listing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            previous = self.previous(root / 'previous')
            args = SimpleNamespace(repo='evaleval/EEE_datastore', prefix='data/', commit=None,
                                   previous=str(previous), out=str(root / 'today'))
            with patch.object(h, 'head_commit', return_value='b' * 40) as head, patch.object(h, 'tree') as tree:
                with contextlib.redirect_stdout(io.StringIO()):
                    h.cmd_manifest(args)
            head.assert_called_once_with(args.repo)
            tree.assert_not_called()
            self.assertEqual((root / 'today/manifest.jsonl.gz').read_bytes(), previous.read_bytes())
            meta = json.loads((root / 'today/manifest.meta.json').read_text())
            self.assertTrue(meta['tree_reused_from_same_commit'])
            self.assertNotEqual(meta['frozen_at'], '2026-12-14T00:00:00Z')
            self.assertEqual(meta['sidecar_dir'], str(root / 'today/cache'))

    def test_changed_head_lists_the_new_commit_instead_of_reusing_stale_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            previous = self.previous(root / 'previous')
            args = SimpleNamespace(repo='evaleval/EEE_datastore', prefix='data/', commit=None,
                                   previous=str(previous), out=str(root / 'today'))
            new_rows = [{'path': 'data/task/model/new.json', 'oid': 'd' * 40, 'lfs': False, 'size': 36}]
            with patch.object(h, 'head_commit', return_value='c' * 40), patch.object(h, 'tree', return_value=new_rows) as tree:
                with contextlib.redirect_stdout(io.StringIO()):
                    h.cmd_manifest(args)
            tree.assert_called_once_with(args.repo, 'c' * 40, args.prefix)
            meta = json.loads((root / 'today/manifest.meta.json').read_text())
            self.assertEqual(meta['commit'], 'c' * 40)
            self.assertNotIn('tree_reused_from_same_commit', meta)

    def test_corrupted_previous_tree_cannot_be_relabelled_as_a_fresh_observation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            previous = self.previous(root / 'previous')
            meta_path = previous.with_name('manifest.meta.json')
            meta = json.loads(meta_path.read_text()); meta['body_sha256'] = '0' * 64
            meta_path.write_text(json.dumps(meta))
            args = SimpleNamespace(repo='evaleval/EEE_datastore', prefix='data/', commit=None,
                                   previous=str(previous), out=str(root / 'today'))
            with patch.object(h, 'head_commit', return_value='b' * 40), self.assertRaisesRegex(ValueError, 'digest'):
                h.cmd_manifest(args)
            self.assertFalse((root / 'today/manifest.jsonl.gz').exists())


if __name__ == '__main__':
    unittest.main()
