import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { createHash } from 'node:crypto';
import { METHOD, observeHttp, summarizeHttp } from '../../src/measurement-profile.mjs';

const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const packed = readFileSync(new URL('../hosted-20261205/pairs.json.gz', import.meta.url));
const raw = gunzipSync(packed);
assert.equal(sha(packed), '7f870f054fdb33aaa45ca92c716b3d7b3f3739f04328efa5a98e6f40c2f1e52e');
assert.equal(sha(raw), 'bafb065f24f4b720e24f34905d3cbba896051f1139b050b6f1ba4b0dce638b60');
const source = readFileSync(new URL('../../src/measurement-profile.mjs', import.meta.url));
assert.equal(sha(source), 'cd0b143c02e19d5e1da3379b5102a6d51f57358eaea1c79f01f99cc9147d3ed5');
const pairs = JSON.parse(raw);
const method = { id: METHOD, request_method: 'GET', timeout_ms: 8000, redirects: 'manual', retries: 0, payment_expected: true };
const adapt = capture => ({ url: capture.url, outcome: 'response', status: capture.status,
  header: { observed: true, value: capture.paymentRequired }, body: { observed: true, value: capture.body } });
const compact = result => ({ availability: result.availability, challenge_correctness: result.challenge_correctness,
  terms_source: result.terms_source, terms_agreement: result.terms_agreement, inspected: result.inspected });
const waves = ['before', 'after'].map(wave => {
  const captures = pairs.map(pair => adapt(pair[wave]));
  const measured = summarizeHttp(captures.map(capture => capture.url), captures, method);
  assert(measured.checks.every(check => check.checked === 3 && check.failed === 0 && check.not_measured === 0));
  assert.equal(measured.terms_source_counts.both, 3);
  assert.equal(measured.terms_conflicts, 0);
  return { wave, observation_times: pairs.map(pair => pair[wave].observedAt), checks: measured.checks,
    terms_source_counts: measured.terms_source_counts, terms_conflicts: measured.terms_conflicts };
});
const original = adapt(pairs.find(pair => pair.id === 'data_feed').after);
const conflictingBody = JSON.parse(original.body.value);
conflictingBody.accepts[0].amount = String(BigInt(conflictingBody.accepts[0].amount) + 1n);
const variations = [
  ['header_unavailable', { ...original, header: { observed: false, value: null } }, method],
  ['body_only', { ...original, header: { observed: true, value: null } }, method],
  ['terms_conflict', { ...original, body: { observed: true, value: JSON.stringify(conflictingBody) } }, method],
  ['http_404', { ...original, status: 404, header: { observed: true, value: null }, body: { observed: true, value: null } }, method],
  ['timeout', { ...original, outcome: 'no_response', error: 'timeout', status: null,
    header: { observed: false, value: null }, body: { observed: false, value: null } }, method],
  ['unknown_definition', original, { ...method, id: 'unknown-definition' }],
];
const controls = variations.map(([name, capture, declared]) => ({ name, kind: 'synthetic_variation_of_retained_capture', result: compact(observeHttp(capture, declared)) }));
assert.equal(controls[0].result.challenge_correctness.state, 'not_measured');
assert.equal(controls[1].result.challenge_correctness.state, 'fail');
assert.equal(controls[2].result.terms_agreement, 'conflict');
assert.equal(controls[3].result.availability.state, 'pass');
assert.equal(controls[3].result.challenge_correctness.state, 'fail');
assert.equal(controls[4].result.availability.state, 'fail');
assert.equal(controls[4].result.challenge_correctness.state, 'not_measured');
assert.equal(controls[5].result.availability.state, 'not_measured');
console.log(JSON.stringify({ schema: 'csoai.x402-draft2-retained-replay/0.2',
  acquisition: 'Six first-party responses retained from 5 December 2026; no new network request.',
  input_gzip_sha256: sha(packed), input_json_sha256: sha(raw), module_sha256: sha(source),
  method, waves, controls,
  boundary: 'Same-operator offline interpretation. No payment, settlement, delivery, outside acceptance or full scheme validation.' }, null, 2));
