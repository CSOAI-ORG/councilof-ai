import { describe, expect, it } from "vitest";
import { invoiceHandoff, recordInvoiceRequest, INVOICE_CONTACT } from "./_invoice_handoff";

describe("invoice handoff — a quotation that stores nothing must say so", () => {
  // Three endpoints answer invoice=gbp with a reference derived by hashing the request. For most
  // of 2026 they persisted nothing and /api/lead answered {"bound":false}, so there was no store
  // to persist into. The old wording, "CSOAI LTD issues the invoice against this reference",
  // reads to a buyer as "they know I asked" — and nobody did. The lost thing is a customer.
  // LEADS is bound now (see the next describe), but this branch is still reached whenever the
  // binding is absent or the write faults, and it must keep telling the buyer the truth.
  const h = invoiceHandoff("CSOAI-EB-ABC123", "evidence bundle for dora");

  it("states plainly that the request was not recorded", () => {
    expect(h.recorded).toBe(false);
    expect(h.recorded_note).toMatch(/not recorded/i);
    // and it must not imply someone will act without the buyer doing anything
    expect(h.you_must_send_this).toMatch(/email/i);
  });

  it("says the reference is derived, not stored — asking twice tells nobody twice", () => {
    expect(h.recorded_note).toMatch(/derived/i);
    expect(invoiceHandoff("CSOAI-EB-ABC123", "evidence bundle for dora").mailto).toBe(h.mailto);
  });

  it("makes the buyer's next step one action, carrying the reference", () => {
    expect(h.mailto.startsWith(`mailto:${INVOICE_CONTACT}?`)).toBe(true);
    expect(decodeURIComponent(h.mailto)).toContain("CSOAI-EB-ABC123");
    expect(decodeURIComponent(h.mailto)).toContain("evidence bundle for dora");
  });

  it("never quotes an amount — the owner invoices, the Function does not price", () => {
    expect(JSON.stringify(h)).not.toMatch(/[£$]\s?\d/);
    expect(JSON.stringify(h)).not.toMatch(/\b\d+(\.\d+)?\s?(gbp|usd|usdc)\b/i);
  });

  it("routes to the estate address and no other", () => {
    expect(INVOICE_CONTACT).toBe("contact@csoai.org");
    expect(h.contact).toBe(INVOICE_CONTACT);
  });
});

describe("invoice handoff — once a store is bound, the claim flips on the WRITE not on a guess", () => {
  // LEADS is bound in wrangler.jsonc and GET /api/lead answered {"bound":true} on 2026-12-31, so
  // the standing "nothing is recorded" wording had become false. These assert the honesty rule
  // both ways: a record is claimed only when the put was confirmed.
  it("claims a record when the write was confirmed", () => {
    const h = invoiceHandoff("CSOAI-EB-ABC123", "evidence bundle for dora", true);
    expect(h.recorded).toBe(true);
    expect(h.recorded_note).toMatch(/IS recorded/i);
    expect(h.recorded_note).not.toMatch(/not recorded/i);
    // it must not promise a reply nobody configured
    expect(h.recorded_note).toMatch(/no notification is configured/i);
  });

  it("still quotes no amount on the recorded branch", () => {
    const h = invoiceHandoff("CSOAI-EB-ABC123", "evidence bundle for dora", true);
    expect(JSON.stringify(h)).not.toMatch(/[£$]\s?\d/);
    expect(JSON.stringify(h)).not.toMatch(/\b\d+(\.\d+)?\s?(gbp|usd|usdc)\b/i);
  });

  it("keeps the unrecorded wording when nothing was written", () => {
    expect(invoiceHandoff("R", "thing", false).recorded).toBe(false);
    expect(invoiceHandoff("R", "thing").recorded).toBe(false); // default stays the safe one
  });
});

describe("recordInvoiceRequest — what reaches the store, and what never does", () => {
  const fakeKv = () => {
    const map = new Map<string, string>();
    return {
      map,
      kv: {
        get: async (k: string) => map.get(k) ?? null,
        put: async (k: string, v: string) => void map.set(k, v),
      } as unknown as Parameters<typeof recordInvoiceRequest>[0],
    };
  };
  const req = {
    reference: "provider-diff/acme/2026-12-13",
    sku: "provider_diff_feed",
    what: "provider document diff feed",
    commissioned_by: "acme",
  };

  it("reports false when no namespace is bound, so the response cannot claim a record", async () => {
    expect(await recordInvoiceRequest(undefined, req)).toBe(false);
  });

  it("writes one record and confirms it", async () => {
    const { map, kv } = fakeKv();
    expect(await recordInvoiceRequest(kv, req)).toBe(true);
    expect(map.size).toBe(1);
    const rec = JSON.parse([...map.values()][0]);
    expect(rec.kind).toBe("invoice-request");
    expect(rec.reference).toBe(req.reference);
    expect(rec.sku).toBe(req.sku);
    expect(rec.commissioned_by).toBe("acme");
  });

  it("is keyed by the reference, so a reload or a crawler updates one record", async () => {
    const { map, kv } = fakeKv();
    await recordInvoiceRequest(kv, req);
    await recordInvoiceRequest(kv, req);
    await recordInvoiceRequest(kv, req);
    expect(map.size).toBe(1);
    expect([...map.keys()][0].startsWith("lead:invoice:")).toBe(true);
  });

  it("preserves first_seen across repeats, so the owner sees when interest started", async () => {
    const { map, kv } = fakeKv();
    await recordInvoiceRequest(kv, req);
    const first = JSON.parse([...map.values()][0]).first_seen;
    await new Promise((r) => setTimeout(r, 5));
    await recordInvoiceRequest(kv, req);
    const again = JSON.parse([...map.values()][0]);
    expect(again.first_seen).toBe(first);
    expect(again.last_seen >= first).toBe(true);
  });

  it("stores only what the buyer supplied — a quotation is not a reason to log people", async () => {
    const { map, kv } = fakeKv();
    await recordInvoiceRequest(kv, req);
    const keys = Object.keys(JSON.parse([...map.values()][0]));
    for (const forbidden of ["ip", "cf_connecting_ip", "user_agent", "ua", "headers", "country"]) {
      expect(keys).not.toContain(forbidden);
    }
  });

  it("never throws when the store faults — a buyer must not get an error page", async () => {
    const broken = {
      get: async () => { throw new Error("kv down"); },
      put: async () => { throw new Error("kv down"); },
    } as unknown as Parameters<typeof recordInvoiceRequest>[0];
    expect(await recordInvoiceRequest(broken, req)).toBe(false);
  });

  it("survives an unreadable prior record rather than dropping the new one", async () => {
    const { map, kv } = fakeKv();
    await recordInvoiceRequest(kv, req);
    const key = [...map.keys()][0];
    map.set(key, "{not json");
    expect(await recordInvoiceRequest(kv, req)).toBe(true);
    expect(JSON.parse(map.get(key)!).reference).toBe(req.reference);
  });
});
