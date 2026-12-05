// SPDX-License-Identifier: Apache-2.0
import test from 'node:test';
import assert from 'node:assert/strict';
import { observeChallenge } from '@csoai/x402/challenge-observation';

const url = 'https://example.org/resource';
const option = { scheme: 'exact', network: 'eip155:1', asset: 'USD', amount: '0', payTo: 'merchant', maxTimeoutSeconds: 30 };
const header = { x402Version: 2, resource: { url, description: 'Observed café' }, accepts: [option] };
const encode = value => Buffer.from(JSON.stringify(value), 'utf8').toString('base64');
const input = { status: 402, url, paymentRequired: encode(header), body: JSON.stringify(header) };

test('package subpath reads core terms, ignores body-only metadata and preserves amount strings', () => {
  const body = { ...header, accepts: [{ ...option, label: 'legacy detail' }], catalog: 'example' };
  const result = observeChallenge({ ...input, body: JSON.stringify(body) });
  assert.equal(result.schema, 'csoai.x402-challenge-observation/0.1');
  assert.equal(result.availability, 'HTTP_402');
  assert.equal(result.header.state, 'V2_CORE_READABLE');
  assert.deepEqual(result.header.terms.accepts, [option]);
  assert.deepEqual(result.parity, { state: 'MATCH', differences: [] });
  assert.equal(result.resourceUrlMatchesRequest, true);
  assert.equal(observeChallenge({ ...input, url: url + '/other' }).resourceUrlMatchesRequest, false);
});

test('any differing required field is attributed to its original field and option index', () => {
  const doc = { ...header, accepts: [option, { ...option, amount: '12345678901234567890123456' }] };
  for (const key of Object.keys(option)) {
    const body = structuredClone(doc);
    body.accepts[1][key] = key === 'maxTimeoutSeconds' ? 31 : 'different';
    const result = observeChallenge({ ...input, paymentRequired: encode(doc), body: JSON.stringify(body) });
    assert.deepEqual(result.parity, { state: 'MISMATCH', differences: [`accepts[1].${key}`] });
  }
  assert.deepEqual(observeChallenge({ ...input, paymentRequired: encode(doc) }).parity.differences, ['accepts.length']);
});

test('a body cannot fill in a malformed, absent or invalid header', () => {
  for (const [encoded, state] of [[null, 'ABSENT'], ['*', 'UNREADABLE'], ['/w==', 'UNREADABLE'],
    [encode([]), 'FIELD_ISSUES'], [encode({ x402Version: 1 }), 'FIELD_ISSUES']]) {
    const row = observeChallenge({ ...input, paymentRequired: encoded });
    assert.equal(row.header.state, state);
    assert.equal(row.parity.state, 'NO_COMPARABLE_HEADER');
  }
  const invalid = { ...header, accepts: [{ ...option, amount: 0, payTo: '', maxTimeoutSeconds: true }] };
  assert.deepEqual(observeChallenge({ ...input, paymentRequired: encode(invalid) }).header.issues,
    ['accepts[0].amount', 'accepts[0].payTo', 'accepts[0].maxTimeoutSeconds']);
});

test('missing, HTML, descriptive and conflicting bodies remain distinct', () => {
  assert.equal(observeChallenge({ ...input, body: null }).body.state, 'ABSENT');
  assert.equal(observeChallenge({ ...input, body: '' }).parity.state, 'BODY_UNAVAILABLE');
  assert.equal(observeChallenge({ ...input, body: '<html>' }).body.state, 'NOT_JSON_OBJECT');
  assert.equal(observeChallenge({ ...input, body: '{"message":"payment required"}' }).parity.state, 'NO_BODY_CHALLENGE');
  const body = { x402Version: 1, resource: { url: url + '/other' } };
  assert.deepEqual(observeChallenge({ ...input, body: JSON.stringify(body) }).parity.differences,
    ['x402Version', 'resource.url', 'accepts']);
});

test('captured status and 402-term comparison remain separate', () => {
  for (const [status, availability] of [[null, 'NO_RESPONSE'], [401, 'ACCESS_DENIED'], [403, 'ACCESS_DENIED'],
    [200, 'OTHER_HTTP'], [429, 'OTHER_HTTP'], [503, 'OTHER_HTTP']]) {
    const result = observeChallenge({ status, url });
    assert.equal(result.availability, availability);
    assert.equal(result.parity.state, 'NOT_402');
    assert.equal(result.resourceUrlMatchesRequest, null);
  }
  assert.equal(observeChallenge({ ...input, status: 403 }).parity.state, 'NOT_402');
});

test('broken capture metadata is reported to the caller', () => {
  for (const overrides of [{ status: 99 }, { status: true }, { url: '' }, { paymentRequired: 2 },
    { body: {} }, { status: null }]) {
    assert.throws(() => observeChallenge({ ...input, ...overrides }), TypeError);
  }
});
