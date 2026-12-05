// SPDX-License-Identifier: Apache-2.0
import { observeChallenge } from './challenge-observation.js';

// A sequence comparison uses UTC acquisition times supplied by the observer.
function utcMillis(value) {
  if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,3})?Z$/.test(value)) {
    throw new TypeError('observedAt must be an ISO UTC time ending in Z (up to millisecond precision)');
  }
  const instant = Date.parse(value);
  const canonical = value.replace(/(?:\.(\d{1,3}))?Z$/, (_, part = '') => '.' + part.padEnd(3, '0') + 'Z');
  if (!Number.isFinite(instant) || new Date(instant).toISOString() !== canonical) {
    throw new TypeError('observedAt is not a valid UTC calendar time');
  }
  return instant;
}

function readCapture(capture) {
  if (capture === null || typeof capture !== 'object' || Array.isArray(capture)) {
    throw new TypeError('expected one saved capture object for each observation');
  }
  const time = utcMillis(capture.observedAt);
  const observation = observeChallenge(capture);
  return { time, observation, observedAt: capture.observedAt };
}

function reviewReasons(observation, side) {
  if (observation.availability !== 'HTTP_402') return [side + '.' + observation.availability];
  if (observation.header.state !== 'V2_CORE_READABLE') return [side + '.HEADER_' + observation.header.state];
  if (observation.resourceUrlMatchesRequest !== true) return [side + '.RESOURCE_URL_MISMATCH'];
  if (observation.parity.state === 'MISMATCH') return [side + '.HEADER_BODY_CONFLICT'];
  return [];
}

function describe(item) {
  const o = item.observation;
  return { observedAt: item.observedAt, url: o.url, status: o.status, headerState: o.header.state,
    bodyState: o.body.state, bodyParity: o.parity.state, bodyDifferences: o.parity.differences };
}

/**
 * Compare the six required payment-option fields from two captured HTTP v2 challenge headers.
 * Option order is observable. Metadata, extensions, signatures, optional extra fields, payment,
 * delivery and the authenticity of capture times are outside the result.
 */
export function compareSavedChallenges(before, after) {
  const first = readCapture(before);
  const second = readCapture(after);
  const reasons = [...reviewReasons(first.observation, 'before'), ...reviewReasons(second.observation, 'after')];
  if (first.observation.url !== second.observation.url) reasons.push('DIFFERENT_REQUEST_URL');
  if (first.time >= second.time) reasons.push('CAPTURE_ORDER_UNESTABLISHED');
  const result = { schema: 'csoai.x402-core-terms-change/0.1', before: describe(first), after: describe(second),
    state: 'REVIEW_REQUIRED', reasons, differences: [] };
  if (reasons.length) return result;

  const prior = first.observation.header.terms.accepts;
  const next = second.observation.header.terms.accepts;
  if (prior.length !== next.length) result.differences.push({ path: 'accepts.length', before: prior.length, after: next.length });
  for (let i = 0; i < Math.max(prior.length, next.length); i++) {
    if (!prior[i] || !next[i]) {
      result.differences.push({ path: 'accepts[' + i + ']', before: prior[i] ?? null, after: next[i] ?? null });
      continue;
    }
    for (const key of Object.keys(prior[i])) {
      if (prior[i][key] !== next[i][key]) {
        result.differences.push({ path: 'accepts[' + i + '].' + key, before: prior[i][key], after: next[i][key] });
      }
    }
  }
  result.state = result.differences.length ? 'CORE_TERMS_CHANGED' : 'SAME_CORE_TERMS';
  return result;
}
