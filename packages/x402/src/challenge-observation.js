// SPDX-License-Identifier: Apache-2.0
// Read an already captured HTTP exchange. This module has no I/O dependencies.
const TERM_FIELDS = ['scheme', 'network', 'amount', 'asset', 'payTo', 'maxTimeoutSeconds'];

function isObject(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

function parseObject(text) {
  if (text == null || text === '') return { state: 'ABSENT' };
  try {
    const value = JSON.parse(text);
    if (isObject(value)) return { state: 'JSON_OBJECT', value };
  } catch {
    // A denied request may carry HTML; its HTTP status remains observable.
  }
  return { state: 'NOT_JSON_OBJECT' };
}

function termIsReadable(key, value) {
  if (key === 'maxTimeoutSeconds') return Number.isFinite(value) && value >= 0;
  if (key === 'amount') return typeof value === 'string' && /^[0-9]+$/.test(value);
  return typeof value === 'string' && value.trim().length > 0;
}

function readHeader(encoded) {
  if (encoded == null || encoded === '') return { state: 'ABSENT', issues: [] };
  let doc;
  try {
    const bytes = Uint8Array.from(atob(encoded), char => char.charCodeAt(0));
    doc = JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(bytes));
  } catch {
    return { state: 'UNREADABLE', issues: ['PAYMENT-REQUIRED'] };
  }
  if (!isObject(doc)) return { state: 'FIELD_ISSUES', issues: ['$'] };

  const issues = [];
  if (doc.x402Version !== 2) issues.push('x402Version');
  if (typeof doc.resource?.url !== 'string' || !doc.resource.url.trim()) issues.push('resource.url');
  if (!Array.isArray(doc.accepts) || doc.accepts.length === 0) {
    issues.push('accepts');
  } else {
    doc.accepts.forEach((option, index) => {
      for (const key of TERM_FIELDS) {
        if (!termIsReadable(key, option?.[key])) issues.push(`accepts[${index}].${key}`);
      }
    });
  }
  if (issues.length) return { state: 'FIELD_ISSUES', issues };
  return {
    state: 'V2_CORE_READABLE', issues,
    terms: {
      x402Version: doc.x402Version,
      resourceUrl: doc.resource.url,
      accepts: doc.accepts.map(option => Object.fromEntries(TERM_FIELDS.map(key => [key, option[key]]))),
    },
  };
}

function compareCore(status, header, body) {
  const differences = [];
  if (status !== 402) return { state: 'NOT_402', differences };
  if (header.state !== 'V2_CORE_READABLE') return { state: 'NO_COMPARABLE_HEADER', differences };
  if (body.state !== 'JSON_OBJECT') return { state: 'BODY_UNAVAILABLE', differences };
  const candidate = body.value;
  if (!('x402Version' in candidate || 'resource' in candidate || 'accepts' in candidate)) {
    return { state: 'NO_BODY_CHALLENGE', differences };
  }
  const { terms } = header;
  if (candidate.x402Version !== terms.x402Version) differences.push('x402Version');
  if (candidate.resource?.url !== terms.resourceUrl) differences.push('resource.url');
  if (!Array.isArray(candidate.accepts)) {
    differences.push('accepts');
  } else {
    if (candidate.accepts.length !== terms.accepts.length) differences.push('accepts.length');
    for (let i = 0; i < Math.min(candidate.accepts.length, terms.accepts.length); i++) {
      for (const key of TERM_FIELDS) {
        if (candidate.accepts[i]?.[key] !== terms.accepts[i][key]) differences.push(`accepts[${i}].${key}`);
      }
    }
  }
  return { state: differences.length ? 'MISMATCH' : 'MATCH', differences };
}

/** Observe v2 core challenge fields in a saved response without connecting to the URL. */
export function observeChallenge({ status, url, paymentRequired = null, body = null }) {
  if (status !== null && (!Number.isInteger(status) || status < 100 || status > 599)) {
    throw new TypeError('status must be an HTTP status code or null for no response');
  }
  if (typeof url !== 'string' || !url.trim()) throw new TypeError('url must be the retained request URL');
  if (paymentRequired !== null && typeof paymentRequired !== 'string') throw new TypeError('paymentRequired must be text or null');
  if (body !== null && typeof body !== 'string') throw new TypeError('body must be text or null');
  if (status === null && (paymentRequired !== null || body !== null)) {
    throw new TypeError('a capture without an HTTP response cannot contain response fields');
  }

  let availability = 'OTHER_HTTP';
  if (status === null) availability = 'NO_RESPONSE';
  else if (status === 402) availability = 'HTTP_402';
  else if (status === 401 || status === 403) availability = 'ACCESS_DENIED';

  const header = readHeader(paymentRequired);
  const parsedBody = parseObject(body);
  return {
    schema: 'csoai.x402-challenge-observation/0.1',
    url, status, availability, header,
    body: { state: parsedBody.state },
    resourceUrlMatchesRequest: header.terms ? url === header.terms.resourceUrl : null,
    parity: compareCore(status, header, parsedBody),
  };
}
