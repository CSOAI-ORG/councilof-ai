/**
 * inclusion.test.mjs — the root-inclusion row. The merkle rule is the one in
 * scripts/publish_public_root.py (sha256(left||right), odd tail pairs with itself);
 * it is proven here against the committed public/root.json and a committed wrapper.
 * checkInclusion is exercised with an injected fetch so no test touches the network.
 */
import { describe, it, expect } from "vitest";
import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { merkleRootFromProof, checkInclusion, inclusionSha, STATES } from "../lib/gspcVerify.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(here, "../../..");
const readJson = (p) => JSON.parse(readFileSync(p, "utf8"));
const root = readJson(path.join(REPO, "public/root.json"));

describe("merkle recompute against the committed root", () => {
  it("every committed wrapper's proof reproduces merkle_root", async () => {
    let checked = 0;
    for (let i = 0; i < root.card_sha256.length; i++) {
      const leaf = root.card_sha256[i];
      let w;
      try {
        w = readJson(path.join(REPO, "public/cards", `${leaf.slice(0, 16)}.json`));
      } catch {
        continue; // a wrapper may trail the root; the API says so too
      }
      expect(await merkleRootFromProof(leaf, i, w.proof), `leaf ${i}`).toBe(root.merkle_root);
      checked++;
    }
    expect(checked).toBeGreaterThan(0);
  });
  it("a wrong index does not reproduce the root", async () => {
    const leaf = root.card_sha256[0];
    const w = readJson(path.join(REPO, "public/cards", `${leaf.slice(0, 16)}.json`));
    expect(await merkleRootFromProof(leaf, 1, w.proof)).not.toBe(root.merkle_root);
  });
});

describe("checkInclusion — signed root, bound count, three states", () => {
  const leaf = root.card_sha256[2];
  const w = readJson(path.join(REPO, "public/cards", leaf.slice(0, 16) + ".json"));
  const inclusionBody = { schema: "csoai.public-root-proof/0.1", kind: "inclusion", free: true, as_of: root.as_of, sha256: leaf, index: 2, proof: w.proof, merkle_root: root.merkle_root, card_count: root.card_count };
  const check = (proof = inclusionBody, signed = root, status = 200, sha = leaf) =>
    checkInclusion(sha, async url => url.endsWith("/root.json") ? { status: 200, body: signed } : { status, body: proof });

  it("valid inclusion authenticates the signed root and exact position", async () => {
    const r = await check();
    expect(r.state).toBe(STATES.VALID);
    expect(r.index).toBe(2);
    expect(r.root_signature).toBe("VALID");
    expect(r.signed_card_count).toBe(root.card_count);
  });
  it("root rotation between reads -> UNCHECKABLE", async () => {
    expect((await check({ ...inclusionBody, merkle_root: "ab".repeat(32) })).state).toBe(STATES.UNCHECKABLE);
  });
  it("a proof past the signed count -> INVALID", async () => {
    expect((await check({ ...inclusionBody, index: root.card_count })).state).toBe(STATES.INVALID);
  });
  it("wrong position and wrong count -> INVALID", async () => {
    expect((await check({ ...inclusionBody, index: 3 })).state).toBe(STATES.INVALID);
    expect((await check({ ...inclusionBody, card_count: root.card_count + 4 })).state).toBe(STATES.INVALID);
  });
  it("a proof with no card_count -> UNCHECKABLE", async () => {
    const { card_count, ...noBound } = inclusionBody;
    expect((await check(noBound)).state).toBe(STATES.UNCHECKABLE);
  });
  it("truncated, extended and malformed paths -> INVALID", async () => {
    expect((await check({ ...inclusionBody, proof: w.proof.slice(0,-1) })).state).toBe(STATES.INVALID);
    expect((await check({ ...inclusionBody, proof: [...w.proof, "00".repeat(32)] })).state).toBe(STATES.INVALID);
    expect((await check({ ...inclusionBody, proof: ["bad", ...w.proof.slice(1)] })).state).toBe(STATES.INVALID);
  });
  it("changed signature and changed signed count -> INVALID", async () => {
    const sig = root.sig_ed25519;
    expect((await check(inclusionBody, { ...root, sig_ed25519: (sig[0] === "0" ? "1" : "0") + sig.slice(1) })).state).toBe(STATES.INVALID);
    expect((await check(inclusionBody, { ...root, card_count: root.card_count + 1 })).state).toBe(STATES.INVALID);
  });
  it("unsigned root, duplicate leaves and unknown key -> UNCHECKABLE", async () => {
    expect((await check(inclusionBody, { ...root, sig_ed25519: null })).state).toBe(STATES.UNCHECKABLE);
    expect((await check(inclusionBody, { ...root, card_sha256: [...root.card_sha256, root.card_sha256.at(-1)] })).state).toBe(STATES.UNCHECKABLE);
    expect((await check(inclusionBody, { ...root, did_intended: "did:example:unknown#key" })).state).toBe(STATES.UNCHECKABLE);
  });
  it("not_found is evidence of absence only against authenticated leaves", async () => {
    const missing = { error: "not_found" };
    const absent = await check(missing, root, 404, "00".repeat(32));
    expect(absent.state).toBe(STATES.INVALID);
    expect(absent.reason).toMatch(/Not a leaf/);
    expect((await check(missing, root, 404)).state).toBe(STATES.UNCHECKABLE);
    expect((await check(missing, { ...root, sig_ed25519: null }, 404)).state).toBe(STATES.UNCHECKABLE);
  });
  it("network failure -> UNCHECKABLE", async () => {
    const r = await checkInclusion(leaf, async () => { throw new Error("offline"); });
    expect(r.state).toBe(STATES.UNCHECKABLE);
  });
  it("missing independent root -> UNCHECKABLE", async () => {
    const r = await checkInclusion(leaf, async url => url.endsWith("/root.json") ? {status: 503,body:null} : {status:200,body:inclusionBody});
    expect(r.state).toBe(STATES.UNCHECKABLE);
  });
  it("non-JSON body -> UNCHECKABLE", async () => {
    expect((await checkInclusion(leaf, async () => ({ status: 502, body: null }))).state).toBe(STATES.UNCHECKABLE);
  });
  it("no id -> UNCHECKABLE without any fetch", async () => {
    let called = false;
    const r = await checkInclusion(null, async () => { called = true; });
    expect(r.state).toBe(STATES.UNCHECKABLE);
    expect(called).toBe(false);
  });
  it("inclusionSha prefers the verified id, then a wrapper's card.sha256", () => {
    expect(inclusionSha({}, { id: "ab".repeat(32) })).toBe("ab".repeat(32));
    expect(inclusionSha({ card: { sha256: leaf }, proof: [] }, { id: null })).toBe(leaf);
    expect(inclusionSha({}, {})).toBeNull();
  });
});
