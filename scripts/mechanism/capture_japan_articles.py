"""Check the entire current e-Gov XML archive against the Council's published article index."""
from datetime import datetime, timezone
from hashlib import sha256
import json
import re
from urllib.request import Request, urlopen
from concurrent.futures import ThreadPoolExecutor
from capture_canada_sections import git_head
from capture_global_spine import read

REPO = 'CSOAI-ORG/corpus-watch'
REF = 'refs/heads/publisher-data/japan-egov'
OFFICIAL = 'https://laws.e-gov.go.jp/bulkdownload?file_section=1&only_xml_flag=true'
WINDOW = 'https://laws.e-gov.go.jp/bulkdownload/'
METHOD = 'f20d4bdca08d019fb657d245228acaccca4298be404e9854cd603c36daf09141'

def current_archive():
    total = 0
    hashed = sha256()
    with urlopen(Request(OFFICIAL,headers={'User-Agent':'CSOAI-Regulatory-Evidence/1'}), timeout=45) as response:
        if response.url != OFFICIAL or response.status != 200:
            raise ValueError('Unrecognized e-Gov archive origin')
        for chunk in iter(lambda: response.read(1024*1024), b''):
            total += len(chunk)
            if total > 450_000_000:
                raise ValueError('Unexpected archive size')
            hashed.update(chunk)
    if not total:
        raise ValueError('Empty official distribution')
    return total, hashed.hexdigest()

def capture(retain=None):
    try:
        commit = git_head(REPO,REF)
        url = f'https://raw.githubusercontent.com/{REPO}/{commit}/manifest.json'
        raw = read(url, 40_000)
        m = json.loads(raw)
        counts = m['counts']
        if (m['source_url'] != OFFICIAL or m['schema'] != 'csoai.egov-jp-article-index/1' or m['legal_effect'] != 'UNASSESSED'
                or m['method_sha256'] != METHOD or not re.fullmatch('[a-f0-9]{64}', m['archive_sha256'])
                or any(type(v) is not int or v < 0 for v in [m['laws_in_distribution'],m['archive_bytes'],*counts.values(),*m['comparison_counts'].values()])
                or not 0 < m['laws_in_distribution'] <= counts['editions'] or not 0 < counts['article_elements']
                or counts['future_flag_editions'] > counts['editions'] or counts['without_article_elements'] > counts['editions']
                or not re.fullmatch('[a-f0-9]{64}',m['files']['articles.jsonl.gz']['sha256'])):
            raise ValueError('Invalid Japanese article observation')
        with ThreadPoolExecutor(max_workers=2) as pool:
            archive = pool.submit(current_archive)
            page = read(WINDOW, 1_000_000)
            dates = re.findall(rb'file_section=3(?:&amp;|&)update_date=(\d{8})(?:&amp;|&)only_xml_flag=true',page)
            if not dates:
                raise ValueError('No official dated XML package')
            size, digest = archive.result()
        if retain:
            retain.mkdir(parents=True,exist_ok=True)
            for data in (raw,page):
                (retain/sha256(data).hexdigest()).write_bytes(data)
        same = size == m['archive_bytes'] and digest == m['archive_sha256']
        return {'state':'OFFICIAL_ARCHIVE_SHA256_MATCH' if same else 'ARCHIVE_CHANGED_REINDEX_REQUIRED',
                'manifest_sha256':sha256(raw).hexdigest(),'manifest_url':url,'indexed_archive_sha256':m['archive_sha256'],
                'official_archive_sha256':digest,'official_archive_bytes':size,'article_index_sha256':m['files']['articles.jsonl.gz']['sha256'],
                'checked_at':datetime.now(timezone.utc).isoformat(timespec='seconds'),'latest_package_date':max(dates).decode(),
                'laws':m['laws_in_distribution'],'editions':counts['editions'],'article_edition_rows':counts['article_elements'],
                'future_flag_editions':counts['future_flag_editions'],'without_article_elements':counts['without_article_elements'],
                'edition_pair_comparisons':m['comparison_counts'],'applicability':'UNASSESSED'}
    except (OSError,ValueError,KeyError,TypeError,EOFError) as exc:
        return {'state':'UNAVAILABLE','reason':type(exc).__name__,'applicability':'UNASSESSED'}
