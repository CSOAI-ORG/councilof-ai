import { describe, expect, it } from 'vitest';
import { prepareReviewRequest, REVIEW_MAILBOX } from '../../public/pilots/agent-authority/membership/review-request.js';

const request = (patch = {}) => ({
  service: 'review',
  organisation: 'Example project sponsor — https://example.org',
  decision: 'Can we repeat this supplier claim in our customer questionnaire?',
  claims: 'All evidence is current — https://example.org/evidence',
  outcome: 'A dated answer with sources and any open questions.',
  recipient: 'Procurement review team',
  acceptance: 'Every agreed claim has a dated source, a finding and any open questions in the report.',
  recheck: 'The next supplier release, subject to written agreement.',
  date: '2026-12-21',
  ...patch,
});

describe('a review request preserves the chosen scope before any order', () => {
  it('carries the actual question, sources, outcome and date into the draft', () => {
    const input = request();
    const draft = prepareReviewRequest(input);
    for (const key of ['organisation', 'decision', 'claims', 'outcome', 'recipient', 'acceptance', 'date', 'recheck']) expect(draft.body).toContain(input[key]);
    expect(draft.body).toContain('one baseline review and one agreed recheck');
    expect(draft.body).toContain('before I order');
    expect(draft.copyText).toContain(`To: ${REVIEW_MAILBOX}`);
    expect(draft.body).toContain('No recipient acceptance or scheduled check is recorded by this request.');
  });

  it.each(['2027-01-15', 'When the named supplier publishes its next release'])('retains a proposed recheck %j without treating it as agreed', recheck => {
    const draft = prepareReviewRequest(request({ recheck }));
    expect(draft.body).toContain('Proposed first recheck — date or trigger to agree\n' + recheck);
    expect(draft.body).toContain('in writing before I order');
  });

  it('leaves an unspecified recheck for agreement instead of inventing a date', () => {
    const draft = prepareReviewRequest(request({ recheck: undefined }));
    expect(draft.body).toContain('Please propose a first recheck date or trigger.');
    expect(draft.body).toContain('No recipient acceptance or scheduled check is recorded');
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

  it.each(['membership-sme', 'membership-enterprise'])('keeps an email handoff for an ordinary %s request without truncating it', service => {
    const input = request({ service });
    const draft = prepareReviewRequest(input);
    expect(draft.mailto).toBeNull();
    const email = new URL(draft.composeMailto);
    expect(email.protocol).toBe('mailto:');
    expect(email.pathname).toBe(REVIEW_MAILBOX);
    expect([...email.searchParams.keys()]).toEqual(['subject']);
    expect(email.searchParams.get('subject')).toBe(draft.subject);
    expect(draft.composeMailto.length).toBeLessThanOrEqual(1800);
    for (const key of ['organisation', 'decision', 'claims', 'outcome', 'recipient', 'acceptance', 'date', 'recheck']) {
      expect(draft.copyText).toContain(input[key]);
    }
    expect(draft.copyText).toContain('does not allocate a reviewer, start service, authorise a payment or activate automatic renewal');
  });

  it('keeps the complete body in the email link when the request fits', () => {
    const draft = prepareReviewRequest(request({
      organisation: 'Example Ltd', decision: 'Supplier review', claims: 'Claim — https://example.org',
      outcome: 'Dated report', recipient: 'Review team', acceptance: 'Source and finding per claim.', date: '', recheck: '',
    }));
    expect(draft.mailto).not.toBeNull();
    const email = new URL(draft.mailto!);
    expect(email.pathname).toBe(REVIEW_MAILBOX);
    expect(email.searchParams.get('body')).toBe(draft.body.replace(/\n/g, '\r\n'));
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
    for (const value of ['Example project sponsor', 'Procurement review team', 'Proposed recipient acceptance criteria', 'The next supplier release']) {
      expect(draft.body).toContain(value);
    }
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

  it.each(['organisation', 'decision', 'claims', 'outcome', 'recipient', 'acceptance'])('requires %s', field => {
    expect(() => prepareReviewRequest(request({ [field]: '  ' }))).toThrow(/complete/);
  });

  it.each([['organisation', 300], ['recipient', 300], ['acceptance', 1000], ['recheck', 300]])('rejects overlong %s rather than truncating the scope', (field, limit) => {
    expect(() => prepareReviewRequest(request({ [field]: 'x'.repeat(Number(limit) + 1) }))).toThrow(/too long/);
  });

  it('rejects an overlong field and preserves unencodable text in copy recovery', () => {
    expect(() => prepareReviewRequest(request({ decision: 'x'.repeat(501) }))).toThrow(/too long/);
    const draft = prepareReviewRequest(request({ decision: 'Keep this text \ud800 intact' }));
    expect(draft.mailto).toBeNull();
    expect(draft.copyText).toContain('\ud800');
    expect(new URL(draft.composeMailto).pathname).toBe(REVIEW_MAILBOX);
    expect(new URL(draft.composeMailto).searchParams.has('body')).toBe(false);
  });
});
