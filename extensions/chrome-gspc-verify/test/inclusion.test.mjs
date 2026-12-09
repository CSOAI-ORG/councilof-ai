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
import { merkleRootFromProof, checkInclusion, inclusionSha, STATES, verifyPublicRootEnvelope } from "../lib/gspcVerify.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(here, "../../..");
const readJson = (p) => JSON.parse(readFileSync(p, "utf8"));
const root = readJson(path.join(REPO, "public/root.json"));
const proofResponse = (body) => async (url) => url.endsWith("/root.json")
  ? { status: 200, body: root } : { status: body?.error === "not_found" ? 404 : 200, body };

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

describe("checkInclusion — three states, injected fetch", () => {
  const leaf = root.card_sha256[2];
  const w = readJson(path.join(REPO, "public/cards", `${leaf.slice(0, 16)}.json`));
  // card_count is part of the proof from 2026-09-04: without it the tree size is
  // unbounded and a duplicated-tail leaf cannot be ruled out (CVE-2012-2459 shape).
  const inclusionBody = { schema: "csoai.public-root-proof/0.1", kind: "inclusion", free: true, as_of: root.as_of, sha256: leaf, index: 2, proof: w.proof, merkle_root: root.merkle_root, card_count: root.card_count };

  it("authenticates the actual pinned public-root signature before inclusion", async () => {
    expect((await verifyPublicRootEnvelope(root)).state).toBe(STATES.VALID);
  });
  it("inclusion whose path recomputes -> VALID", async () => {
    const r = await checkInclusion(leaf, proofResponse(inclusionBody));
    expect(r.state).toBe(STATES.VALID);
    expect(r.index).toBe(2);
  });
  it("inclusion whose path does NOT recompute -> INVALID even though the server said inclusion", async () => {
    const r = await checkInclusion(leaf, proofResponse({ ...inclusionBody, merkle_root: "ab".repeat(32) }));
    expect(r.state).toBe(STATES.INVALID);
  });
  it("a proof past the signed card_count -> INVALID, even though the path recomputes", async () => {
    // The forgery this guard exists for. The tree pairs an odd node with itself, so a
    // leaf set with duplicated tail entries hashes to the SAME merkle_root — proven on
    // the live root 2026-09-04 (140 leaves and 144 leaves, identical root). Recomputing
    // the path is therefore not sufficient; only the signed count bounds the tree.
    const r = await checkInclusion(leaf, proofResponse({ ...inclusionBody, index: root.card_count, card_count: root.card_count }));
    expect(r.state).toBe(STATES.INVALID);
    expect(r.reason).toMatch(/contradict the authenticated signed root/);
  });
  it("a proof with no card_count -> UNCHECKABLE, never VALID", async () => {
    const { card_count, ...noBound } = inclusionBody;
    const r = await checkInclusion(leaf, proofResponse(noBound));
    expect(r.state).toBe(STATES.UNCHECKABLE);
    expect(r.reason).toMatch(/tree-size metadata/);
  });
  it("not_found -> INVALID 'not a leaf' (the MCP verify_inclusion convention)", async () => {
    const r = await checkInclusion("00".repeat(32), proofResponse({ error: "not_found", reason: "sha is not a leaf of the last published root", as_of: root.as_of }));
    expect(r.state).toBe(STATES.INVALID);
    expect(r.reason).toMatch(/not a leaf/i);
  });
  it("network failure -> UNCHECKABLE, never INVALID", async () => {
    const r = await checkInclusion(leaf, async () => { throw new Error("offline"); });
    expect(r.state).toBe(STATES.UNCHECKABLE);
  });
  it("non-JSON body -> UNCHECKABLE", async () => {
    const r = await checkInclusion(leaf, async () => ({ status: 502, body: null }));
    expect(r.state).toBe(STATES.UNCHECKABLE);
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
