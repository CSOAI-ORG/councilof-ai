// SPDX-License-Identifier: MIT
// Test-only ephemeral key. No private key is written and no human decision is claimed.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { preflight } from '../policy/ops_preflight.mjs';
import { canonStr, sha256hex } from '../policy/ops_dependencies/human-key.js';

const encode = x => Buffer.from(JSON.stringify(x, null, 2) + '\n');
function fixture(report, artifact, routeId, now) {
  const { publicKey, privateKey } = crypto.generateKeyPairSync('ed25519');
  const keySha = sha256hex(publicKey.export({ type: 'spki', format: 'der' }));
  const policy = {
    schema: 'csoai.him-reviewer-policy/1', max_age_seconds: 3600,
    fixture_boundary: 'EPHEMERAL_TEST_KEY; NO HUMAN ENROLMENT OR PRODUCTION AUTHORITY',
    reviewers: [{ key_sha256: keySha, active: true,
      public_key_pem: publicKey.export({ type: 'spki', format: 'pem' }),
      scopes: [{ route_id: routeId, intent: 'deliver' }] }],
  };
  const route = report.routes.find(row => row.id === routeId);
  if (!route || route.state !== 'HUMAN_REVIEW_REQUIRED') throw new Error('reviewable route required');
  const artifactText = JSON.stringify(artifact, null, 2) + '\n';
  const signFor = selectedPolicy => {
    const payload = {
      schema: 'csoai.him-release-review/1', disposition: 'SIGNED', route_id: routeId,
      review_input_sha256: route.review_input_sha256,
      policy_sha256: sha256hex(encode(selectedPolicy)), intent: 'deliver',
      artifact_sha256: sha256hex(Buffer.from(artifactText)), reviewed_at: now,
      reviewer_key_sha256: keySha,
    };
    return { payload, signature: crypto.sign(null, Buffer.from(canonStr(payload)), privateKey).toString('base64url') };
  };
  const revokedPolicy = structuredClone(policy);
  revokedPolicy.reviewers[0].active = false;
  return { policy, decision: signFor(policy), revoked_policy: revokedPolicy,
    revoked_decision: signFor(revokedPolicy), artifact_text: artifactText, now, route_id: routeId };
}

function call(reportBytes, policy, artifactText, decision, routeId, now) {
  const policyBytes = encode(policy);
  return preflight({ report_b64: reportBytes.toString('base64'), report_sha256: sha256hex(reportBytes),
    policy_b64: policyBytes.toString('base64'), policy_sha256: sha256hex(policyBytes),
    artifact_b64: Buffer.from(artifactText).toString('base64'), decision, route_id: routeId,
    intent: 'deliver', now });
}

if (process.argv[2] === '--fixture') {
  const input = JSON.parse(fs.readFileSync(0));
  process.stdout.write(JSON.stringify(fixture(input.report, input.artifact, input.route_id, input.now)) + '\n');
} else {
  const [before, after, output, selectedRoute] = process.argv.slice(2);
  if (!before || !after || !output) throw new Error('Usage: node department-fixture.mjs BASELINE CHANGED OUTPUT [ROUTE]');
  const beforeBytes = fs.readFileSync(before), afterBytes = fs.readFileSync(after);
  const baseline = JSON.parse(beforeBytes), changed = JSON.parse(afterBytes);
  const changedIds = new Set(changed.new_or_changed);
  const routeId = selectedRoute || baseline.routes.find(x => changedIds.has(x.id) && x.state === 'HUMAN_REVIEW_REQUIRED')?.id;
  const now = new Date().toISOString();
  const artifact = { schema: 'csoai.department-artifact-fixture/0.1', case_ref: 'fixture:authority:C01',
    case_revision_sha256: sha256hex(Buffer.from('fixture baseline case')), task_ref: 'fixture-C01',
    department: 'internal-assurance', result: { action: 'local artifact only', synthetic: true } };
  const f = fixture(baseline, artifact, routeId, now);
  const wrongCase = JSON.stringify({ ...artifact, case_ref: 'fixture:authority:OTHER' }, null, 2) + '\n';
  const outcomes = {
    schema: 'csoai.authority-fixture-results/0.1',
    boundary: 'Ephemeral test key and test policy only. No human acceptance or production authority.',
    source_helper: 'CSOAI-ORG/councilof-ai#5306@1f9cdcb34f82d154840a258dc9b3e4ad8aa7d445',
    route_id: routeId, observed_at: now,
    inputs: { baseline: sha256hex(beforeBytes), changed: sha256hex(afterBytes),
      policy: sha256hex(encode(f.policy)), artifact: sha256hex(Buffer.from(f.artifact_text)) },
    valid: call(beforeBytes, f.policy, f.artifact_text, f.decision, routeId, now),
    evidence_changed: call(afterBytes, f.policy, f.artifact_text, f.decision, routeId, now),
    reviewer_withdrawn: call(beforeBytes, f.revoked_policy, f.artifact_text, f.revoked_decision, routeId, now),
    cross_case: call(beforeBytes, f.policy, wrongCase, f.decision, routeId, now),
    missing_decision: call(beforeBytes, f.policy, f.artifact_text, null, routeId, now),
    expired: call(beforeBytes, f.policy, f.artifact_text, f.decision, routeId,
      new Date(Date.parse(now) + 3_601_000).toISOString()),
  };
  const expected = { valid: 'VERIFIED_REVIEW_INPUT', evidence_changed: 'HOLD', reviewer_withdrawn: 'HOLD',
    cross_case: 'HOLD', missing_decision: 'HOLD', expired: 'HOLD' };
  for (const [key, state] of Object.entries(expected)) if (outcomes[key].state !== state) throw new Error(`Control failed: ${key}`);
  fs.mkdirSync(output, { recursive: true });
  for (const [name, body] of Object.entries({ 'policy.json': f.policy, 'review.json': f.decision,
    'revoked-policy.json': f.revoked_policy, 'revoked-review.json': f.revoked_decision,
    'outcomes.json': outcomes })) fs.writeFileSync(path.join(output, name), encode(body));
  fs.writeFileSync(path.join(output, 'artifact.json'), f.artifact_text);
  process.stdout.write(JSON.stringify(outcomes, null, 2) + '\n');
}
