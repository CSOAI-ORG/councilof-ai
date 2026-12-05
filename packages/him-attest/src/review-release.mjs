// Verify a specific release candidate against trusted current evidence and reviewer policy.
import { createPublicKey, verify } from 'node:crypto';
import { canonStr, sha256hex } from './human-key.js';

export const RELEASE_REVIEW_SCHEMA = 'csoai.him-release-review/1';
const intents = new Set(['sign', 'publish', 'deliver']);
const isDigest = value => typeof value === 'string' && /^[a-f0-9]{64}$/.test(value);

function timestamp(value) {
  const time = Date.parse(value);
  return typeof value === 'string' && Number.isFinite(time) &&
    new Date(time).toISOString() === value ? time : NaN;
}

// The protected publisher supplies reportBytes/policyBytes and their independently
// pinned digests. Neither pin may come from the submitted decision.
export function checkHandoffRelease({
  reportBytes, expectedReportSha256, policyBytes, expectedPolicySha256,
  artifactBytes, routeId, intent, decision, now = new Date().toISOString(),
}) {
  const hold = reason => ({ state: 'HOLD', reason });
  if (!intents.has(intent) || typeof routeId !== 'string' || !routeId ||
      !Buffer.isBuffer(artifactBytes) || !artifactBytes.length) return hold('INVALID_RELEASE_TARGET');
  if (!isDigest(expectedReportSha256) || !Buffer.isBuffer(reportBytes) ||
      sha256hex(reportBytes) !== expectedReportSha256) return hold('CURRENT_REPORT_UNVERIFIED');
  if (!isDigest(expectedPolicySha256) || !Buffer.isBuffer(policyBytes) ||
      sha256hex(policyBytes) !== expectedPolicySha256) return hold('REVIEWER_POLICY_UNVERIFIED');

  let report, policy;
  try {
    report = JSON.parse(reportBytes);
    policy = JSON.parse(policyBytes);
  } catch {
    return hold('INVALID_TRUST_INPUT');
  }
  if (report?.schema !== 'csoai.source-change-handoff/0.1' ||
      report.authority !== 'READ_ONLY_REVIEW_PROPOSALS' ||
      report.publication_state !== 'UNSIGNED' || !Array.isArray(report.routes)) {
    return hold('INVALID_CURRENT_REPORT');
  }
  if (policy?.schema !== 'csoai.him-reviewer-policy/1' || !Array.isArray(policy.reviewers) ||
      !Number.isSafeInteger(policy.max_age_seconds) || policy.max_age_seconds <= 0) {
    return hold('INVALID_REVIEWER_POLICY');
  }
  const targets = report.routes.filter(route => route?.id === routeId);
  const route = targets[0];
  if (targets.length !== 1 || route.state !== 'HUMAN_REVIEW_REQUIRED' ||
      !isDigest(route.review_input_sha256)) return hold('ROUTE_NOT_REVIEWABLE');

  const payload = decision?.payload;
  if (!payload || payload.schema !== RELEASE_REVIEW_SCHEMA || payload.disposition !== 'SIGNED') {
    return hold('BOUND_APPROVAL_REQUIRED');
  }
  if (payload.route_id !== routeId || payload.review_input_sha256 !== route.review_input_sha256 ||
      payload.policy_sha256 !== expectedPolicySha256 || payload.intent !== intent ||
      payload.artifact_sha256 !== sha256hex(artifactBytes)) return hold('APPROVAL_TARGET_CHANGED');

  const reviewed = timestamp(payload.reviewed_at);
  const checked = timestamp(now);
  if (!Number.isFinite(reviewed) || !Number.isFinite(checked) || reviewed > checked ||
      checked - reviewed > 1000 * policy.max_age_seconds) return hold('APPROVAL_TIME_INVALID');
  if (!isDigest(payload.reviewer_key_sha256)) return hold('REVIEWER_NOT_ENROLLED');
  const enrolled = policy.reviewers.filter(entry => entry?.key_sha256 === payload.reviewer_key_sha256);
  const reviewer = enrolled[0];
  if (enrolled.length !== 1 || reviewer.active !== true || !Array.isArray(reviewer.scopes) ||
      !reviewer.scopes.some(scope => scope?.route_id === routeId && scope.intent === intent)) {
    return hold('REVIEWER_NOT_ENROLLED');
  }

  const signature = decision.signature;
  if (typeof signature !== 'string' || !/^[\w-]{86}$/.test(signature)) return hold('INVALID_SIGNATURE');
  try {
    const key = createPublicKey(reviewer.public_key_pem);
    const rawSignature = Buffer.from(signature, 'base64url');
    if (key.asymmetricKeyType !== 'ed25519' ||
        sha256hex(key.export({ type: 'spki', format: 'der' })) !== reviewer.key_sha256 ||
        rawSignature.toString('base64url') !== signature ||
        !verify(null, Buffer.from(canonStr(payload)), key, rawSignature)) {
      return hold('INVALID_SIGNATURE');
    }
  } catch {
    return hold('INVALID_SIGNATURE');
  }
  return { state: 'VERIFIED_REVIEW_INPUT', route_id: routeId, intent,
    review_input_sha256: route.review_input_sha256, artifact_sha256: payload.artifact_sha256 };
}
