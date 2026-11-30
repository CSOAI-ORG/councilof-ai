"""Replay the all-provision screen underlying a new measurement record."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
import regulatory_context as rc

REPORT = Path(__file__).resolve().parents[2] / 'public/mechanism/frozen-live-comparison.json'
PROFILE = 'csoai.measurement-regulatory-screen/1'
MATCH = 'MATCHED_FROZEN_DIGEST_AT_CAPTURE'
DIFF = 'DIFFERS_FROM_FROZEN_DIGEST_AT_CAPTURE'
GAP = 'COMPARABLE_CAPTURE_UNAVAILABLE'
FROZEN_ROOT = '37e2e10d53feaa9e12097f45113e1234510be0ca471e1a0848f5805db3e367c7'


def canonical(report):
    return (json.dumps(report, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n').encode()


def read_report():
    if not REPORT.is_file():
        return None
    raw = REPORT.read_bytes()
    report = json.loads(raw)
    if canonical(report) != raw:
        raise ValueError('Expected canonical regulatory report bytes')
    return report


def validate_publisher_collections(collections, observed):
    if not isinstance(collections, dict) or set(collections) != {'ca_federal'}:
        raise ValueError('Unknown publisher collection')
    ca = collections['ca_federal']
    if ca.get('applicability') != 'UNASSESSED':
        raise ValueError('Unexpected Canadian legal claim')
    if ca.get('state') == 'UNAVAILABLE':
        if set(ca) != {'state', 'reason', 'applicability'} or not isinstance(ca['reason'], str):
            raise ValueError('Invalid unavailable publisher receipt')
        return
    if (any(not re.fullmatch('[a-f0-9]{40}', ca[k]) for k in ('official_head', 'indexed_commit', 'frozen_commit'))
            or not re.fullmatch(r'https://raw\.githubusercontent\.com/CSOAI-ORG/corpus-watch/[a-f0-9]{40}/manifest\.json', ca['manifest_url'])
            or not rc.HEX.fullmatch(ca['manifest_sha256'])
            or rc.utc_time(ca['publisher_head_checked_at']) > observed
            or ca['state'] != ('VERIFIED_CURRENT_PUBLISHER_REVISION' if ca['official_head'] == ca['indexed_commit'] else 'INDEX_BEHIND_PUBLISHER')):
        raise ValueError('Invalid Canadian publisher reference')
    classes = ca['comparison_counts']
    languages = ca['section_rows_by_language']
    documents = ca['document_counts']
    current = {'UNCHANGED', 'TEXT_CHANGED', 'XML_OR_LABEL_CHANGED', 'NEW_IN_PUBLISHER_SNAPSHOT'}
    if (set(languages) != {'eng', 'fra'} or set(documents) != {'files', 'without_section_elements'}
            or set(classes) - current - {'ABSENT_FROM_PUBLISHER_SNAPSHOT'}
            or any(type(n) is not int or n < 0 for group in (languages, documents, classes) for n in group.values())
            or sum(languages.values()) != sum(classes.get(k, 0) for k in current)
            or documents['without_section_elements'] > documents['files']):
        raise ValueError('Canadian publisher counts disagree')


def screen(report, measured_at):
    result = {'schema': PROFILE, 'claim_state': 'REVIEW_REQUIRED', 'worldwide_coverage': 'UNESTABLISHED',
              'batch_screened_at': measured_at, 'target_age_seconds': 60}
    if report is None:
        return {**result, 'state': 'SNAPSHOT_UNAVAILABLE', 'report_sha256': None}
    if report.get('schema') != 'csoai.frozen-live-comparison/1' or report['current_law_claim_state'] != 'REVIEW_REQUIRED':
        raise ValueError('Unexpected frozen comparison report')
    now = rc.utc_time(measured_at)
    observed = rc.utc_time(report['observed_at'])
    if observed > now:
        raise ValueError('Regulatory report postdates the measurement')
    rows, counts, fresh = report['by_provision'], Counter(), 0
    anchors = hashlib.sha256()
    for key, row in sorted(rows.items()):
        ident = key.split(':')[0]
        expected = row['frozen_sha256']
        if not re.fullmatch(r'3\d{4}[RL]\d{4}:-?\d+', key) or not rc.HEX.fullmatch(expected):
            raise ValueError('Invalid frozen entry')
        anchors.update((key + expected).encode())
        capture = row['capture']
        state = GAP
        if capture is not None:
            selected = report['documents'][ident]
            url = urlsplit(capture['source_url'])
            if (set(capture) != rc.CAPTURE_KEYS or url.scheme != 'https' or url.netloc != 'publications.europa.eu'
                    or not url.path.startswith('/resource/cellar/') or capture['normaliser_version'] != '1.0.0'
                    or not rc.HEX.fullmatch(capture['source_sha256']) or not rc.HEX.fullmatch(capture['normalised_sha256'])
                    or capture['source_version'] != selected['selected_version'] or selected['state'] != 'EDITION_OBSERVED'
                    or not re.fullmatch(r'(?:' + ident + '|0' + ident[1:] + r'-\d{8})', capture['source_version'])
                    or any(capture[k] != selected['selected'][k] for k in ('source_sha256','source_url','fetched_at'))):
                raise ValueError('Invalid regulatory source binding')
            captured = rc.utc_time(capture['fetched_at'])
            if captured > observed:
                raise ValueError('Source claims a future capture')
            fresh += (now - captured).total_seconds() <= result['target_age_seconds']
            state = MATCH if capture['normalised_sha256'] == expected else DIFF
        if state != row['comparison']:
            raise ValueError('Relabelled regulatory comparison')
        counts[state] += 1
    if (len(rows) != 417 or anchors.hexdigest() != FROZEN_ROOT or report['corpus_root'] != FROZEN_ROOT
            or counts != report['counts'] or report['normaliser_version'] != '1.0.0'):
        raise ValueError('Regulatory denominator or totals differ from the v1 freeze')
    spine = report['global_spine']
    if spine.get('worldwide_completeness') != 'UNKNOWN' or spine.get('state') not in ('UPSTREAM_OBSERVATION_VERIFIED', 'UPSTREAM_UNAVAILABLE'):
        raise ValueError('Unexpected upstream legal coverage claim')
    if spine['state'] == 'UPSTREAM_OBSERVATION_VERIFIED':
        commit = spine['commit']
        prefix = f'https://raw.githubusercontent.com/CSOAI-ORG/corpus-watch/{commit}/data/spine/'
        if (not re.fullmatch('[0-9a-f]{40}', commit) or spine['authority'] != 'REVIEW_BRANCH_DATA'
                or not rc.HEX.fullmatch(spine['rows_sha256']) or not rc.HEX.fullmatch(spine['report_sha256'])
                or spine['rows_url'] != prefix + 'provision_state.jsonl' or spine['report_url'] != prefix + 'report.json'
                or any(type(n) is not int or n < 0 for n in spine['upstream_classes'].values())
                or sum(spine['upstream_classes'].values()) != spine['provisions'] or rc.utc_time(spine['generated_at']) > now):
            raise ValueError('Invalid upstream regulatory snapshot reference')
    if 'publisher_collections' in report:
        validate_publisher_collections(report['publisher_collections'], observed)
    return {**result, 'state': 'FROZEN_V1_SCREENED', 'frozen_rows_accounted': len(rows),
            'observed_within_target': fresh, 'counts': dict(counts), 'report_sha256': hashlib.sha256(canonical(report)).hexdigest(),
            'frozen_v3_inventory': report['frozen_v3_inventory'], 'global_spine': report['global_spine'],
            **({'publisher_collections': report['publisher_collections']} if 'publisher_collections' in report else {})}


def validate_acquisition(acquisition, snapshot, sealed_at):
    if acquisition is not None:
        started, ended = rc.utc_time(acquisition['requested_at']), rc.utc_time(acquisition['completed_at'])
        state = acquisition['mode']
        if state not in ('OFFICIAL_ACQUISITION_COMPLETED', 'RECENT_CAPTURE_REUSED', 'REFRESH_IN_PROGRESS', 'OFFICIAL_ACQUISITION_UNAVAILABLE') or not started <= ended:
            raise ValueError('Invalid source acquisition interval')
        if ended.replace(microsecond=0) > rc.utc_time(sealed_at):
            raise ValueError('Source acquisition postdates the sealed record')
        if state in ('OFFICIAL_ACQUISITION_COMPLETED', 'RECENT_CAPTURE_REUSED'):
            observed = rc.utc_time(snapshot['observed_at'])
            elapsed = (ended - observed).total_seconds()
            if elapsed < 0 or (state == 'RECENT_CAPTURE_REUSED' and (started - observed).total_seconds() > 60):
                raise ValueError('Claimed source refresh disagrees with observation time')
            if state == 'OFFICIAL_ACQUISITION_COMPLETED' and observed < started.replace(microsecond=0):
                raise ValueError('Retained report predates claimed live acquisition')


def validate_record(rec, required=False):
    import charter_context
    fields = {'charter_context', 'regulatory_screen', 'regulatory_snapshot'}
    if not (fields & rec.keys()) and not required:
        return 'LEGACY_PROFILE_ABSENT'
    if not fields <= rec.keys() or 'regulatory_context' not in rec:
        raise ValueError('Missing required measurement charter or regulatory profile')
    charter_context.verify_charter_context(rec['charter_context'])
    validate_acquisition(rec.get('source_acquisition'), rec['regulatory_snapshot'], rec['as_of'])
    expected = screen(rec['regulatory_snapshot'], rec['as_of'])
    if canonical(expected) != canonical(rec['regulatory_screen']):
        raise ValueError('Measurement regulatory screen differs from embedded evidence')
    return expected['state']
