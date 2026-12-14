"""Pin and independently count the Council corpus-watch provision snapshot at one immutable revision."""
import collections
import hashlib
import json
import os
from pathlib import Path
import re
import urllib.request
from urllib.parse import urlsplit


class NoCredentialRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError('Authenticated GitHub API redirects are not followed')


def read(url, limit, *, allow_empty=False):
    headers = {'User-Agent': 'CouncilOfAI-SpineReadback/1'}
    target = urlsplit(url)
    token = os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN')
    # Ref reads share the runner's normal GitHub allowance. Never send that
    # credential to source publishers, raw files, or a redirected destination.
    authenticated = token and target.scheme == 'https' and target.netloc == 'api.github.com'
    if authenticated:
        headers['Authorization'] = 'Bearer ' + token
    opener = urllib.request.build_opener(NoCredentialRedirect()).open if authenticated else urllib.request.urlopen
    with opener(urllib.request.Request(url, headers=headers), timeout=45) as response:
        raw = response.read(limit + 1)
        if response.status != 200 or len(raw) > limit or (not raw and not allow_empty):
            raise ValueError('Unexpected response size or status')
        return raw


def summarize(commit, report_bytes, rows_bytes):
    if not re.fullmatch('[0-9a-f]{40}', commit):
        raise ValueError('Expected immutable upstream commit')
    report = json.loads(report_bytes)
    sha = hashlib.sha256(rows_bytes).hexdigest()
    if sha != report['files_sha256']['provision_state.jsonl'] or report['root_v1_matches_frozen'] is not True:
        raise ValueError('Upstream provision snapshot digest or frozen root check failed')
    rows = [json.loads(line) for line in rows_bytes.splitlines()]
    counts = collections.Counter(row['current_law_class'] for row in rows)
    if (counts != report['counts']['current_law_class'] or len(rows) != report['counts']['provisions']
            or len({r['provision_id'] for r in rows}) != len(rows) or not rows):
        raise ValueError('Upstream counts or provision identifiers disagree')
    url = f'https://raw.githubusercontent.com/CSOAI-ORG/corpus-watch/{commit}/data/spine/'
    return {'state': 'UPSTREAM_OBSERVATION_VERIFIED', 'ref_at_capture': 'spine/daily', 'commit': commit,
            'generated_at': report['generated_at'], 'report_url': url + 'report.json',
            'report_sha256': hashlib.sha256(report_bytes).hexdigest(), 'rows_url': url + 'provision_state.jsonl',
            'rows_sha256': sha, 'provisions': len(rows), 'instrument_ids': len({r['instrument_id'] for r in rows}),
            'jurisdiction_codes': len({r['jurisdiction'] for r in rows}),
            'by_jurisdiction': dict(collections.Counter(r['jurisdiction'] for r in rows)), 'upstream_classes': dict(counts),
            'authority': 'REVIEW_BRANCH_DATA', 'worldwide_completeness': 'UNKNOWN'}


def capture(retain=None):
    try:
        ref = json.loads(read('https://api.github.com/repos/CSOAI-ORG/corpus-watch/git/ref/heads/spine/daily', 256_000))
        commit = ref['object']['sha']
        if ref['ref'] != 'refs/heads/spine/daily' or not re.fullmatch('[0-9a-f]{40}', commit):
            raise ValueError('Unrecognised upstream ref')
        root = f'https://raw.githubusercontent.com/CSOAI-ORG/corpus-watch/{commit}/data/spine/'
        report_bytes = read(root + 'report.json', 8_000_000)
        rows_bytes = read(root + 'provision_state.jsonl', 64_000_000)
        result = summarize(commit, report_bytes, rows_bytes)
        if retain is not None:
            retain = Path(retain)
            retain.mkdir(parents=True, exist_ok=True)
            (retain / result['report_sha256']).write_bytes(report_bytes)
            (retain / result['rows_sha256']).write_bytes(rows_bytes)
            report = json.loads(report_bytes)
            for filename, flag in (('stale_drafts.jsonl', 'stale_draft_state'),
                                   ('discovery_candidates.jsonl', 'catalogue_capture_state')):
                expected = report['files_sha256'].get(filename)
                if expected is None:
                    continue
                try:
                    raw = read(root + filename, 64_000_000, allow_empty=True)
                    if hashlib.sha256(raw).hexdigest() != expected:
                        raise ValueError('Optional spine input digest disagrees')
                    (retain / expected).write_bytes(raw)
                except (OSError, ValueError):
                    result[flag] = 'UNAVAILABLE'
        return result
    except (OSError, KeyError, ValueError) as e:
        return {'state': 'UPSTREAM_UNAVAILABLE', 'error': type(e).__name__, 'worldwide_completeness': 'UNKNOWN'}