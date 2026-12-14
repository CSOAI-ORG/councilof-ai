import { describe, expect, it } from 'vitest';
import { prepareReviewRequest, REVIEW_MAILBOX } from '../../public/pilots/agent-authority/membership/review-request.js';

const request = (patch = {}) => ({
  service: 'review',
  decision: 'Can we repeat this supplier claim in our customer questionnaire?',
  claims: 'All evidence is current — https://example.org/evidence',
  outcome: 'A dated answer with sources and any open questions.',
  date: '2026-12-21',
  ...patch,
});

describe('a review request preserves the chosen scope before any order', () => {
  it('carries the actual question, sources, outcome and date into the draft', () => {
    const input = request();
    const draft = prepareReviewRequest(input);
    for (const key of ['decision', 'claims', 'outcome', 'date']) expect(draft.body).toContain(input[key]);
    expect(draft.body).toContain('one baseline review and one agreed recheck');
    expect(draft.body).toContain('before I order');
    expect(draft.copyText).toContain(`To: ${REVIEW_MAILBOX}`);
  });

  it('keeps annual recurrence explicit without assuming an approved cadence or fee', () => {
    const draft = prepareReviewRequest(request({ service: 'membership', date: '' }));
    expect(draft.subject).toContain('Annual evidence membership');
    expect(draft.body).toContain('claim limit, recheck dates, reviewer capacity, reports, fees and renewal terms');
    expect(draft.body).toContain('Please suggest an available date.');
    expect(draft.body).not.toMatch(/[£$€]\s?\d|automatically renew|monthly|24.hour|48.hour/i);
  });

  it('keeps ten claims intact and rejects an eleventh rather than silently dropping it', () => {
    const ten = Array.from({ length: 10 }, (_, i) => `Claim ${i + 1} — https://example.org/${i}`).join('\n');
    expect(prepareReviewRequest(request({ claims: ten })).body).toContain(ten);
    expect(() => prepareReviewRequest(request({ claims: ten + '\nEleventh claim' }))).toThrow(/up to ten/);
  });

  it.each([
    ['membership-sme', '£7,500', '10 active claims', 'monthly checks'],
    ['membership-enterprise', '£40,000', '50 active claims', 'weekly checks'],
  ])('carries the selected annual guide for %s without taking an amount from the caller', (service, fee, limit, schedule) => {
    const draft = prepareReviewRequest(request({ service, amount: 1, currency: 'USD' }));
    expect(draft.subject).toContain('scope and invoice request');
    for (const value of [fee, limit, schedule, 'subject to confirmed capacity', 'taxes', 'renewal or ending terms']) {
      expect(draft.body).toContain(value);
    }
    expect(draft.body).toContain('does not allocate a reviewer, start service, authorise a payment or activate automatic renewal');
    expect(draft.body).not.toContain('USD');
  });

  it('preserves fifty Enterprise claims and rejects a fifty-first without truncation', () => {
    const claims = Array.from({ length: 50 }, (_, i) => `Claim ${i + 1} — https://example.org/source/${i}`).join('\n');
    const draft = prepareReviewRequest(request({ service: 'membership-enterprise', claims }));
    expect(draft.copyText).toContain(claims);
    expect(draft.mailto).toBeNull();
    expect(() => prepareReviewRequest(request({ service: 'membership-enterprise', claims: claims + '\nClaim 51' }))).toThrow(/up to 50/);
    expect(() => prepareReviewRequest(request({ service: 'membership-sme', claims }))).toThrow(/up to ten/);
  });

  it('keeps a complete copy when Unicode and long sources cannot fit an email link', () => {
    const claims = 'Évidence 公開 — https://example.org/' + 'x'.repeat(2400);
    const draft = prepareReviewRequest(request({ claims }));
    expect(draft.mailto).toBeNull();
    expect(draft.copyText).toContain(claims);
    expect(draft.copyText).toContain('before I order');
  });

  it('never takes the recipient or subject from submitted fields', () => {
    const draft = prepareReviewRequest(request({
      decision: 'Check this text & subject=Different\nBcc: example@example.org',
      to: 'example@example.org', subject: 'Replacement',
    }));
    if (draft.mailto) {
      const uri = new URL(draft.mailto);
      expect(uri.pathname).toBe(REVIEW_MAILBOX);
      expect(uri.searchParams.get('subject')).toBe(draft.subject);
      expect([...uri.searchParams.keys()]).toEqual(['subject', 'body']);
    }
    expect(draft.copyText).toContain('Check this text & subject=Different');
    expect(draft.subject).toBe('Ten-claim evidence review — scope and quote request');
  });

  it.each(['constructor', '__proto__', '', 'unknown'])('rejects an unknown service %j', service => {
    expect(() => prepareReviewRequest(request({ service }))).toThrow(/choose/);
  });

  it.each(['2026-02-30', 'today', '2026-12-21T12:00:00Z'])('rejects an invalid delivery date %j', date => {
    expect(() => prepareReviewRequest(request({ date }))).toThrow(/date/);
  });

  it.each(['decision', 'claims', 'outcome'])('requires %s', field => {
    expect(() => prepareReviewRequest(request({ [field]: '  ' }))).toThrow(/complete/);
  });

  it('rejects an overlong field and preserves unencodable text in copy recovery', () => {
    expect(() => prepareReviewRequest(request({ decision: 'x'.repeat(501) }))).toThrow(/too long/);
    const draft = prepareReviewRequest(request({ decision: 'Keep this text \ud800 intact' }));
    expect(draft.mailto).toBeNull();
    expect(draft.copyText).toContain('\ud800');
  });
});
