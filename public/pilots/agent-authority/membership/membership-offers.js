/** Annual guide scopes. A selected guide is not an accepted order or allocated capacity. */
export const ANNUAL_MEMBERSHIP_PLANS = Object.freeze({
  'membership-sme': Object.freeze({
    title: 'SME annual evidence membership',
    guideFeeGBP: 7500,
    maxClaims: 10,
    maxWorkflows: 1,
    schedule: 'monthly',
    reviewer: 'named reviewer',
    reviewHoursPerMonth: 1,
    reviewKind: 'exception review',
    reports: 'baseline and quarterly evidence packs',
    receiverOnboarding: false,
  }),
  'membership-enterprise': Object.freeze({
    title: 'Enterprise annual evidence membership',
    guideFeeGBP: 40000,
    maxClaims: 50,
    maxWorkflows: 3,
    schedule: 'weekly',
    reviewer: 'named lead',
    reviewHoursPerMonth: 4,
    reviewKind: 'review',
    reports: 'baseline and monthly evidence packs',
    receiverOnboarding: true,
  }),
});

export function annualMembershipPlan(service) {
  return Object.hasOwn(ANNUAL_MEMBERSHIP_PLANS, service) ? ANNUAL_MEMBERSHIP_PLANS[service] : null;
}

export function formatAnnualGuideFee(plan) {
  return new Intl.NumberFormat('en-GB', { style: 'currency', currency: 'GBP', maximumFractionDigits: 0 }).format(plan.guideFeeGBP);
}

export function membershipGuideLines(plan) {
  return [
    `Annual guide fee: ${formatAnnualGuideFee(plan)} per year. Tax treatment is confirmed in the written order.`,
    `Requested scope: up to ${plan.maxClaims} active claims across ${plan.maxWorkflows} workflow${plan.maxWorkflows === 1 ? '' : 's'}, with ${plan.schedule} checks.`,
    `Human review scope: ${plan.reviewer}; up to ${plan.reviewHoursPerMonth} hour${plan.reviewHoursPerMonth === 1 ? '' : 's'} of ${plan.reviewKind} per month, subject to confirmed capacity.`,
    `Reporting: ${plan.reports}${plan.receiverOnboarding ? '; receiver onboarding' : ''}.`,
    'Please confirm eligibility, source access, reviewer capacity, taxes and renewal or ending terms before issuing the annual invoice.',
    'This request does not allocate a reviewer, start service, authorise a payment or activate automatic renewal. Individual x402 calls are separate.',
  ];
}
