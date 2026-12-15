import copy
from contextlib import redirect_stdout
import gzip
import hashlib
import io
import json
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import eee_checkpoint as e


def frozen(rows=None, **overrides):
    rows = rows or [{'path': 'data/benchmark/model/record.json', 'oid': 'a' * 40, 'lfs': False, 'size': 42}]
    body = b''.join(json.dumps(row, sort_keys=True).encode() + b'\n' for row in rows)
    compressed = gzip.compress(body, mtime=0)
    meta = {'schema': 'csoai.hf-freeze/0.1', 'repo': e.SOURCE, 'prefix': 'data/', 'commit': 'b' * 40,
            'n_files': len(rows), 'body_sha256': hashlib.sha256(body).hexdigest(), 'frozen_at': '2026-12-14T06:17:00Z'}
    meta.update(overrides)
    return compressed, json.dumps(meta).encode()


def archive(prefix='', pair=None, extras=None):
    pair = pair or frozen()
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w') as z:
        z.writestr(prefix + 'manifest.jsonl.gz', pair[0])
        z.writestr(prefix + 'manifest.meta.json', pair[1])
        for name, data in extras or []:
            z.writestr(name, data)
    raw = output.getvalue()
    return raw, 'sha256:' + hashlib.sha256(raw).hexdigest()


def saved_manifest(directory, rows=None, **metadata):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    compressed, meta = frozen(rows, **metadata)
    (directory / 'manifest.jsonl.gz').write_bytes(compressed)
    (directory / 'manifest.meta.json').write_bytes(meta)
    return directory / 'manifest.jsonl.gz'


class Checkpoints(unittest.TestCase):
    def run_record(self, **overrides):
        record = {'id': 40, 'path': e.WORKFLOW, 'head_branch': 'master', 'event': 'schedule',
                  'status': 'completed', 'conclusion': 'success', 'head_sha': 'c' * 40,
                  'head_repository': {'full_name': 'example/council'}}
        record.update(overrides)
        return record

    def test_only_prior_successful_same_repository_main_runs_are_eligible(self):
        self.assertTrue(e.trusted_run(self.run_record(), 'example/council', 50))
        for change in [{'id': 50}, {'id': 60}, {'id': True}, {'event': 'pull_request'},
                       {'head_branch': 'candidate'}, {'conclusion': 'failure'}, {'status': 'in_progress'},
                       {'path': '.github/workflows/another.yml'}, {'head_repository': {'full_name': 'outside/fork'}}]:
            with self.subTest(change=change):
                self.assertFalse(e.trusted_run(self.run_record(**change), 'example/council', 50))

    def test_both_existing_and_small_checkpoints_restore_only_exact_manifest_bytes(self):
        pair = frozen()
        for prefix in ('', 'today/'):
            with self.subTest(prefix=prefix), tempfile.TemporaryDirectory() as tmp:
                raw, digest = archive(prefix, pair, [('batch/capsules.jsonl.gz', b'not extracted')])
                result = e.extract_manifest(raw, digest, tmp)
                self.assertEqual({p.name for p in Path(tmp).iterdir()}, {'manifest.jsonl.gz', 'manifest.meta.json'})
                self.assertEqual((Path(tmp) / 'manifest.jsonl.gz').read_bytes(), pair[0])
                self.assertEqual((Path(tmp) / 'manifest.meta.json').read_bytes(), pair[1])
                self.assertEqual(result['source_commit'], 'b' * 40)

    def test_restores_without_a_huggingface_token_or_publication_switch(self):
        raw, digest = archive('today/')
        item = {'id': 8, 'name': 'eee-capsules-40', 'expired': False, 'size_in_bytes': len(raw),
                'digest': digest, 'workflow_run': {'id': 40, 'head_sha': 'c' * 40}}
        def read(path):
            if '/workflows/' in path:
                return json.dumps({'workflow_runs': [self.run_record()]}).encode()
            if '/runs/40/artifacts' in path:
                return json.dumps({'artifacts': [item]}).encode()
            self.assertEqual(path, 'repos/example/council/actions/artifacts/8/zip')
            return raw
        with tempfile.TemporaryDirectory() as tmp, patch.dict('os.environ', {}, clear=True):
            result = e.restore('example/council', 50, tmp, read=read)
        self.assertEqual(result['state'], 'RESTORED')
        self.assertEqual(result['artifact_id'], 8)

    def test_absent_checkpoint_is_explicit_but_transport_failure_is_not_absence(self):
        result = e.restore('example/council', 50, '/unused', read=lambda _: b'{"workflow_runs":[]}')
        self.assertEqual(result['state'], 'NO_RETAINED_CHECKPOINT')
        def unavailable(_):
            raise ValueError('GitHub read unavailable')
        with self.assertRaisesRegex(ValueError, 'unavailable'):
            e.restore('example/council', 50, '/unused', read=unavailable)

    def test_archive_and_manifest_tampering_are_rejected_before_writing(self):
        raw, digest = archive()
        bad_pair = (frozen()[0], frozen(body_sha256='0' * 64)[1])
        bad_raw, bad_digest = archive(pair=bad_pair)
        for data, pin in ((raw + b'changed', digest), (raw, None), (bad_raw, bad_digest)):
            with self.subTest(pin=pin), tempfile.TemporaryDirectory() as tmp:
                with self.assertRaises(ValueError):
                    e.extract_manifest(data, pin, tmp)
                self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_wrong_source_count_duplicates_and_path_traversal_are_rejected(self):
        row = {'path': 'data/item.json', 'oid': 'a' * 40, 'lfs': False, 'size': 5}
        bad = [frozen(repo='outside/data'), frozen(n_files=2), frozen([row, row]),
               frozen([{**row, 'path': 'data/../item.json'}]), frozen([{**row, 'lfs': True}]),
               frozen(frozen_at=None), frozen(frozen_at='2026-12-14T06:17:00+00:00'),
               frozen(frozen_at='2026-02-30T06:17:00Z')]
        for pair in bad:
            with self.subTest(pair=pair), self.assertRaises(ValueError):
                e.validate_manifest(*pair)

    def test_unsafe_ambiguous_or_oversized_archives_are_rejected(self):
        pair = frozen()
        link = zipfile.ZipInfo('link')
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        extras = [[('../outside', b'x')], [(link, b'outside')],
                  [('today/manifest.jsonl.gz', pair[0]), ('today/manifest.meta.json', pair[1])]]
        for extra in extras:
            raw, digest = archive(extras=extra)
            with self.subTest(extra=extra), tempfile.TemporaryDirectory() as tmp, self.assertRaises(ValueError):
                e.extract_manifest(raw, digest, tmp)
        with patch.object(e, 'MAX_BODY', 4), self.assertRaisesRegex(ValueError, 'expansion'):
            e.validate_manifest(*pair)

    def test_rejects_artifact_from_different_run_or_head_and_duplicate_names(self):
        raw, digest = archive()
        good = {'id': 8, 'name': 'eee-manifest-40', 'expired': False, 'size_in_bytes': len(raw),
                'digest': digest, 'workflow_run': {'id': 40, 'head_sha': 'c' * 40}}
        cases = [[{**good, 'workflow_run': {'id': 41, 'head_sha': 'c' * 40}}],
                 [{**good, 'workflow_run': {'id': 40, 'head_sha': 'd' * 40}}], [good, copy.deepcopy(good)]]
        for items in cases:
            def read(path):
                if '/workflows/' in path:
                    return json.dumps({'workflow_runs': [self.run_record()]}).encode()
                return json.dumps({'artifacts': items}).encode()
            with self.subTest(items=items), tempfile.TemporaryDirectory() as tmp, self.assertRaises(ValueError):
                e.restore('example/council', 50, tmp, read=read)

    def test_expired_checkpoint_does_not_get_downloaded(self):
        def read(path):
            if '/workflows/' in path:
                return json.dumps({'workflow_runs': [self.run_record()]}).encode()
            self.assertIn('/runs/40/artifacts', path)
            return b'{"artifacts":[{"name":"eee-manifest-40","expired":true}]}'
        result = e.restore('example/council', 50, '/unused', read=read)
        self.assertEqual(result['state'], 'NO_RETAINED_CHECKPOINT')

    def test_unsigned_manual_legacy_is_skipped_before_download_and_prior_schedule_restores(self):
        raw, digest = archive('today/')
        calls = []
        def read(path):
            calls.append(path)
            if '/workflows/' in path:
                return json.dumps({'workflow_runs': [self.run_record(id=41, event='workflow_dispatch'),
                                                    self.run_record()]}).encode()
            if '/runs/' in path:
                run_id = 41 if '/runs/41/' in path else 40
                return json.dumps({'artifacts': [{'id': run_id, 'name': f'eee-capsules-{run_id}',
                    'expired': False, 'size_in_bytes': len(raw), 'digest': digest,
                    'workflow_run': {'id': run_id, 'head_sha': 'c' * 40}}]}).encode()
            self.assertEqual(path, 'repos/example/council/actions/artifacts/40/zip')
            return raw
        with tempfile.TemporaryDirectory() as tmp:
            result = e.restore('example/council', 50, tmp, read=read)
        self.assertEqual(result['workflow_run_id'], 40)
        self.assertEqual(result['skipped'], [{'workflow_run_id': 41, 'artifact_name': 'eee-capsules-41',
                                            'reason': 'LEGACY_MANUAL_RUN_DRY_STATE_UNKNOWN'}])
        self.assertFalse(any('/artifacts/41/zip' in path for path in calls))

    def test_manual_legacy_signature_presence_cannot_make_the_run_eligible(self):
        # Even an archive that advertises a signed batch is ambiguous without the
        # dispatch inputs. Do not download or inspect it to infer dry-run state.
        raw, digest = archive('today/', extras=[('batch/record.signed.json', b'{"signature":"untrusted"}')])
        def read(path):
            if '/workflows/' in path:
                return json.dumps({'workflow_runs': [self.run_record(event='workflow_dispatch')]}).encode()
            self.assertIn('/runs/40/artifacts', path)
            return json.dumps({'artifacts': [{'id': 8, 'name': 'eee-capsules-40', 'expired': False,
                'size_in_bytes': len(raw), 'digest': digest, 'workflow_run': {'id': 40, 'head_sha': 'c' * 40}}]}).encode()
        result = e.restore('example/council', 50, '/unused', read=read)
        self.assertEqual(result['state'], 'NO_RETAINED_CHECKPOINT')
        self.assertEqual(result['skipped'][0]['reason'], 'LEGACY_MANUAL_RUN_DRY_STATE_UNKNOWN')

    def test_dedicated_checkpoint_is_preferred_and_manual_non_dry_runs_can_resume(self):
        raw, digest = archive()
        def read(path):
            if '/workflows/' in path:
                return json.dumps({'workflow_runs': [self.run_record(event='workflow_dispatch')]}).encode()
            if '/runs/40/artifacts' in path:
                return json.dumps({'artifacts': [
                    {'id': 8, 'name': 'eee-capsules-40', 'expired': False},
                    {'id': 9, 'name': 'eee-manifest-40', 'expired': False, 'size_in_bytes': len(raw),
                     'digest': digest, 'workflow_run': {'id': 40, 'head_sha': 'c' * 40}}]}).encode()
            self.assertEqual(path, 'repos/example/council/actions/artifacts/9/zip')
            return raw
        with tempfile.TemporaryDirectory() as tmp:
            result = e.restore('example/council', 50, tmp, read=read)
        self.assertEqual(result['artifact_name'], 'eee-manifest-40')
        self.assertEqual(result['skipped'], [])

    def test_no_change_receipt_preserves_exact_manifest_pins_and_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            before = saved_manifest(Path(tmp) / 'before')
            after = saved_manifest(Path(tmp) / 'after', commit='c' * 40, frozen_at='2026-12-15T03:00:00Z')
            original = before.read_bytes()
            result = e.delta_receipt(before, after)
            self.assertEqual(result['state'], 'NO_SOURCE_FILE_CHANGES')
            self.assertTrue(result['manifest_body_equal'])
            self.assertEqual(result['records'], {'n_t1': 1, 'n_t2': 1, 'added': 0, 'removed': 0,
                                                 'changed': 0, 'unchanged': 1})
            self.assertEqual(result['sidecars']['n_t1'], 0)
            self.assertEqual(result['t1']['source_commit'], 'b' * 40)
            self.assertEqual(result['t2']['source_commit'], 'c' * 40)
            self.assertEqual(result['t1']['observed_at'], '2026-12-14T06:17:00Z')
            self.assertEqual(result['t2']['observed_at'], '2026-12-15T03:00:00Z')
            self.assertEqual(result['t1']['manifest_sha256'], hashlib.sha256(original).hexdigest())
            self.assertNotEqual(result['t1']['metadata_sha256'], result['t2']['metadata_sha256'])
            self.assertEqual(before.read_bytes(), original)

    def test_sidecar_only_drift_has_its_own_counts_without_regrading_records(self):
        def row(path, oid):
            return {'path': path, 'oid': oid * 40, 'lfs': False, 'size': 42}
        common = row('data/model/record.json', '1')
        left = [common, row('data/model/record_samples.jsonl', '2'), row('data/model/removed_samples.jsonl', '3')]
        right = [row('data/model/new_samples.jsonl', '4'), common, row('data/model/record_samples.jsonl', '5')]
        with tempfile.TemporaryDirectory() as tmp:
            before = saved_manifest(Path(tmp) / 'before', left)
            after = saved_manifest(Path(tmp) / 'after', right, commit='c' * 40)
            result = e.delta_receipt(before, after)
        self.assertEqual(result['state'], 'SOURCE_FILE_CHANGES')
        self.assertEqual(result['records']['changed'], 0)
        self.assertEqual(result['records']['unchanged'], 1)
        self.assertEqual(result['sidecars'], {'n_t1': 2, 'n_t2': 2, 'added': 1, 'removed': 1,
                                             'changed': 1, 'unchanged': 0})
        self.assertIn('no inference, score recomputation or renewed validity claim', result['scope'])

    def test_record_drift_counts_added_removed_changed_and_unchanged_paths(self):
        def row(name, oid):
            return {'path': 'data/' + name + '.json', 'oid': oid * 40, 'lfs': False, 'size': 42}
        with tempfile.TemporaryDirectory() as tmp:
            before = saved_manifest(Path(tmp) / 'before', [row('changed', '1'), row('removed', '2'), row('same', '3')])
            after = saved_manifest(Path(tmp) / 'after', [row('added', '4'), row('changed', '5'), row('same', '3')])
            result = e.delta_receipt(before, after)
        self.assertEqual(result['records'], {'n_t1': 3, 'n_t2': 3, 'added': 1, 'removed': 1,
                                             'changed': 1, 'unchanged': 1})

    def test_validate_and_delta_cli_reject_invalid_manifest_before_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            before = saved_manifest(Path(tmp) / 'before')
            bad = saved_manifest(Path(tmp) / 'bad', body_sha256='0' * 64)
            receipt = Path(tmp) / 'receipt.json'
            with self.assertRaisesRegex(ValueError, 'body digest'):
                e.validate_manifest_path(bad)
            with self.assertRaisesRegex(ValueError, 'body digest'):
                e.main(['delta', '--before', str(before), '--after', str(bad), '--receipt', str(receipt)])
            self.assertFalse(receipt.exists())

    def test_cli_validates_compares_and_keeps_original_restore_arguments(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            manifest = saved_manifest(Path(tmp) / 'manifest')
            receipt = Path(tmp) / 'delta.json'
            e.main(['validate', '--manifest', str(manifest)])
            e.main(['delta', '--before', str(manifest), '--after', str(manifest), '--receipt', str(receipt)])
            self.assertEqual(json.loads(receipt.read_text())['records']['unchanged'], 1)
            with patch.object(e, 'restore', return_value={'state': 'NO_RETAINED_CHECKPOINT'}) as restore:
                e.main(['--repo', 'example/council', '--current-run', '50', '--out', str(Path(tmp) / 'out'),
                        '--receipt', str(Path(tmp) / 'restore.json')])
                restore.assert_called_once_with('example/council', 50, Path(tmp) / 'out')

    def test_full_pin_comparison_projects_fixed_fields_and_keeps_legacy_oid_semantics(self):
        rows = [{'path': 'data/a.json', 'oid': 'a' * 40, 'size': 42, 'lfs': False,
                 'untrusted_extra': 'not a pin'}]
        with tempfile.TemporaryDirectory() as tmp:
            before = saved_manifest(Path(tmp) / 'before', rows)
            after = saved_manifest(Path(tmp) / 'after', [{**rows[0], 'size': 43}])
            comparison = e.manifest_comparison(before, after)
            self.assertEqual(comparison['before_rows'], {'data/a.json': {'oid': 'a' * 40, 'size': 42, 'lfs': False}})
            self.assertEqual(comparison['after_rows']['data/a.json']['size'], 43)
            self.assertEqual(comparison['delta'], e.delta_receipt(before, after))
            self.assertEqual(comparison['delta']['records']['changed'], 0)
            self.assertEqual(comparison['delta']['state'], 'NO_SOURCE_FILE_CHANGES')
            compressed, metadata = frozen(rows)
            self.assertEqual(e._validated_manifest(compressed, metadata, True)[1], {'data/a.json': 'a' * 40})

    def test_ambiguous_duplicate_json_keys_and_nonfinite_extras_are_refused(self):
        compressed, metadata = frozen()
        duplicate_meta = metadata.replace(b'"n_files": 1', b'"n_files": 1, "n_files": 1')
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            e.validate_manifest(compressed, duplicate_meta)
        original_body = gzip.decompress(compressed)
        for body in (original_body.replace(b'"size": 42', b'"size": 42, "size": 42'),
                     original_body.replace(b'"size": 42', b'"size": 42, "extra": NaN')):
            with self.subTest(body=body):
                meta = {**json.loads(metadata), 'body_sha256': hashlib.sha256(body).hexdigest()}
                with self.assertRaises(ValueError):
                    e.validate_manifest(gzip.compress(body, mtime=0), json.dumps(meta).encode())

    def test_manifest_and_metadata_final_symlinks_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = saved_manifest(Path(tmp) / 'source')
            for filename in ('manifest.jsonl.gz', 'manifest.meta.json'):
                with self.subTest(filename=filename):
                    destination = saved_manifest(Path(tmp) / filename)
                    target = destination.with_name(filename)
                    target.unlink()
                    target.symlink_to(source.with_name(filename))
                    with self.assertRaises(OSError):
                        e.validate_manifest_path(destination)


if __name__ == '__main__':
    unittest.main()
