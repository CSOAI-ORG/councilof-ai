import { afterEach, expect, it, vi } from "vitest";
import { onRequestPost } from "./detect";
import published from "../../public/.well-known/did.json";

vi.mock("../../public/.well-known/did.json", () => ({
  default: { verificationMethod: [{ id: "did:web:csoai.org#board-attestation-1", publicKeyJwk: { x: "" } }] },
}));
afterEach(() => vi.unstubAllGlobals());

it("issues both detector signatures only under the published board method", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => new Response(null, { status: 503 })));
  const makeKey = async () => {
    const pair = await crypto.subtle.generateKey("Ed25519", true, ["sign", "verify"]) as CryptoKeyPair;
    const jwk = await crypto.subtle.exportKey("jwk", pair.publicKey);
    const der = Buffer.from(await crypto.subtle.exportKey("pkcs8", pair.privateKey)).toString("base64");
    return { der, x: jwk.x! };
  };
  const board = await makeKey(), another = await makeKey();
  published.verificationMethod[0].publicKeyJwk.x = board.x;
  const run = async (env: Record<string, string>) => {
    const res = await onRequestPost({
      env, request: new Request("https://councilof.ai/api/detect", { method: "POST",
        headers: { "content-type": "application/json" }, body: JSON.stringify({ manifest: { claim: {} } }) }),
    } as unknown as Parameters<typeof onRequestPost>[0]);
    return res.json();
  };
  for (const env of [{ ASSESS_SIGNING_KEY_PKCS8_B64: another.der }, { BOARD_SIGN_KEY_PKCS8_B64: another.der }]) {
    const result = await run(env as Record<string, string>);
    expect(result.receipt.unsigned).toBe(true);
    expect(result.receipt_dsse).toBeNull();
  }
  const signed = await run({ BOARD_SIGN_KEY_PKCS8_B64: board.der, ASSESS_SIGNING_KEY_PKCS8_B64: another.der });
  expect(signed.receipt.public_key_x).toBe(board.x);
  expect(signed.receipt_dsse.signatures[0].keyid).toBe(signed.receipt.signer);
});
