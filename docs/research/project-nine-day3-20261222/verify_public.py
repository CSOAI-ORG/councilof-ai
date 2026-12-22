import hashlib, json, pathlib, re, argparse, math
d = pathlib.Path(__file__).resolve().parent

def digest(name):
    return hashlib.sha256((d / name).read_bytes()).hexdigest()

def strict_pairs(items):
    out = {}
    for key, value in items:
        if key in out:
            raise ValueError('DUPLICATE_JSON_KEY')
        out[key] = value
    return out
def reject_constant(value):
    raise ValueError('NONFINITE_JSON')
def load(name):
    return json.loads((d / name).read_bytes(), object_pairs_hook=strict_pairs, parse_constant=reject_constant)
args = argparse.ArgumentParser(description='Verify aggregate release consistency; never authority')
args.add_argument('--expected-capsule-sha256', required=True, help='SHA-256 from separately trusted release source')
expected = args.parse_args().expected_capsule_sha256
if not re.fullmatch('[a-f0-9]{64}', expected) or digest('capsule.json') != expected:
    raise ValueError('UNTRUSTED_OR_CHANGED_CAPSULE')
c = load('capsule.json')
m = load('manifest.json')
if not ((d / 'capsule.json').stat().st_size <= 3072 and c['authority'] is m['authority'] is False):
    raise ValueError('CHECK_FAILED_LINE_6')
if not (c['manifest_sha256'] == digest('manifest.json') and c['markdown_sha256'] == digest('RELEASE.md') and (c['verifier_sha256'] == digest('verify_public.py'))):
    raise ValueError('CHECK_FAILED_LINE_7')
if not (len(m['evidence']) == 11 and len({r['id'] for r in m['evidence']}) == 11):
    raise ValueError('CHECK_FAILED_LINE_8')
for row in m['evidence']:
    if not set(row) == {'id', 'kind', 'evidence_sha256', 'metrics', 'scope'}:
        raise ValueError('CHECK_FAILED_LINE_10')
    if not re.fullmatch('[a-f0-9]{64}', row['evidence_sha256']):
        raise ValueError('CHECK_FAILED_LINE_11')
    if not all((type(v) in (int, float) and math.isfinite(v) and v >= 0 for v in row['metrics'].values())):
        raise ValueError('CHECK_FAILED_LINE_12')
e = {r['id']: r['metrics'] for r in m['evidence']}
q = e['lean-replay']
if not (sum((q[k] for k in ('accepted', 'kernel_rejected', 'no_answer_true'))) == q['true_statements'] and q['false_accepted'] == 0):
    raise ValueError('CHECK_FAILED_LINE_14')
q = e['weknora-54']
if not (q['prior_references'] + q['appended'] == q['current_references'] and q['restart_created'] == 0):
    raise ValueError('CHECK_FAILED_LINE_15')
q = e['signed-checkpoint']
if not (q['minimum'] <= q['maximum'] <= 3072 if 'minimum' in q else q['min_packet_bytes'] <= q['max_packet_bytes'] <= 3072):
    raise ValueError('CHECK_FAILED_LINE_16')
q = e['governance-oof']
if not q['glimmer_all_orders_correct'] > q['correlation_adjusted_fusion_correct'] > q['naive_vote_correct']:
    raise ValueError('CHECK_FAILED_LINE_17')
q = e['gspc-detector-clean']
if not q['admitted'] + q['excluded'] == q['unique_archived_items']:
    raise ValueError('CHECK_FAILED_LINE_18')
q = e['longmemeval-cpu']
if not q['paired_cases'] * 2 <= q['completed_attempts'] < q['planned_attempts']:
    raise ValueError('CHECK_FAILED_LINE_19')
suffix = ((2, 'sample-widget', 4), (3, 'sample-widget', -2))
H = lambda x: hashlib.sha256(json.dumps(x, separators=(',', ':')).encode()).hexdigest()

def toy(items, target, checkpoint, expected):
    if target != 'sample-widget' or type(checkpoint) is not int or H(items) != expected or (tuple((i[0] for i in items)) != (2, 3)):
        return 'HOLD'
    return checkpoint + sum((delta for _, name, delta in items if name == target))
pin = H(suffix)
if not toy(suffix, 'sample-widget', 5, pin) == 7:
    raise ValueError('CHECK_FAILED_LINE_28')
if not toy(suffix[::-1], 'sample-widget', 5, pin) == 'HOLD':
    raise ValueError('CHECK_FAILED_LINE_29')
if not toy(suffix[:-1], 'sample-widget', 5, pin) == 'HOLD':
    raise ValueError('CHECK_FAILED_LINE_30')
if not toy(suffix, 'other-widget', 5, pin) == 'HOLD':
    raise ValueError('CHECK_FAILED_LINE_31')
if not toy(suffix, 'sample-widget', True, pin) == 'HOLD':
    raise ValueError('CHECK_FAILED_LINE_32')
print('PASS: pinned aggregate release bytes, 11 aggregate lanes and 5 toy fixture cases; original experiments not rerun, no authority')
