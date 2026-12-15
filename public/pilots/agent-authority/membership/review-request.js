/** A local request draft. Preparing it performs no network or storage operation. */
import { annualMembershipPlan, membershipGuideLines } from './membership-offers.js?v=41897307c316efc1f96366040006be695378e0a5d7d44b2e62ef6f23e26ac3ea';
export const REVIEW_MAILBOX = 'contact@csoai.org';
const SERVICES = {
  review: 'Ten-claim evidence review',
  membership: 'Annual evidence membership',
  'membership-sme': 'SME annual evidence membership',
  'membership-enterprise': 'Enterprise annual evidence membership',
};

function field(value, label, max, required = true) {
  if (typeof value !== 'string') throw new Error(`Please complete ${label}.`);
  const text = value.trim();
  if (required && !text) throw new Error(`Please complete ${label}.`);
  if (text.length > max) throw new Error(`${label} is too long. Please use the stated limit.`);
  return text;
}

export function prepareReviewRequest(input) {
  if (!Object.hasOwn(SERVICES, input.service)) throw new Error('Please choose a review or annual membership.');
  const plan = annualMembershipPlan(input.service);
  const claimLimit = plan?.maxClaims || 10;
  const organisation = field(input.organisation, 'the commissioning organisation or project sponsor', 300);
  const decision = field(input.decision, 'the decision', 500);
  const claims = field(input.claims, 'the claims and public sources', claimLimit === 50 ? 15000 : 3000);
  if (claims.split(/\r?\n/).filter(line => line.trim()).length > claimLimit) {
    throw new Error(`Please list up to ${claimLimit === 10 ? 'ten' : claimLimit} claims, one per line.`);
  }
  const outcome = field(input.outcome, 'a useful outcome', 700);
  const recipient = field(input.recipient, 'the receiving team or role', 300);
  const acceptance = field(input.acceptance, 'the recipient acceptance criteria', 1000);
  const recheck = field(input.recheck ?? '', 'the proposed first recheck', 300, false);
  const date = field(input.date, 'the preferred delivery date', 10, false);
  if (date && (!/^\d{4}-\d{2}-\d{2}$/.test(date) || !Number.isFinite(Date.parse(date)) ||
      new Date(date).toISOString().slice(0, 10) !== date)) {
    throw new Error('Please choose a valid delivery date.');
  }
  const subject = `${SERVICES[input.service]} — scope and ${plan ? 'invoice' : 'quote'} request`;
  const body = [
    SERVICES[input.service], '', 'Commissioning organisation or project sponsor', organisation,
    '', 'The decision or workflow', decision,
    '', 'Claims and public sources', claims,
    '', 'What would make this useful', outcome,
    '', 'Receiving team or role', recipient,
    '', 'Proposed recipient acceptance criteria', acceptance,
    '', 'Preferred first delivery', date || 'Please suggest an available date.',
    '', 'Proposed first recheck — date or trigger to agree', recheck || 'Please propose a first recheck date or trigger.',
    'These are proposed arrangements. No recipient acceptance or scheduled check is recorded by this request.',
    '', ...(plan ? membershipGuideLines(plan) : [input.service === 'membership'
      ? 'Please propose an annual scope with the claim limit, recheck dates, reviewer capacity, reports, fees and renewal terms.'
      : 'Please quote for up to ten claims, one baseline review and one agreed recheck, with a report, source references and open questions.']),
    'Please confirm the scope, total fee, tax treatment, delivery date, recipient acceptance criteria, first recheck and review arrangements in writing before I order.',
    'I will keep private records out of this initial request.',
  ].join('\n');
  const copyText = `To: ${REVIEW_MAILBOX}\nSubject: ${subject}\n\n${body}`;
  let mailto = null;
  try {
    const link = `mailto:${REVIEW_MAILBOX}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body.replace(/\r\n|\r|\n/g, '\r\n'))}`;
    if (link.length <= 1800) mailto = link;
  } catch { /* The complete draft remains available to copy or download. */ }
  // A long request still has an email handoff. This link contains only the fixed
  // subject; the page must tell the buyer to paste or attach the complete draft.
  const composeMailto = `mailto:${REVIEW_MAILBOX}?subject=${encodeURIComponent(subject)}`;
  return { subject, body, copyText, mailto, composeMailto };
}
