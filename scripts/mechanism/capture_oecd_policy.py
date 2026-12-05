"""Verify the dated OECD policy catalogue against the frozen identifier index."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import gzip
import hashlib
import json
import re

from capture_canada_sections import git_head
from capture_global_spine import read

REPO = 'CSOAI-ORG/corpus-watch'
BRANCH = 'refs/heads/publisher-data/oecd-ai-policies'
BASELINE_SHA = 'd75a41c4793ddfb947d7dac1f8ab99777dbcc894e2f095a7c37d729db51c1de2'
RAW = f'https://raw.githubusercontent.com/{REPO}/'
BASELINE = RAW + '46947c2fdc21fd1f11fad3eb4aed6285884fde2b/reports/oecd-ai-policy-2026-11-30.json.gz'
API = 'https://api.oecd.ai/policy-initiatives/public'
PROBE = API + '?page=1&perPage=1&orderBy=id'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unpack(raw, expected):
    from io import BytesIO
    with gzip.GzipFile(fileobj=BytesIO(raw)) as stream:
        data = stream.read(16_000_001)
    if len(data) > 16_000_000 or sha(data) != expected:
        raise ValueError('OECD decoded artifact digest mismatch')
    return json.loads(data)


def compare(before, after):
    result, changes = Counter(), []
    for key in sorted(set(before) | set(after)):
        if not key.isdecimal():
            raise ValueError('Unexpected policy identifier')
        prior, new = before.get(key), after.get(key)
        for record in [v for v in (prior, new) if v is not None]:
            if (not isinstance(record, list) or len(record) != 2
                    or not re.fullmatch(r'https://oecd\.ai/en/dashboards/policy-initiatives(?:/[^/?#]+)?', record[0])
                    or not re.fullmatch('[0-9a-f]{64}', record[1])):
                raise ValueError('Malformed policy index entry')
        state = 'ADDED' if prior is None else 'ABSENT' if new is None else 'UNCHANGED' if prior == new else 'REVISED'
        result[state] += 1
        if state != 'UNCHANGED':
            changes.append([key, state, prior, new])
    return result, changes


def capture(retain=None):
    try:
        head = git_head(REPO, BRANCH)
        prefix = RAW + head + '/'
        raw = read(prefix + 'manifest.json', 100_000)
        m = json.loads(raw)
        if (m['schema'] != 'csoai.oecd-policy-comparison/1' or m['source'] != API or m['baseline_sha256'] != BASELINE_SHA
                or m['legal_applicability'] != 'UNASSESSED' or set(m['files']) != {'index.json.gz','differences.json.gz'}):
            raise ValueError('Invalid OECD comparison manifest')
        def load_file(name):
            meta = m['files'][name]
            if type(meta['bytes']) is not int or not 0 < meta['bytes'] <= 4_000_000:
                raise ValueError('Invalid policy index size')
            buf = read(prefix + name, meta['bytes'])
            if len(buf) != meta['bytes'] or sha(buf) != meta['sha256']:
                raise ValueError('Policy index byte mismatch')
            return buf,unpack(buf, meta['decompressed_sha256'])
        with ThreadPoolExecutor(max_workers=3) as pool:
            frozen = pool.submit(read, BASELINE, 4_000_000)
            latest = pool.submit(load_file, 'index.json.gz')
            delta = pool.submit(load_file, 'differences.json.gz')
            frozen_raw, (index_raw, current), (delta_raw, changes) = frozen.result(), latest.result(), delta.result()
        counts, expected = compare(unpack(frozen_raw, BASELINE_SHA), current)
        if (expected != changes or counts != m['comparison_counts'] or len(current) != m['entries'] or
                m['current_sha256'] != m['files']['index.json.gz']['decompressed_sha256'] or
                sum(m['binding_labels_as_published'].values()) != len(current)):
            raise ValueError('Policy changes do not replay')
        if retain:
            from pathlib import Path
            directory = Path(retain)
            directory.mkdir(parents=True,exist_ok=True)
            for data in (raw, index_raw, delta_raw, frozen_raw):
                (directory/sha(data)).write_bytes(data)
        try:
            page = json.loads(read(PROBE, 250_000))
            live = page['total']
            if page['currentPage'] != 1 or page['perPage'] != 1 or type(live) is not int or live < 1:
                raise ValueError('Invalid policy count probe')
        except (OSError,ValueError,KeyError,TypeError):
            live = None
        return {'state':'INDEX_REPLAY_VERIFIED', 'kind':'POLICY_INITIATIVE_METADATA',
                'checked_at':datetime.now(timezone.utc).isoformat(timespec="seconds"), 'publisher_index_observed_at':m['observed_at'],
                'manifest_url':prefix+'manifest.json', 'manifest_sha256':sha(raw), 'baseline_sha256':BASELINE_SHA,
                'index_sha256':m['current_sha256'], 'entries':len(current), 'comparison_counts':dict(counts),
                'country_or_territory_codes':len(set(m['country_codes'])), 'organisation_codes':len(set(m['organisation_codes'])),
                'official_count_at_check':live, 'applicability':'UNASSESSED'}
    except (OSError,ValueError,KeyError,TypeError,EOFError) as exc:
        return {'state':'UNAVAILABLE', 'reason':type(exc).__name__, 'applicability':'UNASSESSED'}
