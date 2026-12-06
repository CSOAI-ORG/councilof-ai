// SPDX-License-Identifier: Apache-2.0
import test from 'node:test';
import assert from 'node:assert/strict';
import { compareSavedChallenges } from '../src/compare-challenges.js';

const url = 'https://merchant.test/feed';
const time = n => n === 0 ? '2026-12-01T08:00:00Z' : '2026-12-02T08:00:00Z';
const option = (amount = '10') => ({ scheme: 'exact', network: 'eip155:8453', amount, asset: 'asset',
  payTo: 'merchant', maxTimeoutSeconds: 300 });
function capture(n, options = [option()], bodyOptions = options) {
  const header = { x402Version: 2, resource: { url }, accepts: options };
  return { url, observedAt: time(n), status: 402, paymentRequired: Buffer.from(JSON.stringify(header)).toString('base64'),
    body: bodyOptions === null ? '' : JSON.stringify({ ...header, accepts: bodyOptions }) };
}

test('reports capture-level price changes and preserves exact amounts', () => {
  const result = compareSavedChallenges(capture(0), capture(1, [option('9007199254740993')]));
  assert.equal(result.state, 'CORE_TERMS_CHANGED');
  assert.deepEqual(result.differences, [{ path: 'accepts[0].amount', before: '10', after: '9007199254740993' }]);
});

test('allows a canonical header-only offer and exposes missing body corroboration', () => {
  const result = compareSavedChallenges(capture(0), capture(1, [option()], null));
  assert.equal(result.state, 'SAME_CORE_TERMS');
  assert.equal(result.after.bodyParity, 'BODY_UNAVAILABLE');
});

test('uncertain source, ordering and conflicting bodies cannot yield a comparable verdict', () => {
  const original = capture(0);
  const expiredOrder = { ...capture(1), observedAt: original.observedAt };
  const conflict = capture(1, [option()], [option('11')]);
  const denied = { ...capture(1), status: 403, paymentRequired: null, body: '' };
  const missing = { ...capture(1), status: null, paymentRequired: null, body: null };
  for (const second of [expiredOrder, conflict, denied, missing, { ...capture(1), url: url+'/other' }]) {
    const result = compareSavedChallenges(original, second);
    assert.equal(result.state, 'REVIEW_REQUIRED');
    assert.ok(result.reasons.length);
    assert.deepEqual(result.differences, []);
  }
  assert.deepEqual(compareSavedChallenges(original, conflict).after.bodyDifferences, ['accepts[0].amount']);
});

test('UTC acquisition time validation rejects impossible dates and unsupported offsets', () => {
  for (const observedAt of ['2026-02-31T00:00:00Z','2026-12-01T01:02:03','wrong',null]) {
    assert.throws(() => compareSavedChallenges(capture(0), { ...capture(1), observedAt }), /observedAt/);
  }
});

test('tracks selection-order and added options without losing their source values', () => {
  const a = option('4'), b = option('5');
  const swap = compareSavedChallenges(capture(0,[a,b]), capture(1,[b,a]));
  assert.deepEqual(swap.differences.map(x=>x.path), ['accepts[0].amount','accepts[1].amount']);
  const add = compareSavedChallenges(capture(0,[a]), capture(1,[a,b]));
  assert.deepEqual(add.differences.map(x=>x.path), ['accepts.length','accepts[1]']);
});
