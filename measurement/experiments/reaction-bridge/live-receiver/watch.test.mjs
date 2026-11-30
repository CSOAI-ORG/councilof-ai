// SPDX-License-Identifier: Apache-2.0
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { classify, observation } from './watch.mjs';

const now = () => new Date('2026-11-30T01:00:00.000Z');
const at = now().toISOString();
const valid = { board: true, corrections: true, index: true, proof: true };
const axes = [{ quotation: 'NO_LISTED_HOLD' }];
const adapters = [{ freshness: 'FRESH', indexDate: '2026-11-29', timestampState: 'PENDING_CALENDAR_COMMITMENT' }];

test('a verified signed daily snapshot may have a pending timestamp', () => {
  assert.equal(classify(valid, axes, adapters, at), 'VERIFIED_SNAPSHOT');
});
test('an integrity failure takes priority over projected freshness', () => {
  assert.equal(classify({...valid, corrections: false}, axes, adapters, at), 'INTEGRITY_FAILED');
});
test('an empty projection cannot give a verified snapshot', () => {
  assert.equal(classify(valid, axes, [], at), 'SOURCE_UNOBSERVABLE');
});
test('stale and future index dates require review', () => {
  for (const indexDate of ['2026-11-28', '2026-12-01', 'garbage']) {
    assert.equal(classify(valid, axes, [{...adapters[0], indexDate}], at), 'REVIEW_REQUIRED');
  }
});
test('a missing ledger reference and a carried adapter each require review', () => {
  const held = [{ quotation: 'QUOTE_HELD', correction: {reference: 'MISSING_OR_AMBIGUOUS'} }];
  assert.equal(classify(valid, held, adapters, at), 'REVIEW_REQUIRED');
  assert.equal(classify(valid, axes, [{...adapters[0], freshness: 'CARRIED'}], at), 'REVIEW_REQUIRED');
});
test('an unavailable fetch becomes an observed review with no release or approval', () => {
  const row = observation(7, { state: 'VERIFIED_SNAPSHOT', sourceDigests: { board: 'old' } }, () => { throw Error('example timeout'); }, now);
  assert.equal(row.state, 'SOURCE_UNOBSERVABLE');
  assert.equal(row.transition, true);
  assert.deepEqual(row.changedSources, []);
  assert.ok(row.unobservedSources.includes('board'));
  assert.equal(row.lastObservedSourceDigests.board, 'old');
  assert.equal(row.humanReviewRequired, true);
  assert.equal(row.custody.execute_authorized, false);
  assert.equal(row.custody.fresh_gspc_measurement, false);
  assert.equal(row.custody.effect_independently_accepted, false);
  assert.equal(row.custody.human_identity_qualified, false);
  assert.ok(row.custody.missing_stages.includes('human_approval'));
});

test('the first readable poll after an outage compares bytes with the last observation', () => {
  const names = ['board', 'corrections', 'index', 'indexSignature', 'anchors', 'proof', 'did'];
  function read(board) {
    return () => ({
      raw: Object.fromEntries(names.map(name => [name, Buffer.from(name === 'board' ? board : name)])),
      input: { did: {} }, // Digests describe observed bytes even when integrity is unavailable.
    });
  }
  const first = observation(1, null, read('first'), now);
  const missing = observation(2, first, () => { throw Error('example timeout'); }, now);
  const stillMissing = observation(3, missing, () => { throw Error('example timeout'); }, now);
  const unchanged = observation(4, stillMissing, read('first'), now);
  const changed = observation(4, stillMissing, read('second'), now);

  assert.deepEqual(first.changedSources, []);
  assert.deepEqual(missing.changedSources, []);
  assert.deepEqual(stillMissing.unobservedSources, names);
  assert.deepEqual(unchanged.changedSources, []);
  assert.deepEqual(changed.changedSources, ['board']);
  assert.deepEqual(changed.unobservedSources, []);
  assert.deepEqual(changed.lastObservedSourceDigests, changed.sourceDigests);
});
