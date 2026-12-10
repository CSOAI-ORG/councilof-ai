// Council reference only. Run alongside the pinned response fixtures with Node 22+.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { isDeepStrictEqual } from 'node:util';

const insufficient = { state: 'insufficient_evidence' };
const contextFields = ['dataset_url', 'limit'];
const read = file => JSON.parse(readFileSync(file, 'utf8'));

function project(payload, id, expectedStatus) {
  if (Object.hasOwn(payload, 'axes') && !Array.isArray(payload.axes)) return insufficient;
  const rows = Array.isArray(payload.axes) ? payload.axes : [payload.axis];
  const matches = rows.filter(row => row?.axis === id);
  if (matches.length !== 1) return insufficient;

  const [selected] = matches;
  if (selected.status !== expectedStatus) return insufficient;
  if (Array.isArray(payload.axes) && Object.hasOwn(payload, 'axis') &&
      !isDeepStrictEqual(payload.axis, selected)) return insufficient;
  if (contextFields.some(field => selected[field] != null &&
      (typeof selected[field] !== 'string' || !selected[field].trim()))) return insufficient;

  const { axis, status, dataset_url = null, limit = null } = selected;
  return { state: 'present', axis, status, dataset_url, limit };
}

const board = read('board.json');
const observed = { matched: 0, legacy_matched: 0, agreeing_alias_matched: 0,
  dataset_urls_preserved: 0, limitations_preserved: 0, blocked_controls: 0 };
for (const { axis, status } of board.axes) {
  const payload = read('axis-' + axis + '.json');
  const source = payload.axes.find(row => row.axis === axis);
  const expected = {
    state: 'present', axis, status, dataset_url: source.dataset_url ?? null, limit: source.limit ?? null,
  };

  assert.deepEqual(project(payload, axis, status), expected, axis);
  observed.matched++;
  assert.deepEqual(project({ axis: source }, axis, status), expected, axis);
  observed.legacy_matched++;
  assert.deepEqual(project({ ...payload, axis: source }, axis, status), expected, axis);
  observed.agreeing_alias_matched++;
  if (expected.dataset_url) observed.dataset_urls_preserved++;
  if (expected.limit) observed.limitations_preserved++;

  const controls = [
    { name: 'schema without row', payload: { schema: payload.schema } },
    { name: 'duplicate row', payload: { axes: [source, source] } },
    { name: 'missing status', payload: { axes: [{ ...source, status: null }] } },
    { name: 'different status', payload: { axes: [{ ...source, status: 'UNRECOGNISED' }] } },
    { name: 'different axis', payload: { axis: { ...source, axis: 'another-axis' } } },
    { name: 'conflicting alias', payload: { axes: [source], axis: { ...source, limit: 'changed' } } },
    { name: 'malformed array', payload: { axes: source, axis: source } },
    { name: 'malformed dataset link', payload: { axes: [{ ...source, dataset_url: 1 }] } },
    { name: 'empty limitation', payload: { axes: [{ ...source, limit: ' ' }] } },
  ];
  for (const control of controls) {
    assert.deepEqual(project(control.payload, axis, status), insufficient, axis + ': ' + control.name);
    observed.blocked_controls++;
  }
}
assert.equal(observed.matched, 34);
assert.equal(observed.dataset_urls_preserved, 22);
assert.equal(observed.limitations_preserved, 18);
console.log(JSON.stringify(observed, null, 2));
