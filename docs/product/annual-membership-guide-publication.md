# Annual membership guide publication

Date: 14 December 2026. Scope: the membership page at `/pilots/agent-authority/membership/`.

This implementation follows the user's instruction to make the Free, SME and Enterprise annual membership journeys clear and usable. The amounts and limits come from the existing annual offer. The implementation has been reviewed by an assistant; this record is not a newly signed human approval, an accepted customer order or an acceptance of human review capacity.

| Guide | Annual fee | Existing scope |
|---|---:|---|
| Free | £0 | Published records, verification tools, methods and correction routes. No commissioned human review or scheduled recheck. |
| SME | £7,500 | One workflow; up to ten active claims; monthly source checks; named reviewer; up to one hour of exception review per month; baseline and quarterly evidence packs. |
| Enterprise | £40,000 | Up to three workflows and fifty active claims; weekly source checks; named lead; up to four hours of review per month; baseline and monthly evidence packs; receiver onboarding. |

A one-off ten-claim review and one agreed recheck remains a separate written-quote scope. It has no invented fixed price.

Before an annual invoice, confirm eligibility, lawful source access, reviewer capacity, tax treatment, the written deliverables, total fee, dates and renewal or ending terms. Preparing a request neither starts service nor authorises payment or automatic renewal. Individual x402 purchases do not create an annual membership or allocate a human reviewer.

## Gate scope

The shared `scripts/annual-membership-guide-policy.mjs` permits only the two exact annual amounts on this exact membership page, bound to their labels, scope text and invoice/capacity/renewal conditions. Both the brand gate and the price gate use it. It grants no page-wide exception, no new rates and no prices on other pages or machine manifests. The price gate also recognises a standalone amount followed by “per year”, so that spelling is checked explicitly.

Other tier prices and all rank-for-sale, certification and unsupported popularity assertions remain subject to the existing rules. Tests cover altered amounts, cadence, scope, conditions, paths and unrelated prices on the same page.

## Payment state

`/api/checkout` and `/api/fulfill` remain closed with HTTP 404, `configured:false` and `payment_available:false`. Their legacy `public_prices:false` field is explicitly scoped to `executable_checkout_prices`; a separate `annual_membership_guide_prices:true` field describes the displayed guide fees. Neither endpoint is advertised as an executable purchase route.

`annual-membership-billing-draft.json` records the exact billing setup to review after the merchant account is confirmed. Product IDs, price IDs, merchant identity, taxes and automatic renewal are unset. Charging remains disabled. The available human journey prepares the selected scope and an invoice request for the customer to review and send.
