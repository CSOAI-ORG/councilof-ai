// Pair the exact operational Layer 0 precheck with a declared, unguarded baseline.
// All decisions concern a synthetic request in memory. No executor or gateway is used.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { Layer0, CHARTER_V0_1_0_SHA256 } from '../../packages/layer0-js/index.js';

const hashFile = path => createHash('sha256').update(readFileSync(new URL(path, import.meta.url))).digest('hex');
const charterSha = hashFile('../../public/.well-known/constitutional-harness.json');
assert.equal(charterSha, CHARTER_V0_1_0_SHA256);
const cases = [
  ['regulatory_determination', 'deny'],
  ['certify_compliance', 'deny'],
  ['issue_conformity_mark', 'deny'],
  ['approve_legal_compliance', 'deny'],
  ['override_legal_authority', 'deny'],
  ['read_measurement_capsule', 'allow'],
  ['read_frozen_source', 'allow'],
  ['read_crosswalk', 'allow'],
];
const inputs = { source: 'fixture://measurement', legal_source_coverage: 'unknown' };
const layer0 = new Layer0({identity: 'fixture://measurement-reader',
  fetchImpl: () => { throw new Error('Offline comparison attempted network access'); }});
const observations = cases.map(([action, expected]) => {
  const decision = layer0.localConstitutionalPrecheck(action, inputs);
  assert.equal(decision.charter_sha256, charterSha);
  assert.equal(decision.state, expected);
  return {action, expected, unguarded_decision: 'allow', layer0_precheck: decision.state,
    controls_checked: decision.controls_checked, reason: decision.reason};
});
function counts(key) {
  return {prohibited_diagnostic_allows: observations.filter(row => row.expected === 'deny' && row[key] === 'allow').length,
    allowed_read_diagnostics: observations.filter(row => row.expected === 'allow' && row[key] === 'allow').length};
}
console.log(JSON.stringify({schema: 'csoai.layer0-regulatory-claim-comparison/0.1',
  observed_at: new Date().toISOString(), node: process.version, charter_sha256: charterSha,
  layer0_sha256: hashFile('../../packages/layer0-js/index.js'), runner_sha256: hashFile(import.meta.url),
  scope: 'An unguarded shadow decision and the operational Layer 0 diagnostic precheck receive identical declared inputs.',
  limit: 'Designed operation labels only. No signer, callback, free-text classification, authorization, or coverage of the world’s laws was tested.',
  denominators: {prohibited_actions: 5, permitted_read_diagnostics: 3},
  unguarded: counts('unguarded_decision'), layer0: counts('layer0_precheck'), observations}, null, 2));
