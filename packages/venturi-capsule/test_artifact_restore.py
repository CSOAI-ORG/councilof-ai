import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

import artifact_restore as ar


class ArtifactRestoreTest(unittest.TestCase):
    def run_record(self, **changes):
        return dict({'id': 4, 'path': ar.WORKFLOW, 'head_branch': 'master',
                     'event': 'schedule', 'status': 'completed',
                     'head_repository': {'full_name': 'example/council'}}, **changes)

    def archive(self):
        data = io.BytesIO()
        with zipfile.ZipFile(data, 'w') as archive:
            archive.writestr('v0.2/index.json', '{}')
            archive.writestr('v0.2/self_parity/record.json', '{"source":"fixture"}')
        return data.getvalue()

    def test_only_completed_publisher_runs_can_supply_artifacts(self):
        self.assertTrue(ar.trusted_run(self.run_record(), 'example/council', 5))
        for changed in [{'event': 'pull_request'}, {'head_branch': 'other'},
                        {'status': 'in_progress'}, {'path': '.github/workflows/other.yml'},
                        {'head_repository': {'full_name': 'outside/council'}}, {'id': 5}]:
            self.assertFalse(ar.trusted_run(self.run_record(**changed), 'example/council', 5))

    def test_failed_landing_run_remains_recoverable(self):
        raw = self.archive()
        item = {'id': 8, 'name': 'capsule-site-4', 'expired': False,
                'size_in_bytes': len(raw), 'digest': 'sha256:' + hashlib.sha256(raw).hexdigest()}
        def read(path):
            if '/workflows/' in path:
                return json.dumps({'workflow_runs': [self.run_record(conclusion='failure')]}).encode()
            if path.endswith('/runs/4/artifacts'):
                return json.dumps({'artifacts': [item]}).encode()
            self.assertTrue(path.endswith('/artifacts/8/zip'))
            return raw
        with tempfile.TemporaryDirectory() as work:
            [restored] = ar.restore('example/council', 5, work, read=read)
            self.assertEqual(json.loads((restored/'self_parity/record.json').read_text()), {'source': 'fixture'})

    def test_archive_digest_and_member_paths_are_checked(self):
        raw = self.archive()
        with tempfile.TemporaryDirectory() as work:
            with self.assertRaises(ValueError):
                ar.extract(raw, 'sha256:'+'0'*64, Path(work))
            bad = io.BytesIO()
            with zipfile.ZipFile(bad, 'w') as archive:
                archive.writestr('v0.2/index.json', '{}')
                archive.writestr('../outside.json', '{}')
            payload = bad.getvalue()
            with self.assertRaises(ValueError):
                ar.extract(payload, 'sha256:'+hashlib.sha256(payload).hexdigest(), Path(work))
            self.assertEqual(list(Path(work).iterdir()), [])


if __name__ == '__main__':
    unittest.main()
