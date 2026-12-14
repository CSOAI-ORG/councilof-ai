/**
 * GET /api/fulfill — public fulfillment door is closed.
 *
 * No executable checkout prices. Annual guide fees do not enable fulfilment.
 * A grade is never sold. Verify is free at /gspc-verify.
 * Get measured at /assess. We do not remediate. Empty cells stay empty.
 *
 * @openapi-closed
 */
import { headFromGet } from "./_head";
export const onRequestGet: PagesFunction = async () => {
  return Response.json(
    {
      configured: false,
      payment_available: false,
      public_prices: false,
      public_prices_scope: "executable_checkout_prices",
      annual_membership_guide_prices: true,
      membership_path: "/pilots/agent-authority/membership/",
      message:
        "Checkout fulfilment is not configured. Annual membership guide fees are published at /pilots/agent-authority/membership/; a written scope and invoice must be confirmed separately. A grade is never sold. Verify is free at /gspc-verify.",
    },
    { status: 404 },
  );
};

// HEAD answers what GET answers, with no body (functions/api/_head.ts); without it a HEAD falls
// through to a 404. Ratchet: functions/api/_head.coverage.test.ts.
export const onRequestHead = headFromGet(onRequestGet);
