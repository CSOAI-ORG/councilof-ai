import { afterEach, describe, expect, it, vi } from "vitest";
import policy from "../../public/mechanism/oecd-ai-policy-observation.json";
import frozen from "../../public/interop/frozen-provision-hashes.json";
import { canonicalBytes, sha256Hex } from "../_lib/cardSign";
import { onRequestPost as assess } from "./assess";
import { onRequestPost as detect } from "./detect";

import published from "../../public/.well-known/did.json";
vi.mock("../../public/.well-known/did.json", () => ({
  default: { verificationMethod: [{ id: "did:web:csoai.org#board-attestation-1", publicKeyJwk: { x: "" } }] },
}));
const official = "https://publications.europa.eu/resource/cellar/fixture";
const report = JSON.stringify({
  schema: "csoai.frozen-live-comparison/1", corpus_root: frozen.corpus_root,
  normaliser_version: frozen.normaliser_version, observed_at: "2026-01-01T00:00:00Z",
  documents: { "32024R1689": { notice: { source_url: official, etag: '"observed"' } } },
  by_provision: Object.fromEntries(Object.entries(frozen.anchors).map(([id, frozen_sha256]) =>
    [id, { frozen_sha256, comparison: "COMPARABLE_CAPTURE_UNAVAILABLE", capture: null }])),
});
const routes = [
  { name: "assess", handler: assess, body: { description: "A supplier submitted a test invoice for text screening." } },
  { name: "detect", handler: detect, body: { manifest: { claim: {} } } },
] as const;
afterEach(() => vi.unstubAllGlobals());

describe("regulatory context on public screening and detection measurements", () => {
  it.each(routes)("$name checks the official publisher and covers its evidence with the existing signature", async route => {
    const policyUrl = "https://api.oecd.ai/policy-initiatives/public?page=1&perPage=1&orderBy=id";
    const publisher = vi.fn(async (url: string) => url === policyUrl
      ? Response.json({ currentPage:1, perPage:1, total:policy.entries })
      : new Response(null, { headers: { etag: '"observed"' } }));
    vi.stubGlobal("fetch", publisher);
    const keys = await crypto.subtle.generateKey({ name: "Ed25519" }, true, ["sign", "verify"]) as CryptoKeyPair;
    published.verificationMethod[0].publicKeyJwk.x = (await crypto.subtle.exportKey("jwk", keys.publicKey)).x!;
    const secret = btoa(String.fromCharCode(...new Uint8Array(await crypto.subtle.exportKey("pkcs8", keys.privateKey))));
    const response = await route.handler({ request: new Request("https://councilof.ai/api/" + route.name, {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(route.body),
    }), env: { BOARD_SIGN_KEY_PKCS8_B64: secret, ASSESS_SIGNING_KEY_PKCS8_B64: secret, ASSETS: { fetch: async () => new Response(report) } } } as never);
    const out = await response.json();
    expect(response.status).toBe(200);
    expect(publisher).toHaveBeenCalledTimes(3);
    expect(publisher).toHaveBeenCalledWith("https://laws.e-gov.go.jp/bulkdownload/", expect.objectContaining({redirect:"manual"}));
    expect(publisher).toHaveBeenCalledWith(policyUrl, expect.objectContaining({ redirect: "manual" }));
    expect(out.regulatory_context.policy_catalogues.oecd_ai).toMatchObject({
      state:"OFFICIAL_COUNT_MATCH_AT_ISSUANCE", entries:policy.entries, full_publisher_index_reread_at_issuance:false
    });
    expect(publisher).toHaveBeenCalledWith(official, expect.objectContaining({ method: "HEAD" }));
    expect(out.regulatory_context).toMatchObject({ scoped_provisions: 417, counts: { unavailable: 417 },
      global_coverage: "UNESTABLISHED", current_law_claim_state: "REVIEW_REQUIRED",
      official_at_use: { expected: 12, matched: 1, unknown: 11, current_source_claim: "HOLD_UNCONFIRMED" } });
    expect(out.regulatory_receipt_sha256).toBe(await sha256Hex(canonicalBytes(out.regulatory_context)));
    let signed, signature;
    if (route.name === "assess") {
      signed = JSON.parse(out.signed_payload);
      signature = out.sig;
      expect(out.legal_determination).toBe(false);
    } else {
      signed = JSON.parse(atob(out.receipt_dsse.payload)).predicate;
      signature = out.receipt.sig;
      expect(out.verdict).toBe("UNVERIFIABLE");
    }
    expect(signed.regulatory_context).toEqual(out.regulatory_context);
    const bytes = Uint8Array.from(signature.match(/../g), (h: string) => parseInt(h, 16));
    const verify = (payload: unknown) => crypto.subtle.verify({ name: "Ed25519" }, keys.publicKey, bytes, canonicalBytes(payload));
    expect(await verify(signed)).toBe(true);
    expect(await verify({ ...signed, regulatory_context: { ...signed.regulatory_context, global_coverage: "ESTABLISHED" } })).toBe(false);
  });
});
