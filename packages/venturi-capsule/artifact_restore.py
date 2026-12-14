"""Recover retained capsule layouts from completed runs of this repository's publisher."""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tempfile
import zipfile

WORKFLOW = '.github/workflows/capsule-index-daily.yml'
MAX_ZIP = 64_000_000
MAX_EXPANDED = 256_000_000


def api(path):
    result = subprocess.run(['gh', 'api', path], capture_output=True, timeout=120)
    if result.returncode:
        raise ValueError('GitHub artifact read failed')
    if len(result.stdout) > MAX_ZIP:
        raise ValueError('GitHub artifact response exceeds limit')
    return result.stdout


def trusted_run(run, repo, current_run):
    return (type(run.get('id')) is int and run['id'] > 0 and run['id'] != current_run
            and run.get('path') == WORKFLOW and run.get('head_branch') == 'master'
            and run.get('event') in ('schedule', 'workflow_dispatch')
            and run.get('status') == 'completed'
            and (run.get('head_repository') or {}).get('full_name') == repo)


def extract(raw, digest, destination):
    if not re.fullmatch('sha256:[a-f0-9]{64}', digest or '') or hashlib.sha256(raw).hexdigest() != digest[7:]:
        raise ValueError('Retained artifact archive digest mismatch')
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if len(entries) > 5000 or sum(row.file_size for row in entries) > MAX_EXPANDED:
            raise ValueError('Retained artifact expansion exceeds limit')
        names = set()
        for row in entries:
            path = PurePosixPath(row.filename)
            if (not row.filename or path.is_absolute() or '..' in path.parts
                    or '\\' in row.filename or row.filename in names
                    or stat.S_ISLNK(row.external_attr >> 16)):
                raise ValueError('Invalid retained artifact member')
            names.add(row.filename)
        if 'v0.2/index.json' not in names:
            raise ValueError('Retained artifact has no capsule layout')
        archive.extractall(destination)
    return destination / 'v0.2'


def restore(repo, current_run, directory, read=api):
    if not re.fullmatch('[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repo):
        raise ValueError('Invalid repository identity')
    prefix = 'repos/' + repo + '/actions/'
    runs = json.loads(read(prefix + 'workflows/capsule-index-daily.yml/runs?branch=master&per_page=12'))['workflow_runs']
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    restored = []
    for run in runs:
        if not trusted_run(run, repo, current_run):
            continue
        run_id = run['id']
        artifacts = json.loads(read(prefix + f'runs/{run_id}/artifacts'))['artifacts']
        for item in artifacts:
            if (item.get('name') != f'capsule-site-{run_id}' or item.get('expired') is not False
                    or type(item.get('id')) is not int or type(item.get('size_in_bytes')) is not int
                    or not 0 < item['size_in_bytes'] <= MAX_ZIP):
                continue
            raw = read(prefix + f'artifacts/{item["id"]}/zip')
            destination = Path(tempfile.mkdtemp(prefix=f'run-{run_id}-', dir=directory))
            restored.append(extract(raw, item.get('digest'), destination))
            if len(restored) == 3:
                return restored
    return restored


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True)
    parser.add_argument('--current-run', type=int, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    for path in restore(args.repo, args.current_run, args.out):
        print(path.resolve())


if __name__ == '__main__':
    main()
