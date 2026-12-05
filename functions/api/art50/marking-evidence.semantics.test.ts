import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import { onRequestGet as get, onRequestPost as post, KIND, SURFACE } from "./marking-evidence";
import { verifyLeaf } from "../../_lib/cardSign";

const PNG = new Uint8Array(readFileSync(resolve(__dirname, "../../../fixtures/c2pa/c2pa-rs-libpng-test.png")));
const ORIGIN = "https://councilof.ai/api/art50/marking-evidence";
const LEGACY_CLAIM = /independently signed|timestamped measurement/i;
const request = (query: string, env: Record<string, unknown> = {}, headers: Record<string, string> = {}) =>
  ({ request: new Request(ORIGIN + query, { method: "POST", headers: { "content-type": "image/png", ...headers }, body: PNG }), env, params: {} }) as never;

afterEach(() => vi.unstubAllGlobals());

async function testKey() {
  const key = await crypto.subtle.generateKey({ name: "Ed25519" }, true, ["sign", "verify"]) as CryptoKeyPair;
  const privateBytes = new Uint8Array(await crypto.subtle.exportKey("pkcs8", key.privateKey));
  const publicBytes = new Uint8Array(await crypto.subtle.exportKey("raw", key.publicKey));
  return {
    pkcs8: btoa(String.fromCharCode(...privateBytes)),
    publicHex: [...publicBytes].map(b => b.toString(16).padStart(2, "0")).join(""),
  };
}

describe("Article50 observations, record signature and timestamp meaning", () => {
  it("no-input discovery reports a pack's signature state without making a paid request", async () => {
    const transport = vi.fn(async () => { throw new Error("unexpected external request"); });
    vi.stubGlobal("fetch", transport);
    const store = { get: vi.fn(), put: vi.fn() };
    const response = await get({ request: new Request(ORIGIN), env: { REVENUE_KV: store }, params: {} } as never);
    expect(response.status).toBe(402);
    const body = await response.json();
    const description = body.resource.description;
    expect(body.x402Version).toBe(2);
    expect(description).toContain("one evidence pack");
    expect(description).toContain("The response explicitly reports its signature state.");
    expect(description).toContain("Free unsigned preview");
    expect(description).toContain("NOT_DETECTED (not proof the output is unmarked)");
    expect(description).toContain("UNCHECKABLE");
    expect(description).not.toMatch(/one signed pack|independently signed|timestamped measurement/i);
    expect(body.accepts[0].description).toBe(description);
    expect(body.accepts[0].csoai_pricing.sku_id).toBe("art50_marking_evidence");
    expect(transport).not.toHaveBeenCalled();
    expect(store.get).not.toHaveBeenCalled();
    expect(store.put).not.toHaveBeenCalled();
  });

  it("generated discovery preserves the returned-record signature boundary", () => {
    const spec = JSON.parse(readFileSync(resolve(__dirname, "../../../public/openapi.json"), "utf8"));
    const operation = spec.paths["/api/art50/marking-evidence"].get;
    const boundary = "The response explicitly reports its signature state.";
    expect(operation.description).toContain(boundary);
    expect(operation.description).toContain("Free unsigned preview");
    expect(operation.description).not.toMatch(/one signed pack|Paid signed card|independently signed|timestamped measurement/i);
    expect(operation.responses["200"].description).toContain(boundary);
    expect(operation.responses["402"].content["application/json"].example.resource.description).toContain(boundary);
  });

  for (const rail of ["invoice", "x402"] as const) {
    for (const hasKey of [false, true]) {
      it(`${rail}: ${hasKey ? "signed" : "unsigned"} record never claims independent measurement or timestamp verification`, async () => {
        const key = hasKey ? await testKey() : null;
        let settlements = 0;
        const transport = vi.fn(async (input: string | URL | Request) => {
          const u = new URL(input instanceof Request ? input.url : String(input));
          if (rail !== "x402" || u.origin !== "https://facilitator.example") throw new Error("unexpected external request");
          if (u.pathname.endsWith("/verify")) return new Response(JSON.stringify({ isValid: true }));
          if (u.pathname.endsWith("/settle")) {
            settlements++;
            return new Response(JSON.stringify({ success: true, transaction: "0xsemanticfixture", network: "base", payer: "0xfixture" }));
          }
          throw new Error("unexpected facilitator route");
        });
        vi.stubGlobal("fetch", transport);
        const env = {
          ...(key ? { BOARD_SIGN_KEY_PKCS8_B64: key.pkcs8 } : {}),
          ...(rail === "x402" ? { X402_FACILITATOR_URL: "https://facilitator.example" } : {}),
        };
        const headers = rail === "x402" ? {
          "x-payment": btoa(JSON.stringify({ x402Version: 1, scheme: "exact", network: "base", payload: {} })),
        } : {};
        const response = await post(request(rail === "invoice" ? "?invoice=gbp&commissioned_by=Fixture" : "", env, headers));
        expect(response.status).toBe(200);
        const body = await response.json();
        expect(body).toMatchObject({ schema: KIND, signed: hasKey, mode: rail === "invoice" ? "invoice-gbp" : "x402" });
        expect(body.card.surface).toBe(SURFACE);
        expect(body.card.payload.attests).toMatch(/observations.*checked\[\].*reported fetched_at/);
        expect(body.card.payload.attests).toMatch(/signature and root inclusion require separate checks/);
        expect(body.card.payload.attests).not.toMatch(LEGACY_CLAIM);
        expect(body.note).toMatch(/reported fetched_at/);
        expect(body.note).toMatch(/signed field reports whether this record carries a signature/);
        expect(body.note).toMatch(/does not establish independent observation, signer identity, or an independently verified timestamp/);
        expect(body.note).toMatch(/Root inclusion requires separate evidence/);
        expect(body.note).not.toMatch(LEGACY_CLAIM);
        expect(body.card.payload.fetched_at).toBe(body.card.as_of);
        expect(body.card.unmeasured).toContain("root_inclusion");
        expect(body.bytes).toBeLessThanOrEqual(3072);
        expect(settlements).toBe(rail === "x402" ? 1 : 0);
        if (key) {
          expect(body.unsigned_reason).toBeNull();
          expect(await verifyLeaf(body.card.payload, body.card.sha256, body.card.sig_ed25519, key.publicHex)).toEqual({ sha_ok: true, sig_ok: true });
          const changed = { ...body.card.payload, attests: body.card.payload.attests + " changed" };
          expect((await verifyLeaf(changed, body.card.sha256, body.card.sig_ed25519, key.publicHex)).sha_ok).toBe(false);
        } else {
          expect(body.card.sig_ed25519).toBeNull();
          expect(body.unsigned_reason).toMatch(/no signing key/);
          expect(body.card.unmeasured).toContain("sig_ed25519");
        }
        if (rail === "invoice") {
          const hosts = transport.mock.calls.map(([input]) => new URL(input instanceof Request ? input.url : String(input)).hostname);
          expect(hosts.length).toBeGreaterThan(0);
          expect(hosts.every(host => ["publications.europa.eu", "api.github.com", "api.oecd.ai", "laws.e-gov.go.jp"].includes(host))).toBe(true);
          expect(hosts).not.toContain("facilitator.example");
        }
        else expect(response.headers.get("x-payment-response")).toBeTruthy();
      });
    }
  }

  it("preview remains unsigned, carries no card and bypasses signing, settlement and delivery storage", async () => {
    const transport = vi.fn(async (_input: RequestInfo | URL) => { throw new Error("publisher unavailable"); });
    vi.stubGlobal("fetch", transport);
    const store = { get: vi.fn(), put: vi.fn() };
    const response = await post(request("?preview=1", { BOARD_SIGN_KEY_PKCS8_B64: "intentionally-invalid-unused-key", REVENUE_KV: store }));
    expect(response.status).toBe(200);
    const body = await response.json();
    expect(body).toMatchObject({ schema: KIND, mode: "preview", signed: false });
    expect(body.card).toBeUndefined();
    expect(body.measurement.checked.length).toBeGreaterThan(0);
    expect(body.note).toMatch(/unsigned observations/i);
    expect(body.note).not.toMatch(LEGACY_CLAIM);
    const origins = transport.mock.calls.map(([input]) => new URL(input instanceof Request ? input.url : String(input)).origin);
    expect(origins.length).toBeGreaterThan(0);
    expect(origins.every(origin => ["https://publications.europa.eu", "https://api.github.com", "https://api.oecd.ai", "https://laws.e-gov.go.jp"].includes(origin))).toBe(true);
    expect(body.law.regulatory_context.official_at_use.current_source_claim).toBe("HOLD_UNCONFIRMED");
    expect(store.get).not.toHaveBeenCalled();
    expect(store.put).not.toHaveBeenCalled();
  });
});
