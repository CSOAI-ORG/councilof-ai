import assert from 'node:assert/strict';
import { generateKeyPairSync, sign } from 'node:crypto';
import { test } from 'node:test';
import { canonStr, sha256hex } from '../src/human-key.js';
import { checkHandoffRelease, RELEASE_REVIEW_SCHEMA } from '../src/review-release.mjs';

const bytes = value => Buffer.from(JSON.stringify(value));
const routeId = 'frozen:example';
function fixture() {
  const { privateKey, publicKey } = generateKeyPairSync('ed25519');
  const keyId = sha256hex(publicKey.export({ format: 'der', type: 'spki' }));
  const report = { schema: 'csoai.source-change-handoff/0.1', authority: 'READ_ONLY_REVIEW_PROPOSALS',
    publication_state: 'UNSIGNED',
    routes: [{ id: routeId, state: 'HUMAN_REVIEW_REQUIRED', review_input_sha256: 'e'.repeat(64) }] };
  const policy = { schema: 'csoai.him-reviewer-policy/1', max_age_seconds: 120,
    reviewers: [{ key_sha256: keyId, public_key_pem: publicKey.export({ format: 'pem', type: 'spki' }),
      active: true, scopes: ['sign', 'publish', 'deliver'].map(intent => ({ route_id: routeId, intent })) }] };
  const artifactBytes = Buffer.from('reviewed artifact');
  const args = { reportBytes: bytes(report), expectedReportSha256: sha256hex(bytes(report)),
    policyBytes: bytes(policy), expectedPolicySha256: sha256hex(bytes(policy)), artifactBytes, routeId,
    intent: 'sign', now: '2026-12-05T02:30:00.000Z' };
  const makeDecision = (overrides = {}, signer = privateKey) => {
    const payload = { schema: RELEASE_REVIEW_SCHEMA, route_id: routeId,
      review_input_sha256: report.routes[0].review_input_sha256, intent: args.intent,
      policy_sha256: args.expectedPolicySha256, artifact_sha256: sha256hex(artifactBytes),
      reviewed_at: '2026-12-05T02:29:00.000Z', reviewer_key_sha256: keyId,
      disposition: 'SIGNED', ...overrides };
    return { payload, signature: sign(null, Buffer.from(canonStr(payload)), signer).toString('base64url') };
  };
  return { args, report, policy, makeDecision };
}

test('each action accepts its own enrolled, current approval and rejects action reuse', () => {
  const { args, makeDecision } = fixture();
  for (const intent of ['sign', 'publish', 'deliver']) {
    const result = checkHandoffRelease({ ...args, intent, decision: makeDecision({ intent }) });
    assert.equal(result.state, 'VERIFIED_REVIEW_INPUT');
    assert.equal(result.intent, intent);
  }
  assert.equal(checkHandoffRelease({ ...args, intent: 'publish', decision: makeDecision() }).reason,
    'APPROVAL_TARGET_CHANGED');
});

test('changed route evidence rejects the preceding valid signature, even with an updated trusted snapshot', () => {
  const { args, report, makeDecision } = fixture();
  const decision = makeDecision();
  report.routes[0].review_input_sha256 = 'a'.repeat(64);
  const changed = bytes(report);
  assert.equal(checkHandoffRelease({ ...args, reportBytes: changed,
    expectedReportSha256: sha256hex(changed), decision }).reason, 'APPROVAL_TARGET_CHANGED');
});

test('refuses missing and non-approval decisions, changed artifact, changed policy and untrusted inputs', () => {
  const { args, policy, makeDecision } = fixture();
  const decision = makeDecision();
  const changedPolicy = bytes({ ...policy, max_age_seconds: 300 });
  for (const [overrides, reason] of [
    [{ decision: undefined }, 'BOUND_APPROVAL_REQUIRED'],
    [{ decision: makeDecision({ disposition: 'DEFERRED' }) }, 'BOUND_APPROVAL_REQUIRED'],
    [{ artifactBytes: Buffer.from('corrected artifact') }, 'APPROVAL_TARGET_CHANGED'],
    [{ policyBytes: changedPolicy, expectedPolicySha256: sha256hex(changedPolicy) }, 'APPROVAL_TARGET_CHANGED'],
    [{ reportBytes: bytes({}) }, 'CURRENT_REPORT_UNVERIFIED'],
    [{ expectedPolicySha256: undefined }, 'REVIEWER_POLICY_UNVERIFIED'],
    [{ now: '2026-12-05T03:00:00.000Z' }, 'APPROVAL_TIME_INVALID'],
    [{ now: '2026-12-05T02:00:00.000Z' }, 'APPROVAL_TIME_INVALID'],
    [{ decision: makeDecision({}, generateKeyPairSync('ed25519').privateKey) }, 'INVALID_SIGNATURE'],
  ]) assert.equal(checkHandoffRelease({ ...args, decision, ...overrides }).reason, reason);
});

test('caller-held key cannot approve a scope outside its current enrollment', () => {
  const { args, policy, makeDecision } = fixture();
  policy.reviewers[0].scopes = [{ route_id: routeId, intent: 'sign' }];
  args.policyBytes = bytes(policy);
  args.expectedPolicySha256 = sha256hex(args.policyBytes);
  assert.equal(checkHandoffRelease({ ...args, intent: 'deliver',
    decision: makeDecision({ intent: 'deliver' }) }).reason, 'REVIEWER_NOT_ENROLLED');
});
