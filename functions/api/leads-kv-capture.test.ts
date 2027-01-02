import { describe, expect, it } from "vitest";
import { recordInvoiceHandoff } from "./_invoice_handoff";
import { onRequestGet as contactGet, onRequestPost as contactPost } from "./contact";

describe("Surgical LEADS KV capture — /api/contact GET+POST and GBP invoice handoff persistence", () => {
  it("recordInvoiceHandoff writes invoice:<iso>:<ref> into LEADS KV when bound and never leaks a price", async () => {
    const saved: Record<string, string> = {};
    const mockLeads = {
      async put(k: string, v: string) {
        saved[k] = v;
      },
    };
    const h = await recordInvoiceHandoff("CSOAI-EB-998877665544", "evidence bundle for dora", "Acme Bank plc", mockLeads);
    expect(h.recorded).toBe(true);
    expect(Object.keys(saved)).toHaveLength(1);
    expect(Object.keys(saved)[0]).toMatch(/^invoice:.*:CSOAI-EB-998877665544$/);
    const stored = JSON.parse(Object.values(saved)[0]);
    expect(stored.commissioned_by).toBe("Acme Bank plc");
    expect(JSON.stringify(h)).not.toMatch(/[£$€]\s?\d/);
  });

  it("GET /api/contact reports {bound:true} instead of 404 and POST /api/contact stores enquiries in LEADS KV", async () => {
    const saved: Record<string, string> = {};
    const mockLeads = {
      async put(k: string, v: string) {
        saved[k] = v;
      },
    } as unknown as KVNamespace;

    const getRes = await (contactGet as unknown as (c: unknown) => Promise<Response>)({
      request: new Request("https://councilof.ai/api/contact"),
      env: { LEADS: mockLeads },
    });
    expect(getRes.status).toBe(200);
    expect(await getRes.json()).toEqual({ bound: true });

    const postRes = await (contactPost as unknown as (c: unknown) => Promise<Response>)({
      request: new Request("https://councilof.ai/api/contact", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          kind: "membership_enquiry",
          name: "Example Regulated Deployer Ltd",
          email: "procurement@example-deployer.co.uk",
          subject: "Annual Evidence Membership request (membership-enterprise)",
          message: "Scope request for 3 workflows under DORA.",
        }),
      }),
      env: { LEADS: mockLeads },
    });
    expect(postRes.status).toBe(200);
    expect(await postRes.json()).toEqual({ ok: true, stored: true });
    expect(Object.keys(saved)).toHaveLength(1);
    expect(JSON.parse(Object.values(saved)[0]).kind).toBe("membership_enquiry");
  });
});
