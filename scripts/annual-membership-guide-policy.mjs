/**
 * Public annual guide exception, 14 December 2026.
 * Implements the user's annual-membership rollout with the existing offer's rates.
 * This is an assistant-reviewed implementation, not a signed human order or a
 * reviewer-capacity acceptance. See docs/product/annual-membership-guide-publication.md.
 *
 * One page, two exact amounts and their stated scopes. Other prices and every
 * rank/certification rule remain gated. No page-wide or near-word exemption.
 */
export const ANNUAL_MEMBERSHIP_GUIDE_PAGE = 'pilots/agent-authority/membership/index.html';
const PLANS = [
  {
    label: 'SME annual membership',
    amount: '£7,500',
    scope: [
      'Annual guide scope for one business workflow.',
      'Up to ten active claims',
      'Monthly checks of the agreed sources',
      'Named reviewer and up to one hour of exception review per month',
      'Baseline and quarterly evidence packs',
    ],
  },
  {
    label: 'Enterprise annual membership',
    amount: '£40,000',
    scope: [
      'Annual guide scope for up to three workflows.',
      'Up to fifty active claims',
      'Weekly checks of the agreed sources',
      'Named lead and up to four hours of review per month',
      'Baseline and monthly evidence packs',
      'Receiver onboarding',
    ],
  },
];
const CAPACITY = 'Eligibility, taxes, source access and reviewer capacity are confirmed before an annual invoice.';
const TERMS = [
  'Annual figures are guide fees for the scopes shown.',
  'The written order confirms what can be delivered, the total fee, tax treatment, dates, reviewer capacity and renewal or ending terms.',
  'Preparing a request does not start a membership or authorise automatic renewal.',
  'Individual x402 calls are separate.',
];

export function guideVisibleText(html) {
  return html.replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi, ' ')
    .replace(/<style\b[^>]*>[\s\S]*?<\/style>/gi, ' ')
    .replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
}

/** `at` binds a brand-gate match to this occurrence, not another price on the page. */
export function isAllowedAnnualGuidePrice(rel, text, amountText, at = undefined) {
  if (rel.replace(/^\//, '') !== ANNUAL_MEMBERSHIP_GUIDE_PAGE) return false;
  const plan = PLANS.find(p => amountText === p.amount || amountText === `${p.amount} per year`);
  if (!plan || !TERMS.every(t => text.includes(t))) return false;
  const price = `${plan.amount} per year`;
  const index = at ?? text.indexOf(price);
  if (index < 0 || text.slice(index, index + price.length) !== price) return false;
  if (!text.slice(0, index).endsWith(`${plan.label} `)) return false;
  const remainder = text.slice(index + price.length);
  const end = remainder.search(/Enterprise annual membership|Annual figures are guide fees/);
  const card = end >= 0 ? remainder.slice(0, end) : remainder;
  return card.startsWith(` ${plan.scope[0]}`) && [...plan.scope, CAPACITY].every(t => card.includes(t));
}
