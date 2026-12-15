"""Restore an EEE manifest from a successful main-branch workflow, independently of publication.

Only retained manifests are restored; evaluation payloads are neither extracted nor executed.
The archive digest, manifest body digest, source identity and complete row count must agree.
"""
import argparse
import datetime
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import zipfile

from artifact_restore import api, MAX_ZIP, MAX_EXPANDED

WORKFLOW = '.github/workflows/eee-freeze-fluid.yml'
SOURCE = 'evaleval/EEE_datastore'
MAX_BODY = 128_000_000
MAX_METADATA = 1_000_000


def _json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('EEE manifest JSON has duplicate keys')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError('EEE manifest JSON is nonfinite')))


def trusted_run(run, repo, current_run):
    return (type(run.get('id')) is int and 0 < run['id'] < current_run
            and run.get('path') == WORKFLOW and run.get('head_branch') == 'master'
            and run.get('event') in ('schedule', 'workflow_dispatch')
            and run.get('status') == 'completed' and run.get('conclusion') == 'success'
            and (run.get('head_repository') or {}).get('full_name') == repo)


def _validated_manifest(compressed, metadata, collect_rows=False):
    if len(compressed) > MAX_ZIP or len(metadata) > MAX_METADATA:
        raise ValueError('EEE manifest input exceeds limit')
    meta = _json(metadata)
    if (not isinstance(meta, dict) or meta.get('schema') != 'csoai.hf-freeze/0.1' or meta.get('repo') != SOURCE
            or meta.get('prefix') != 'data/'
            or not isinstance(meta.get('commit'), str)
            or not re.fullmatch('[a-f0-9]{40}', meta['commit'])):
        raise ValueError('EEE checkpoint source identity is invalid')
    observed_at = meta.get('frozen_at')
    if (not isinstance(observed_at, str)
            or not re.fullmatch('[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z', observed_at)):
        raise ValueError('EEE manifest observation time must be canonical UTC')
    try:
        datetime.datetime.strptime(observed_at, '%Y-%m-%dT%H:%M:%SZ')
    except ValueError as exc:
        raise ValueError('EEE manifest observation time is invalid') from exc
    with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as stream:
        body = stream.read(MAX_BODY + 1)
    if len(body) > MAX_BODY:
        raise ValueError('EEE manifest expansion exceeds limit')
    if hashlib.sha256(body).hexdigest() != meta.get('body_sha256'):
        raise ValueError('EEE manifest body digest mismatch')
    previous = ''
    count = 0
    rows = {} if collect_rows else None
    for line in body.splitlines():
        row = _json(line)
        if not isinstance(row, dict):
            raise ValueError('EEE manifest row must be an object')
        path = row.get('path')
        if (not isinstance(path, str) or not path.startswith('data/') or path <= previous
                or any(p in ('', '.', '..') for p in path.split('/'))
                or '\\' in path or any(ord(c) < 32 for c in path)
                or type(row.get('size')) is not int or row['size'] < 0
                or type(row.get('lfs')) is not bool
                or not isinstance(row.get('oid'), str)
                or not re.fullmatch('[a-f0-9]{' + ('64' if row['lfs'] else '40') + '}', row['oid'])):
            raise ValueError('EEE manifest row is invalid, duplicated or unsorted')
        previous = path
        count += 1
        if rows is not None:
            rows[path] = ({key: row[key] for key in ('oid', 'size', 'lfs')}
                          if collect_rows == 'pins' else row['oid'])
    if type(meta.get('n_files')) is not int or count == 0 or count != meta['n_files']:
        raise ValueError('EEE manifest row count mismatch')
    return meta, rows


def validate_manifest(compressed, metadata):
    """Validate supplied bytes without fetching, copying or executing source records."""
    return _validated_manifest(compressed, metadata)[0]


def manifest_pins(compressed, metadata, meta):
    return {'source_repo': meta['repo'], 'source_commit': meta['commit'], 'n_files': meta['n_files'],
            'observed_at': meta['frozen_at'],
            'manifest_body_sha256': meta['body_sha256'], 'manifest_sha256': hashlib.sha256(compressed).hexdigest(),
            'metadata_sha256': hashlib.sha256(metadata).hexdigest()}


def _read_regular(path, limit):
    """Bound local reads and refuse non-regular inputs and final-path symlinks.

    This is not a claim of parent-directory isolation or source authentication.
    """
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
            raise ValueError('EEE manifest input must be a bounded regular file')
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError('EEE manifest input exceeds limit')
    return raw


def _read_manifest(path, collect_rows=False):
    path = Path(path)
    metadata_path = path.with_name('manifest.meta.json')
    compressed = _read_regular(path, MAX_ZIP)
    metadata = _read_regular(metadata_path, MAX_METADATA)
    meta, rows = _validated_manifest(compressed, metadata, collect_rows)
    return manifest_pins(compressed, metadata, meta), rows


def validate_manifest_path(path):
    """Validate a local manifest plus sibling metadata, including a published fallback."""
    pins, _ = _read_manifest(path)
    return {'state': 'VALIDATED', **pins}


def _delta_from_rows(t1, t2, left, right):
    def counts(select):
        a = {path for path in left if select(path)}
        b = {path for path in right if select(path)}
        changed = sum(left[path]['oid'] != right[path]['oid'] for path in a & b)
        return {'n_t1': len(a), 'n_t2': len(b), 'added': len(b - a), 'removed': len(a - b),
                'changed': changed, 'unchanged': len(a & b) - changed}

    all_files = counts(lambda _: True)
    changed = sum(all_files[name] for name in ('added', 'removed', 'changed'))
    return {'state': 'SOURCE_FILE_CHANGES' if changed else 'NO_SOURCE_FILE_CHANGES',
            'scope': 'Content-ID drift by exact source path only; no inference, score recomputation or renewed validity claim',
            't1': t1, 't2': t2,
            'manifest_body_equal': t1['manifest_body_sha256'] == t2['manifest_body_sha256'],
            'records': counts(lambda path: path.endswith('.json')),
            'sidecars': counts(lambda path: path.endswith('_samples.jsonl')),
            'all_files': all_files}


def manifest_comparison(before, after):
    """Load each manifest/metadata pair once and return validated rows plus legacy delta.

    Full pin rows are local-only inputs to narrower consumers. The delta keeps its
    original content-ID-only meaning and fields. Consumers must separately assess
    time order and whether an immutable revision is contradicted by another tree.
    """
    t1, left = _read_manifest(before, collect_rows='pins')
    t2, right = _read_manifest(after, collect_rows='pins')
    return {'delta': _delta_from_rows(t1, t2, left, right),
            'before_rows': left, 'after_rows': right}


def delta_receipt(before, after):
    """Retain source-file content-ID drift without fetching or regrading source records."""
    return manifest_comparison(before, after)['delta']


def extract_manifest(raw, digest, destination):
    if (len(raw) > MAX_ZIP or not re.fullmatch('sha256:[a-f0-9]{64}', digest or '')
            or hashlib.sha256(raw).hexdigest() != digest[7:]):
        raise ValueError('EEE checkpoint archive digest mismatch')
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if len(entries) > 5000 or sum(e.file_size for e in entries) > MAX_EXPANDED:
            raise ValueError('EEE checkpoint archive expansion exceeds limit')
        names = set()
        for entry in entries:
            path = PurePosixPath(entry.filename)
            if (not entry.filename or path.is_absolute() or '..' in path.parts
                    or '\\' in entry.filename or entry.filename in names
                    or stat.S_ISLNK(entry.external_attr >> 16)):
                raise ValueError('Invalid EEE checkpoint archive member')
            names.add(entry.filename)
        layouts = [prefix for prefix in ('', 'today/')
                   if prefix + 'manifest.jsonl.gz' in names and prefix + 'manifest.meta.json' in names]
        if len(layouts) != 1:
            raise ValueError('EEE checkpoint must contain exactly one complete manifest')
        prefix = layouts[0]
        compressed = archive.read(prefix + 'manifest.jsonl.gz')
        metadata = archive.read(prefix + 'manifest.meta.json')
    meta = validate_manifest(compressed, metadata)
    destination = Path(destination)
    if destination.exists() and any(destination.iterdir()):
        raise ValueError('EEE checkpoint destination must be empty')
    destination.mkdir(parents=True, exist_ok=True)
    (destination / 'manifest.jsonl.gz').write_bytes(compressed)
    (destination / 'manifest.meta.json').write_bytes(metadata)
    return {**manifest_pins(compressed, metadata, meta), 'archive_digest': digest}


def restore(repo, current_run, destination, read=api):
    if not re.fullmatch('[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repo) or current_run <= 0:
        raise ValueError('Invalid GitHub workflow identity')
    prefix = 'repos/' + repo + '/actions/'
    runs = json.loads(read(prefix + 'workflows/eee-freeze-fluid.yml/runs?branch=master&per_page=30'))['workflow_runs']
    skipped = []
    for run in runs:
        if not trusted_run(run, repo, current_run):
            continue
        run_id = run['id']
        artifacts = json.loads(read(prefix + f'runs/{run_id}/artifacts?per_page=100'))['artifacts']
        # New small checkpoints first; legacy successful runs already retained the same manifest in their batch ZIP.
        for name in (f'eee-manifest-{run_id}', f'eee-capsules-{run_id}'):
            candidates = [a for a in artifacts if a.get('name') == name and a.get('expired') is False]
            if len(candidates) > 1:
                raise ValueError('Ambiguous EEE checkpoint artifact')
            if not candidates:
                continue
            # Legacy artifacts were also uploaded by unsigned manual dry runs. Run
            # metadata does not expose those inputs, so do not advance the checkpoint
            # from any manual legacy archive. Dedicated checkpoints are uploaded only
            # by successful non-dry runs of the trusted main-branch workflow.
            if name == f'eee-capsules-{run_id}' and run['event'] != 'schedule':
                skipped.append({'workflow_run_id': run_id, 'artifact_name': name,
                                'reason': 'LEGACY_MANUAL_RUN_DRY_STATE_UNKNOWN'})
                continue
            artifact = candidates[0]
            if (type(artifact.get('id')) is not int or artifact['id'] <= 0
                    or type(artifact.get('size_in_bytes')) is not int
                    or not 0 < artifact['size_in_bytes'] <= MAX_ZIP
                    or (artifact.get('workflow_run') or {}).get('id') != run_id
                    or artifact['workflow_run'].get('head_sha') != run.get('head_sha')):
                raise ValueError('EEE checkpoint artifact provenance is invalid')
            raw = read(prefix + f'artifacts/{artifact["id"]}/zip')
            if len(raw) != artifact['size_in_bytes']:
                raise ValueError('EEE checkpoint archive size mismatch')
            result = extract_manifest(raw, artifact.get('digest'), destination)
            return {'state': 'RESTORED', 'workflow_run_id': run_id, 'head_sha': run['head_sha'],
                    'artifact_id': artifact['id'], 'artifact_name': name, 'skipped': skipped, **result}
    return {'state': 'NO_RETAINED_CHECKPOINT', 'skipped': skipped,
            'reason': 'No successful eligible run with an unexpired manifest in the last 30 workflow runs'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    commands = parser.add_subparsers(dest='command', required=True)
    restore_parser = commands.add_parser('restore')
    restore_parser.add_argument('--repo', required=True)
    restore_parser.add_argument('--current-run', required=True, type=int)
    restore_parser.add_argument('--out', required=True, type=Path)
    restore_parser.add_argument('--receipt', required=True, type=Path)
    validate_parser = commands.add_parser('validate')
    validate_parser.add_argument('--manifest', required=True, type=Path)
    validate_parser.add_argument('--receipt', type=Path)
    delta_parser = commands.add_parser('delta')
    delta_parser.add_argument('--before', required=True, type=Path)
    delta_parser.add_argument('--after', required=True, type=Path)
    delta_parser.add_argument('--receipt', required=True, type=Path)
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0].startswith('--') and argv[0] != '--help':
        argv.insert(0, 'restore')  # Preserve the original workflow invocation.
    args = parser.parse_args(argv)
    if args.command == 'restore':
        result = restore(args.repo, args.current_run, args.out)
    elif args.command == 'validate':
        result = validate_manifest_path(args.manifest)
    else:
        result = delta_receipt(args.before, args.after)
    if args.receipt is not None:
        args.receipt.parent.mkdir(parents=True, exist_ok=True)
        args.receipt.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
