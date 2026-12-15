/**
 * POST /api/checkout — public door is closed.
 *
 * No executable checkout prices. Annual membership guide fees are published
 * separately; they do not enable payment or reserve reviewer capacity.
 * A grade is never sold. Verify is free at /gspc-verify.
 *
 * @openapi-closed
 */
export const onRequestPost: PagesFunction = async () => {
  return Response.json(
    {
      configured: false,
      payment_available: false,
      // Retain the closed-door flag for existing clients; make its scope explicit.
      public_prices: false,
      public_prices_scope: "executable_checkout_prices",
      annual_membership_guide_prices: true,
      membership_path: "/pilots/agent-authority/membership/",
      message:
        "Checkout is not configured. Annual membership guide fees are published at /pilots/agent-authority/membership/; a written scope and invoice must be confirmed separately. A grade is never sold. Verify is free at /gspc-verify.",
    },
    { status: 404 },
  );
};
