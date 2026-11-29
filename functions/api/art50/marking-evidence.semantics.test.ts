import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import { onRequestPost as post, KIND, SURFACE } from "./marking-evidence";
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
        if (rail === "invoice") expect(transport).not.toHaveBeenCalled();
        else expect(response.headers.get("x-payment-response")).toBeTruthy();
      });
    }
  }

  it("preview remains unsigned, carries no card and bypasses signing, settlement and delivery storage", async () => {
    const transport = vi.fn(async () => { throw new Error("unexpected external request"); });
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
    expect(transport).not.toHaveBeenCalled();
    expect(store.get).not.toHaveBeenCalled();
    expect(store.put).not.toHaveBeenCalled();
  });
});
