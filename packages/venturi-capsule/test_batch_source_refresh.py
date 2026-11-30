import json
from copy import deepcopy
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
import subprocess
import batch_source_refresh as refresh
import measurement_scope as scope


class SourceRefreshTest(TestCase):
    def test_fresh_capture_is_shared_then_reused(self):
        original = scope.read_report()
        time = refresh.clock() + timedelta(days=1)
        updated = deepcopy(original)
        updated['observed_at'] = time.replace(microsecond=0).isoformat()
        with TemporaryDirectory() as directory:
            def fetch(path):
                path.write_bytes(scope.canonical(updated))
            new, attempt = refresh.for_new_batch(directory, fetch, lambda: time)
            self.assertEqual('OFFICIAL_ACQUISITION_COMPLETED', attempt['mode'])
            called = mock.Mock(side_effect=AssertionError('unnecessary external fetch'))
            used, attempt = refresh.for_new_batch(directory, called, lambda: time + timedelta(seconds=10))
            self.assertEqual(new, used)
            self.assertEqual('RECENT_CAPTURE_REUSED', attempt['mode'])
            called.assert_not_called()

    def test_timeout_and_contention_keep_dated_evidence(self):
        time = refresh.clock() + timedelta(days=1)
        with TemporaryDirectory() as folder:
            fail = mock.Mock(side_effect=subprocess.TimeoutExpired('capture', 240))
            kept, receipt = refresh.for_new_batch(folder, fail, lambda: time)
            self.assertEqual('OFFICIAL_ACQUISITION_UNAVAILABLE', receipt['mode'])
            self.assertEqual(kept['observed_at'], scope.read_report()['observed_at'])
            with refresh.refresh_lock(Path(folder)):
                kept, receipt = refresh.for_new_batch(folder, fail, lambda: time)
                self.assertEqual('REFRESH_IN_PROGRESS', receipt['mode'])
            self.assertEqual(1, fail.call_count)

    def test_individual_capsule_id_binds_snapshot_and_charter(self):
        import gzip
        import venturi_capsule as v
        sample = v.make_capsule('example', 'subject', 'claim', {}, {}, {}, {}, 'UNMEASURED', [], '2026-11-01T01:00:00Z')
        source = scope.read_report()
        receipt = {'mode':'REFRESH_IN_PROGRESS', 'requested_at':source['observed_at'], 'completed_at':source['observed_at']}
        with TemporaryDirectory() as folder, mock.patch.object(refresh, 'for_new_batch', return_value=(source, receipt)) as acquire:
            batch = v.write_batch(folder, 'example', 'example', [sample], {})
            acquire.assert_called_once_with()
            row = json.loads(gzip.decompress((Path(folder) / 'capsules.jsonl.gz').read_bytes()))
            self.assertEqual(row['sources']['measurement_sources']['regulatory_snapshot_sha256'], batch['regulatory_screen']['report_sha256'])
            self.assertNotEqual(row['capsule_id'],sample['capsule_id'])
            v.verify_batch(folder, check_signature=False)
            batch.pop('capsule_source_pins')
            (Path(folder) / 'record.json').write_text(json.dumps(batch))
            with self.assertRaisesRegex(ValueError,'source pins'):
                v.verify_batch(folder,check_signature=False)
