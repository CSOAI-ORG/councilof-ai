// SPDX-License-Identifier: Apache-2.0
import assert from 'node:assert/strict';
import test from 'node:test';
import { compareAxis } from './verify-axis-delivery.mjs';

const axis = { axis: 'governance', status: 'UNTESTED', limit: 'Fixture limitation' };
const policy = { policy_as_of: '2026-12-05', held_axes: { governance: 'C-1', other: 'C-2' } };
const board = { schema: 'csoai.gspc-axes/0.5', measured_on: { date: '2026-12-05' }, daily_report_quotation: policy };
const projection = { ...board, axes: [axis], daily_report_quotation: { ...policy, held_axes: { governance: 'C-1' } } };
const ledger = [{ id: 'C-1' }, { id: 'C-2' }];

test('accepts the exact row and resolved scoped hold', () => {
  const result = compareAxis(axis, projection, board, ledger, true);
  assert.equal(result.state, 'MATCHED_AXIS');
  assert.equal(result.quotation, 'QUOTE_HELD');
  assert.equal(result.correctionId, 'C-1');
});

test('flags loss of a limitation, removal or expansion of a hold, and changed publication metadata', () => {
  const cases = [
    { ...projection, axes: [{ ...axis, limit: null }] },
    { ...projection, axes: [] },
    { ...projection, axes: [axis, axis] },
    { ...projection, daily_report_quotation: { ...policy, held_axes: {} } },
    { ...projection, daily_report_quotation: policy },
    { ...projection, daily_report_quotation: { ...projection.daily_report_quotation, policy_as_of: '2026-12-06' } },
    { ...projection, measured_on: { date: '2026-12-06' } }
  ];
  for (const value of cases) {
    assert.equal(compareAxis(axis, value, board, ledger, true).state, 'REVIEW_REQUIRED');
  }
});

test('flags an unverified signature and unresolved or ambiguous correction', () => {
  assert.equal(compareAxis(axis, projection, board, ledger, false).state, 'REVIEW_REQUIRED');
  assert.equal(compareAxis(axis, projection, board, [], true).state, 'REVIEW_REQUIRED');
  assert.equal(compareAxis(axis, projection, board, [...ledger, ledger[0]], true).state, 'REVIEW_REQUIRED');
});
