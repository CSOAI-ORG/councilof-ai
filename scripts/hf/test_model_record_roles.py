import copy
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
import subprocess
import sys
import tempfile

import product_cards as cards
from publish_product_cards import validate

ROWS = [json.loads(line) for line in Path(__file__).with_name('fixtures').joinpath('model-record-roles-2026-11-30.jsonl').read_text().splitlines()]


class ModelRecordRoles(unittest.TestCase):
    def test_roles_replace_the_inference_label_and_unsubstantiated_introduction(self):
        for row in ROWS:
            with self.subTest(repo=row['id']):
                after, _ = cards.render_hf(row)
                self.assertNotIn('\npipeline_tag:', after)
                self.assertIn('pretty_name: "' + row['id'].split('/')[1] + ' — measurement record"', after)
                self.assertIn('not downloadable model weights', after)
                self.assertNotIn('An in-house CSOAI care/refusal fine-tune', after)
                self.assertEqual(cards.render_hf({**row, 'readme': after}), (after, 0))

    def test_results_licence_signatures_and_dated_history_are_preserved(self):
        for row in ROWS:
            with self.subTest(repo=row['id']):
                after, _ = cards.render_hf(row)
                self.assertIn('license: apache-2.0', after)
                self.assertEqual(row['readme'].split('model-index:', 1)[1].split('\n---', 1)[0], after.split('model-index:', 1)[1].split('\n---', 1)[0])
                self.assertEqual(row['readme'].split('> **No weights are published', 1)[1], after.split('> **No weights are published', 1)[1])

    def test_changed_parent_source_kind_visibility_or_inventory_is_refused(self):
        for field, value in [('sha', 'b' * 40), ('readme', 'unreviewed text'), ('kind', 'dataset'), ('private', True), ('files', ['README.md', '.gitattributes', 'model.safetensors'])]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                cards.render_hf({**ROWS[0], field: value})

    def test_other_repositories_are_unchanged(self):
        row = {**ROWS[0], 'id': 'csoai/unrelated'}
        self.assertEqual(cards.render_hf(row), (row['readme'], 0))

    def test_bounded_cli_refuses_missing_or_extra_targets_and_incomplete_sources(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for rows in [ROWS[:1], ROWS + [{**ROWS[0], 'id': 'csoai/unrelated'}], [ROWS[0], {**ROWS[1], 'readme': 'unreviewed'}]]:
                (root / 'audit.jsonl').write_text(''.join(json.dumps(row) + '\n' for row in rows))
                result = subprocess.run([sys.executable, str(Path(cards.__file__)), '--model-records-only', '--audit', str(root / 'audit.jsonl'), '--out', str(root / 'out')], capture_output=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((root / 'out' / 'manifest.json').exists())

    def test_publisher_checks_inventory_even_for_an_already_published_card(self):
        row = ROWS[0]
        proposed, _ = cards.render_hf(row)
        entry = dict(id=row['id'], kind='model', record_role=True, expected_files=row['files'], parent=row['sha'], before_sha256=hashlib.sha256(row['readme'].encode()).hexdigest(), after_sha256=hashlib.sha256(proposed.encode()).hexdigest())
        info = SimpleNamespace(private=False, sha=row['sha'], siblings=[SimpleNamespace(rfilename=name, blob_id='a' * 40) for name in row['files']])
        self.assertTrue(validate(entry, info, row['readme'].encode(), proposed.encode()))
        self.assertFalse(validate(entry, info, proposed.encode(), proposed.encode()))
        for unexpected in ['weights.bin', 'notes.json']:
            changed = copy.copy(info)
            changed.siblings = info.siblings + [SimpleNamespace(rfilename=unexpected, blob_id='b' * 40)]
            with self.subTest(file=unexpected), self.assertRaises(ValueError):
                validate(entry, changed, proposed.encode(), proposed.encode())
        with self.assertRaises(ValueError):
            validate({**entry, 'id': 'csoai/unrelated'}, info, row['readme'].encode(), proposed.encode())


if __name__ == '__main__':
    unittest.main()
