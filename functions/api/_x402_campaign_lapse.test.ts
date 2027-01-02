import { describe, expect, it } from "vitest";
import { X402_LAUNCH_CAMPAIGN, x402Accepts, type X402Env } from "./_x402";
import { resolvePriceUsd, usdToAtomic } from "./_skus";

/**
 * WHAT HAPPENS WHEN THE LAUNCH CAMPAIGN LAPSES.
 *
 * `X402_LAUNCH_CAMPAIGN` (id csoai-launch-30d-20260911) prices six existing-data doors at
 * $0.02. Ruling #16 extended its `ends_at` to 2027-01-11T00:00:00Z so the standard amount
 * could apply once the paid route had been proven with a stranger. /api/revenue now records
 * four distinct non-self payers and five non-zero settlements, so the lapse is live
 * business: on that date three doors change price by between 5-fold and 12,500-fold with no
 * deploy and no code change.
 *
 * A price change nobody has seen the arithmetic for is a surprise, and a surprise on the
 * only surface that takes money is the expensive kind. This test pins what each door
 * charges on either side of `ends_at`, using the production builder and its own injectable
 * clock (`X402_PROMO_NOW`), so the table in docs/research/x402-campaign-lapse.md cannot
 * drift from the code that serves the challenge.
 *
 * It asserts arithmetic, never a price: every expected figure is derived from `_skus.ts`
 * at run time. Changing a band changes this test's expectations with it, which is the point
 * — it guards the LAPSE MECHANISM, not any particular amount.
 */

/** Minimal env: a payTo so the challenge is well-formed, plus the injectable clock. */
const envAt = (iso: string): X402Env =>
  ({
    X402_PAY_TO: "0x212686404A7D1E1fD88F35eD6200c3aF7A78ae31",
    X402_PROMO_NOW: iso,
  }) as unknown as X402Env;

const BEFORE = "2027-01-10T23:59:59Z"; // the last second the campaign is live
const AFTER = "2027-01-11T00:00:01Z"; // one second after it lapses

/** The six doors the campaign discounts, as PROMO_EXISTING_DATA lists them. */
const PROMO: [string, string][] = [
  ["issuance", "reserve"],
  ["request_attestation", "per_request"],
  ["receipts_batch", "per_batch"],
  ["art50_marking_evidence", "pack"],
  ["provider_diff_feed", "history_batch"],
  ["evidence_bundle", "bundle"],
];

/** Doors the campaign never touched; they must not move on the date. */
const NON_PROMO: [string, string][] = [
  ["coverage_evidence", "per_request"],
  ["witness_hash", "per_digest"],
];

const only = (env: X402Env, skuId: string, tier: string) =>
  x402Accepts(env, `https://councilof.ai/api/${skuId}`, { skuId, tier })[0];

describe("x402 launch campaign: the 11 January 2027 lapse", () => {
  it("ends_at is the date ruling #16 set, so the lapse is dated by the code not by prose", () => {
    expect(X402_LAUNCH_CAMPAIGN.ends_at).toBe("2027-01-11T00:00:00Z");
    expect(X402_LAUNCH_CAMPAIGN.id).toBe("csoai-launch-30d-20260911");
  });

  it.each(PROMO)("%s:%s charges the campaign amount until the last second", (skuId, tier) => {
    const a = only(envAt(BEFORE), skuId, tier);
    const standard = usdToAtomic(resolvePriceUsd(skuId, tier));
    // A campaign that offers the standard price is not a campaign: those doors say STANDARD.
    const discounted = standard !== X402_LAUNCH_CAMPAIGN.amount_atomic;
    expect(a.maxAmountRequired).toBe(
      discounted ? X402_LAUNCH_CAMPAIGN.amount_atomic : standard,
    );
    expect(a.csoaiPricing?.pricing_basis).toBe(discounted ? "PROMO_EXISTING_DATA" : "STANDARD");
    // The standard amount is published in the challenge throughout, so no buyer is surprised.
    expect(a.csoaiPricing?.normal_amount_atomic).toBe(standard);
  });

  it.each(PROMO)("%s:%s charges its standard amount once the campaign has lapsed", (skuId, tier) => {
    const a = only(envAt(AFTER), skuId, tier);
    const standard = usdToAtomic(resolvePriceUsd(skuId, tier));
    expect(a.maxAmountRequired).toBe(standard);
    expect(a.amount).toBe(standard);
    expect(a.csoaiPricing?.pricing_basis).toBe("STANDARD");
    expect(a.csoaiPricing?.campaign_id).toBeNull();
    expect(a.csoaiPricing?.offered_amount_atomic).toBe(standard);
  });

  it.each(NON_PROMO)("%s:%s does not move on the date", (skuId, tier) => {
    const before = only(envAt(BEFORE), skuId, tier);
    const after = only(envAt(AFTER), skuId, tier);
    expect(after.maxAmountRequired).toBe(before.maxAmountRequired);
    expect(after.csoaiPricing?.pricing_basis).toBe("STANDARD");
  });

  it("the challenge stays well-formed after the lapse, so a stdlib client can still pay", () => {
    for (const [skuId, tier] of PROMO) {
      const a = only(envAt(AFTER), skuId, tier);
      expect(a.scheme).toBe("exact");
      expect(a.network).toBe("eip155:8453");
      expect(a.payTo).toBeTruthy();
      expect(a.resource).toContain("https://councilof.ai/api/");
      expect(Number(a.maxAmountRequired)).toBeGreaterThan(0);
      expect(a.maxTimeoutSeconds).toBe(300);
      expect(a.extra).toMatchObject({ decimals: 6, symbol: "USDC" });
    }
  });

  it("prints the lapse table, so the arithmetic is in the run log and not only in a document", () => {
    const rows = PROMO.map(([skuId, tier]) => {
      const b = Number(only(envAt(BEFORE), skuId, tier).maxAmountRequired);
      const a = Number(only(envAt(AFTER), skuId, tier).maxAmountRequired);
      return { door: `${skuId}:${tier}`, before_usd: b / 1e6, after_usd: a / 1e6, factor: b ? a / b : null };
    });
    for (const r of rows) {
      // eslint-disable-next-line no-console
      console.log(
        `  ${r.door.padEnd(38)} $${r.before_usd.toFixed(2).padStart(8)} -> $${r.after_usd
          .toFixed(2)
          .padStart(8)}   x${r.factor}`,
      );
    }
    expect(rows.filter((r) => (r.factor ?? 1) > 1).length).toBeGreaterThan(0);
  });
});
