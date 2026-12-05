"""Verify the published Canadian article index and its relationship to Justice Canada's current revision."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
from capture_global_spine import read

COUNCIL = 'CSOAI-ORG/corpus-watch'
PUBLISHER = 'justicecanada/laws-lois-xml'
BASE = 'https://api.github.com/repos/'
SOURCE_REF = 'refs/heads/main'
DATA_REF = 'refs/heads/publisher-data/canada-federal'
FILES = ('documents.jsonl.gz', 'eng.jsonl.gz', 'fra.jsonl.gz', 'differences.jsonl.gz')
CLASSES = {'UNCHANGED','NEW_IN_PUBLISHER_SNAPSHOT','XML_OR_LABEL_CHANGED','TEXT_CHANGED'}


def git_head(repo, ref):
    data = json.loads(read(BASE + repo + '/git/ref/' + ref.removeprefix('refs/'), 64000))
    sha = data['object']['sha']
    if data['ref'] != ref or data['object']['type'] != 'commit' or not re.fullmatch('[a-f0-9]{40}', sha):
        raise ValueError('Unexpected publisher reference')
    return sha


def records(data):
    total = 0
    with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
        for line in stream:
            total += len(line)
            if total > 120_000_000 or len(line) > 250000:
                raise ValueError('Unexpected Canadian index expansion')
            yield json.loads(line)


def summarize(artifacts, manifest):
    documents = {}
    for path, blob, sha, source_date, count in records(artifacts['documents.jsonl.gz']):
        if (not re.fullmatch(r'(eng/(acts|regulations)|fra/(lois|reglements))/[^/]+\.xml', path)
                or path in documents or not re.fullmatch('[a-f0-9]{40}', blob) or not re.fullmatch('[a-f0-9]{64}', sha)
                or type(count) is not int or count < 0):
            raise ValueError('Invalid Canadian instrument')
        documents[path] = count
    if {'files': len(documents), 'without_section_elements': sum(v == 0 for v in documents.values())} != manifest['document_counts']:
        raise ValueError('Canadian instrument totals disagree')
    by_file, by_lang, classes = Counter(), Counter(), Counter()
    changed = set()
    for lang in ('eng','fra'):
        seen = set()
        for path, key, label, text, xml, kind in records(artifacts[lang + '.jsonl.gz']):
            if (path not in documents or not path.startswith(lang+'/') or (path,key) in seen or kind not in CLASSES
                    or not re.fullmatch('[a-f0-9]{64}', text) or not re.fullmatch('[a-f0-9]{64}', xml)):
                raise ValueError('Invalid Canadian section')
            seen.add((path,key)); by_file[path] += 1; by_lang[lang] += 1; classes[kind] += 1
            if kind != 'UNCHANGED':
                changed.add((path,key,kind))
    if any(by_file[path] != n for path,n in documents.items()) or by_lang != manifest['section_rows_by_language']:
        raise ValueError('Canadian section totals disagree')
    deleted = set()
    for path,key,kind,before,after in records(artifacts['differences.jsonl.gz']):
        if kind == 'ABSENT_FROM_PUBLISHER_SNAPSHOT' and after is None and before and (path,key) not in deleted:
            deleted.add((path,key)); classes[kind] += 1
        elif (path,key,kind) in changed and after:
            changed.remove((path,key,kind))
        else:
            raise ValueError('Unlinked Canadian change')
    if changed or classes != manifest['comparison_counts']:
        raise ValueError('Canadian comparison ledger disagrees with indexed rows')


def capture(retain=None):
    try:
        head = git_head(COUNCIL, DATA_REF)
        prefix = f'https://raw.githubusercontent.com/{COUNCIL}/{head}/'
        raw = read(prefix+'manifest.json', 64000)
        m = json.loads(raw)
        if (m['schema']!='csoai.ca-federal-sections/1' or m['repository']!=PUBLISHER or set(m['files'])!=set(FILES)
                or not all(re.fullmatch('[a-f0-9]{40}',m[k]) for k in ('frozen_publisher_commit','observed_publisher_commit'))):
            raise ValueError('Unrecognised Canadian measurement')
        def artifact(name):
            meta=m['files'][name]
            if not re.fullmatch('[a-f0-9]{64}',meta['sha256']) or type(meta['bytes']) is not int or not 0<meta['bytes']<=64_000_000:
                raise ValueError('Unexpected Canadian artifact bounds')
            data = read(prefix+name, meta['bytes'])
            if len(data)!=meta['bytes'] or hashlib.sha256(data).hexdigest()!=meta['sha256']:
                raise ValueError('Canadian artifact digest mismatch')
            return data
        with ThreadPoolExecutor(max_workers=3) as pool:
            artifacts = dict(zip(FILES, pool.map(artifact, FILES)))
        summarize(artifacts,m)
        official = git_head(PUBLISHER, SOURCE_REF)
        observed_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        if retain:
            retain=Path(retain); retain.mkdir(parents=True,exist_ok=True)
            for data in [raw,*artifacts.values()]:
                (retain/hashlib.sha256(data).hexdigest()).write_bytes(data)
        return {'state': 'VERIFIED_CURRENT_PUBLISHER_REVISION' if official==m['observed_publisher_commit'] else 'INDEX_BEHIND_PUBLISHER',
                'publisher_head_checked_at': observed_at,'official_head':official,'indexed_commit':m['observed_publisher_commit'],
                'frozen_commit':m['frozen_publisher_commit'],'manifest_url':prefix+'manifest.json','manifest_sha256':hashlib.sha256(raw).hexdigest(),
                'document_counts':m['document_counts'],'section_rows_by_language':m['section_rows_by_language'],
                'comparison_counts':m['comparison_counts'],'applicability':'UNASSESSED'}
    except (OSError,ValueError,KeyError,TypeError,EOFError) as exc:
        return {'state':'UNAVAILABLE','reason':type(exc).__name__,'applicability':'UNASSESSED'}
