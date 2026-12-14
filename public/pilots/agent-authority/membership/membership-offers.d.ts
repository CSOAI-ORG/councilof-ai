export interface AnnualMembershipPlan {
  readonly title: string;
  readonly guideFeeGBP: number;
  readonly maxClaims: number;
  readonly maxWorkflows: number;
  readonly schedule: string;
  readonly reviewer: string;
  readonly reviewHoursPerMonth: number;
  readonly reviewKind: string;
  readonly reports: string;
  readonly receiverOnboarding: boolean;
}
export const ANNUAL_MEMBERSHIP_PLANS: Readonly<Record<'membership-sme' | 'membership-enterprise', AnnualMembershipPlan>>;
export function annualMembershipPlan(service: string): AnnualMembershipPlan | null;
export function formatAnnualGuideFee(plan: AnnualMembershipPlan): string;
export function membershipGuideLines(plan: AnnualMembershipPlan): string[];
