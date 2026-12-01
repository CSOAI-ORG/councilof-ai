"""Reproduce each v1 digest from the original English manifestation before comparing editions."""
import argparse
import collections
import concurrent.futures
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from legacy_quoted_spans import audit_nested_spans
from frozen_parser import compare, extract
from capture_japan_articles import capture as capture_japan_articles
from capture_oecd_policy import capture as capture_oecd_policy
from capture_canada_sections import capture as capture_canada_sections
from capture_global_spine import capture as capture_global_spine
from normaliser_v1 import NORMALISER_VERSION, corpus_root, provision_hash

ROOT = Path(__file__).resolve().parents[2]
BASE = 'https://publications.europa.eu/resource/'
CDM = '{http://publications.europa.eu/ontology/cdm#}'
RDF = '{http://www.w3.org/1999/02/22-rdf-syntax-ns#}'
# Original English manifestation identifiers, positive controls only. Current edition is discovered via RDF.
ORIGINAL = {
    '32016R0679': '3e485e15-11bd-11e6-ba9a-01aa75ed71a1.0006.03',
    '32022L2464': '59e70288-7ce5-11ed-9887-01aa75ed71a1.0006.02',
    '32022L2555': '9b84d482-85bd-11ed-9887-01aa75ed71a1.0006.03',
    '32022R2554': '0caf473a-85bd-11ed-9887-01aa75ed71a1.0006.03',
    '32024R1689': 'dc8116a1-3fe6-11ef-865a-01aa75ed71a1.0006.03',
    '32024R2847': '21b7d4eb-a6e2-11ef-85f0-01aa75ed71a1.0006.03',
}
MATCH = 'MATCHED_FROZEN_DIGEST_AT_CAPTURE'
DIFF = 'DIFFERS_FROM_FROZEN_DIGEST_AT_CAPTURE'
GAP = 'COMPARABLE_CAPTURE_UNAVAILABLE'


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class CellarRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urllib.parse.urlsplit(newurl)
        if parsed.scheme not in ('http', 'https') or parsed.netloc != 'publications.europa.eu' or not parsed.path.startswith('/resource/'):
            raise ValueError('Unexpected Cellar redirect')
        return super().redirect_request(req, fp, code, msg, headers, parsed._replace(scheme='https').geturl())


def fetch(url, rdf=False, retain=None):
    accept = 'application/rdf+xml' if rdf else 'application/xhtml+xml, text/html;q=0.9'
    req = urllib.request.Request(url, headers={'Accept': accept, 'User-Agent': 'CouncilOfAI-FrozenComparison/1'})
    with urllib.request.build_opener(CellarRedirect()).open(req, timeout=45) as response:
        size = (96 if rdf else 16) * 1024 * 1024
        raw = response.read(size + 1)
        allowed = {'application/rdf+xml', 'application/xml', 'text/xml'} if rdf else {'application/xhtml+xml', 'text/html'}
        if response.status != 200 or not 0 < len(raw) <= size or response.headers.get_content_type() not in allowed:
            raise ValueError('Unexpected representation, size or status')
        meta = {'source_url': response.geturl(), 'source_sha256': digest(raw), 'fetched_at': now()}
        for header, field in [('ETag','etag'), ('Last-Modified','last_modified')]:
            value = response.headers.get(header)
            if value and len(value) <= 512:
                meta[field] = value
    if retain:
        (retain / meta['source_sha256']).write_bytes(raw)
    return raw, meta


def edition(celex, raw, as_of):
    tree = ET.fromstring(raw)
    subject = 'http://publications.europa.eu/resource/celex/' + celex
    records = [r for r in tree if r.get(RDF + 'about') == subject or r.findtext(CDM + 'resource_legal_id_celex') == celex]
    if tree.tag != RDF + 'RDF' or not records:
        raise ValueError('Requested subject is missing from the RDF notice')
    pattern = re.compile(r'(?:consolidation/' + celex[1:] + r'/|celex/0' + celex[1:] + r'-)(\d{8})(?:_\d+)?$')
    dates = set()
    for record in records:
        for field in record.findall(CDM + 'resource_legal_consolidated_by_act_consolidated'):
            url = urllib.parse.unquote(field.get(RDF + 'resource', ''))
            if not url.startswith('http://publications.europa.eu/resource/'):
                raise ValueError('Unexpected consolidation namespace')
            match = pattern.fullmatch(url.split('/resource/', 1)[1])
            if match:
                day = dt.datetime.strptime(match[1], '%Y%m%d').date()
                if day <= as_of:
                    dates.add(day.strftime('%Y%m%d'))
    return '0' + celex[1:] + '-' + max(dates) if dates else celex


def listed_expressions(raw, selected):
    """Return official language expressions attached to the requested consolidated work."""
    tree = ET.fromstring(raw)
    authority = 'http://publications.europa.eu/resource/'
    work_alias = 'consolidation/' + selected[1:].replace('-', '/')
    work_names = {'celex/' + selected, work_alias}
    listed = {}
    for record in tree:
        about = urllib.parse.unquote(record.get(RDF + 'about', ''))
        if about not in {authority + name for name in work_names}:
            continue
        for field in record.findall(CDM + 'work_has_expression'):
            link = field.get(RDF + 'resource', '')
            decoded = urllib.parse.unquote(link)
            stem, separator, language = decoded.rpartition('.')
            if stem in {authority + name for name in work_names} and separator and re.fullmatch(r'[A-Z]{3}', language):
                listed[language] = link.replace('http://', 'https://', 1)
    if tree.tag != RDF + 'RDF' or not listed:
        raise ValueError('Missing language catalogue for the selected consolidated work')
    return listed


def observe(celex, anchors, retain):
    meta = {'jurisdiction': 'EU', 'language': 'ENG'}
    rows = {key: {'frozen_sha256': val, 'capture': None, 'comparison': GAP, 'reason': 'SOURCE_UNAVAILABLE'} for key, val in anchors.items()}
    try:
        raw, meta['notice'] = fetch(BASE + 'celex/' + celex, rdf=True, retain=retain)
        selected = edition(celex, raw, dt.date.fromisoformat(meta['notice']['fetched_at'][:10]))
        meta['selected_version'] = selected
        raw, meta['original'] = fetch(BASE + 'cellar/' + ORIGINAL[celex], retain=retain)
        original_bytes = raw
        original = extract(raw, include_annex=celex == '32024R1689')
        if selected == celex:
            meta['selected'], current = meta['original'], original
        else:
            try:
                raw, meta['selected'] = fetch(BASE + 'celex/' + selected + '.ENG', retain=retain)
            except urllib.error.HTTPError as error:
                if error.code not in (404, 406):
                    raise
                notice, meta['selected_work_notice'] = fetch(BASE + 'celex/' + selected, rdf=True, retain=retain)
                expressions = listed_expressions(notice, selected)
                meta['listed_languages'] = sorted(expressions)
                if 'ENG' not in expressions:
                    reason = 'SELECTED_WORK_HAS_NO_LISTED_ENGLISH_EXPRESSION'
                    meta['state'] = reason
                    for row in rows.values():
                        row['reason'] = reason
                    return celex, meta, rows
                raw, meta['selected'] = fetch(expressions['ENG'], retain=retain)
            current = extract(raw, include_annex=celex == '32024R1689')
        quoted = audit_nested_spans(celex, original_bytes, raw, anchors)
        meta['state'] = 'EDITION_OBSERVED'
        meta['edition_basis'] = 'LATEST_LINKED_DATED_CONSOLIDATION' if selected != celex else 'ORIGINAL_NO_DATED_CONSOLIDATION_LINK_FOUND'
        for key, row in rows.items():
            number = key.split(':')[1]
            chosen, reason = compare(original.get(number, {}), current.get(number, {}), row['frozen_sha256'])
            if reason:
                if key in quoted:
                    row['legacy_quoted_span'] = quoted[key]
                    reason = 'MISNUMBERED_FROZEN_QUOTED_ARTICLE'
                row['reason'] = reason
                continue
            value, bounded, recipe = chosen
            row.pop('reason')
            row.update(bounded_extract=bounded, extraction_recipe=recipe)
            row['capture'] = {**{k: meta['selected'][k] for k in ('source_sha256','source_url','fetched_at')}, 'source_version': selected, 'normaliser_version': NORMALISER_VERSION, 'normalised_sha256': value}
            row['comparison'] = MATCH if row['frozen_sha256'] == value else DIFF
    except (OSError, ValueError, KeyError, ET.ParseError) as error:
        meta.update(state='SOURCE_OR_EXTRACTION_UNAVAILABLE', error=type(error).__name__)
    return celex, meta, rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--retain', type=Path, help='Keep exact authority bytes named by SHA-256')
    args = parser.parse_args()
    if args.retain:
        args.retain.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((ROOT / 'public/interop/frozen-provision-hashes.json').read_bytes())
    anchors = manifest['anchors']
    if len(anchors) != manifest['provisions'] or corpus_root(anchors) != manifest['corpus_root'] or manifest['normaliser_version'] != NORMALISER_VERSION:
        raise ValueError('Frozen manifest integrity failure')
    groups = collections.defaultdict(dict)
    for key, anchor in anchors.items():
        groups[key.split(':')[0]][key] = anchor
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        japan = pool.submit(capture_japan_articles, args.retain)
        policies = pool.submit(capture_oecd_policy, args.retain)
        canada = pool.submit(capture_canada_sections, args.retain)
        work = [pool.submit(observe, instrument, values, args.retain) for instrument, values in sorted(groups.items())]
        results = [future.result() for future in work]
    rows = {key: row for _, _, instrument in results for key, row in instrument.items()}
    report = {'schema': 'csoai.frozen-live-comparison/1', 'corpus_root': manifest['corpus_root'], 'normaliser_version': NORMALISER_VERSION,
              'observed_at': now(), 'documents': {ident: source for ident, source, _ in results}, 'by_provision': rows,
              'counts': dict(collections.Counter(row['comparison'] for row in rows.values())), 'current_law_claim_state': 'REVIEW_REQUIRED',
              'scope': 'Frozen v1 English extraction spans only. The selected linked edition can lag amendments; applicability, complete article text and worldwide coverage require separate evidence.'}
    if len(rows) != manifest['provisions'] or corpus_root({k: r['frozen_sha256'] for k, r in rows.items()}) != manifest['corpus_root']:
        raise ValueError('Output does not reproduce the exact frozen manifest')
    report['policy_catalogues'] = {'oecd_ai': policies.result()}
    report['publisher_collections'] = {'ca_federal': canada.result(), 'jp_egov': japan.result()}
    report['global_spine'] = capture_global_spine(args.retain)
    inventory_raw = (ROOT / 'public/interop/corpus-v3/manifest.json').read_bytes()
    inventory = json.loads(inventory_raw)
    if corpus_root(inventory['anchors']) != inventory['corpus_root']:
        raise ValueError('Global inventory root mismatch')
    report['frozen_v3_inventory'] = {'sha256': digest(inventory_raw), 'counts': inventory['counts'],
                                     'corpus_root': inventory['corpus_root'], 'built_at': inventory['built_at']}
    temp = args.out.with_suffix('.tmp')
    temp.write_text(json.dumps(report, sort_keys=True, ensure_ascii=False, separators=(',', ':')) + '\n')
    temp.replace(args.out)
    print(json.dumps(report['counts'], sort_keys=True))


if __name__ == '__main__':
    main()
