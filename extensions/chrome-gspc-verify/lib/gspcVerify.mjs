/**
 * gspcVerify.mjs — the extension's verify path. THREE outcomes, never two.
 *
 *   VALID        the check ran to completion and passed
 *   INVALID      the check ran to completion and FAILED — with the reason
 *   UNCHECKABLE  the check could not be completed — NOT the same claim as forged
 *
 * Nothing here is a new verifier. The signature rule is the repo's ONE shared
 * implementation (functions/_lib/cardVerify.ts, transpiled into ./cardVerify.mjs by
 * scripts/build.mjs). This file only:
 *   1. names the pinned key for cards that name a DID instead of carrying a pubkey
 *      (the mill cards under /interop/mill-cards-signed/ are signed under
 *      did:web:csoai.org#board-attestation-1 and carry `did`, not `pubkey`). The shared
 *      verifier resolves that DID from its own pinned set; this file only reports it,
 *      and never adds a `pubkey` to the card (a card naming both an inline key and a DID
 *      is key_ambiguous in the shared rule, so injecting one would break a valid card);
 *   2. collapses the shared verdict's check list into the three states;
 *   3. asks GET /api/proof?sha= whether the id is a leaf of the last published root,
 *      and recomputes the returned merkle path locally against /root.json.
 *
 * The signature verdict needs NO network: the trust anchors are pinned in the shared
 * module's source. Only the inclusion row talks to councilof.ai, and when it cannot,
 * it says UNCHECKABLE rather than pretending either way.
 */
import { verifyCard, detectFamily, PINNED_ANCHORS, CARD_ATTESTATION_KID } from "./cardVerify.mjs";

import { verifyPublicRoot } from "./publicRootVerify.mjs";

export const ORIGIN = "https://councilof.ai";
export const STATES = Object.freeze({ VALID: "VALID", INVALID: "INVALID", UNCHECKABLE: "UNCHECKABLE" });

const HEX64 = /^[0-9a-f]{64}$/;

/**
 * Reasons that mean "the path did not complete" — never rendered as a failure.
 * key_malformed / signature_malformed are here on purpose: a signature that cannot be
 * DECODED was never compared with the bytes, so nothing was found to be false. The
 * offline package (packages/gspc-card-verifier) makes the same call (MALFORMED_CARD ->
 * UNCHECKABLE); the shared site verifier records them as failed checks, and this
 * collapse reconciles the two by reading the code, not the ok flag.
 */
const UNCHECKABLE_CODES = new Set([
  "unrecognised_family",
  "preimage_uncomputable",
  "ed25519_unsupported",
  "key_malformed",
  "signature_malformed",
  // The shared verifier classes these as "could not complete" too (its UNCHECKABLE_REASONS).
  "key_ambiguous",
  "key_not_pinned",
]);

/** Pinned anchor for a DID verification-method id, or null. Pinned in source — no fetch. */
export function anchorForDid(did) {
  if (typeof did !== "string") return null;
  const hit = PINNED_ANCHORS.find((a) => a.id === did || a.id.endsWith(did.replace(/^#?/, "#")));
  return hit ?? null;
}

const isObj = (v) => !!v && typeof v === "object" && !Array.isArray(v);

/** True when any string in the value falls outside printable ASCII. */
function hasNonAscii(v) {
  if (typeof v === "string") return /[^\x20-\x7e]/.test(v);
  if (Array.isArray(v)) return v.some(hasNonAscii);
  if (isObj(v)) return Object.entries(v).some(([k, x]) => hasNonAscii(k) || hasNonAscii(x));
  return false;
}

/**
 * Normalise a pasted object so the shared verifier can see it.
 *   - a public-root card wrapper `{ card: {...}, proof: [...] }` is unwrapped;
 *   - a DID-anchored measurement card (mill card: `did`, no `pubkey`) has its pubkey
 *     resolved from the PINNED anchor table, and the resolution is reported.
 * Returns { rec, notes[], pinnedBy } — never throws.
 */
export function prepare(input) {
  const notes = [];
  let rec = input;
  let wrapped = false;
  if (isObj(rec) && isObj(rec.card) && Array.isArray(rec.proof)) {
    notes.push("Unwrapped a public-root card wrapper ({card, proof}); the inner card is what was checked.");
    rec = rec.card;
    wrapped = true;
  }
  let pinnedBy = null;
  // The published rule for a measurement card is hex: 64-hex id, 64-hex pubkey, 128-hex
  // signature (HOW-TO-VERIFY.md). A field that is not even that shape was never compared
  // with anything, so it is UNCHECKABLE — the same call the offline package makes
  // (MALFORMED_CARD), and distinct from a well-formed signature that fails (INVALID).
  if (isObj(rec) && isObj(rec.body) && typeof rec.id === "string" && typeof rec.signature === "string") {
    const shape = [
      ["id", rec.id, /^[0-9a-f]{64}$/],
      ["signature", rec.signature, /^[0-9a-f]{128}$/],
      ...(typeof rec.pubkey === "string" ? [["pubkey", rec.pubkey, /^[0-9a-f]{64}$/]] : []),
    ];
    for (const [name, value, re] of shape) {
      if (!re.test(value)) {
        return { rec, notes, pinnedBy: null, early: { state: STATES.UNCHECKABLE, reason: `\`${name}\` is not the published shape (${re.source}); the card is malformed and nothing was compared. This is not a finding of forgery.` } };
      }
    }
  }
  if (isObj(rec) && isObj(rec.body) && typeof rec.id === "string" && typeof rec.signature === "string" && typeof rec.pubkey !== "string" && typeof rec.did === "string") {
    const anchor = anchorForDid(rec.did);
    if (!anchor) {
      return {
        rec,
        notes,
        pinnedBy: null,
        early: {
          state: STATES.UNCHECKABLE,
          reason: `The card names ${rec.did}, which is not among the keys pinned in this verifier (published at did:web:csoai.org). No key was fetched — "unknown DID" is not evidence about the card.`,
        },
      };
    }
    if (hasNonAscii(rec.body)) {
      return {
        rec,
        notes,
        pinnedBy: anchor.id,
        early: {
          state: STATES.UNCHECKABLE,
          reason: "This DID-anchored card body contains non-ASCII text. Its preimage rule is CPython json.dumps with ensure_ascii=False, which this verifier implements only for the ASCII subset; it stops rather than guess the bytes.",
        },
      };
    }
    // The shared verifier resolves `did` from its own pinned set (the same table as
    // anchorForDid); the card is passed through unchanged.
    pinnedBy = anchor.id;
    notes.push(`The card carries no pubkey; it names ${anchor.id}. That key was taken from the anchor set PINNED in this verifier's source, not fetched.`);
    if (anchor.id !== CARD_ATTESTATION_KID) {
      notes.push(`Note: this is not the card-attestation key. Cards under /interop/mill-cards-signed/ are signed under ${anchor.id} by design (scripts/sign_mill_cards.py).`);
    }
  }
  return { rec, notes, pinnedBy, wrapped };
}

/**
 * The public-root leaves (councilof.ai/cards/<sha16>.json, schema card-v0/card-v1) ARE a
 * shape CSOAI publishes; this offline verifier just does not implement their signature
 * rule. Saying "not a shape CSOAI publishes" about them was false, so a recognised
 * public-root leaf gets its own UNCHECKABLE reason. The state is unchanged.
 */
export const PUBLIC_ROOT_LEAF_REASON =
  "Public-root card leaf (the councilof.ai/cards/ shape). This offline verifier does not implement that family's signature rule, so its signature was NOT checked: UNCHECKABLE, which is not a finding of forgery. Whether it is a leaf of the last published root is the inclusion row; the root recipe is HOW-TO-VERIFY-ROOT.md.";
const isPublicRootLeaf = (rec) =>
  isObj(rec) && typeof rec.sha256 === "string" && HEX64.test(rec.sha256) &&
  typeof rec.schema === "string" && /\/schema\/card-v[01]\.json$/.test(rec.schema);

/**
 * Collapse the shared verdict into one of three states with one reason.
 * `wrongAnchorTolerated` — when the key was resolved from a DID we already know it is
 * a different published anchor; the shared module's "wrong_anchor_for_family" is then a
 * labelled note, not a failure, because that family is signed that way on purpose.
 */
export function collapse(verdict, { pinnedBy = null } = {}) {
  const codes = new Set(verdict.reasons || []);
  const checks = verdict.checks || [];
  const find = (code) => checks.find((c) => c.code === code);

  if (verdict.family === "unknown") {
    return { state: STATES.UNCHECKABLE, reason: find("unrecognised_family")?.detail ?? "Not a shape this verifier recognises. Nothing was checked." };
  }
  if (pinnedBy && pinnedBy !== CARD_ATTESTATION_KID) codes.delete("wrong_anchor_for_family");

  const unsigned = find("unsigned");
  if (unsigned) {
    return { state: STATES.UNCHECKABLE, reason: "The record carries no signature. The hash was recomputed, but there is nothing to verify it against." };
  }
  for (const c of codes) {
    if (UNCHECKABLE_CODES.has(c)) {
      return { state: STATES.UNCHECKABLE, reason: find(c)?.detail ?? c };
    }
  }
  if (codes.size === 0) {
    const sig = find("signature_valid");
    return { state: STATES.VALID, reason: sig?.detail ?? "id reproduces and the signature verifies under a pinned published key." };
  }
  // A completed, failed check. Report the FIRST failure in check order, never merged.
  const firstFail = checks.find((c) => c.ok === false && codes.has(c.code)) ?? checks.find((c) => c.ok === false);
  return { state: STATES.INVALID, reason: firstFail?.detail ?? [...codes].join(", ") };
}

/** Parse pasted text; a parse failure is UNCHECKABLE (nothing was checked), not INVALID. */
export function parseInput(text) {
  try {
    return { value: JSON.parse(text) };
  } catch (e) {
    return { error: `Not valid JSON — nothing was checked. (${e.message})` };
  }
}

/**
 * Verify one pasted record OFFLINE. Returns
 *   { state, reason, family, id, axis, model, pinnedBy, notes[], checks[] }
 */
export async function verifyOffline(input) {
  const prepared = prepare(input);
  if (prepared.early) {
    return { ...prepared.early, family: detectFamily(prepared.rec), id: prepared.rec?.id ?? null, axis: prepared.rec?.body?.axis ?? null, model: prepared.rec?.body?.model ?? null, pinnedBy: prepared.pinnedBy, notes: prepared.notes, checks: [] };
  }
  const verdict = await verifyCard(prepared.rec, []); // [] = no live did.json cross-check; the pinned set decides
  const three = collapse(verdict, { pinnedBy: prepared.pinnedBy });
  if (verdict.family === "unknown" && prepared.wrapped && isPublicRootLeaf(prepared.rec)) {
    three.reason = PUBLIC_ROOT_LEAF_REASON;
  }
  const body = isObj(prepared.rec) && isObj(prepared.rec.body) ? prepared.rec.body : {};
  return {
    ...three,
    family: verdict.family,
    id: verdict.id,
    axis: typeof body.axis === "string" ? body.axis : null,
    model: typeof body.model === "string" ? body.model : null,
    bodyStatus: typeof body.status === "string" ? body.status : null,
    // Name the pinned key only when the card's key actually matched a pinned anchor;
    // an untrusted signer must not be captioned with the key it failed to match.
    pinnedBy: prepared.pinnedBy ?? ((verdict.checks || []).some((c) => c.code === "anchor_match") ? CARD_ATTESTATION_KID : null),
    notes: prepared.notes,
    checks: verdict.checks,
  };
}

/* ------------------------------------------------------------------ merkle */

const hexToBytes = (h) => Uint8Array.from(h.match(/.{2}/g), (x) => parseInt(x, 16));
const bytesToHex = (b) => [...b].map((x) => x.toString(16).padStart(2, "0")).join("");

/**
 * Recompute a root from (leaf, index, proof) with the rule in scripts/publish_public_root.py:
 * pair = sha256(left || right); an odd tail pairs with itself. Returns the hex root.
 */
export async function merkleRootFromProof(leafHex, index, proof) {
  let node = hexToBytes(leafHex);
  let i = index;
  for (const sibHex of proof) {
    const sib = hexToBytes(sibHex);
    const pair = i % 2 === 0 ? new Uint8Array([...node, ...sib]) : new Uint8Array([...sib, ...node]);
    node = new Uint8Array(await crypto.subtle.digest("SHA-256", pair));
    i = Math.floor(i / 2);
  }
  return bytesToHex(node);
}

/**
 * Legacy public-card tree, not the RFC 9162 measurement-capsule batch tree.
 * Authenticate the independently retrieved signed root before claiming membership
 * or absence. A root supplied by a proof response alone is never a trust anchor.
 * If publication changes between the two reads, report UNCHECKABLE.
 */
export async function checkInclusion(sha, fetchJson) {
  if (typeof sha !== "string" || !HEX64.test(sha)) {
    return { state: STATES.UNCHECKABLE, reason: "No 64-hex id to look up." };
  }
  const url = ORIGIN + "/api/proof?sha=" + sha;
  const result = (state, reason, extra = {}) => ({ state, reason, url, ...extra });
  let res, rootRes;
  try {
    res = await fetchJson(url);
    if (!isObj(res?.body)) return result(STATES.UNCHECKABLE, "Proof response unavailable or not JSON.");
    if (!(res.status === 200 && res.body.kind === "inclusion") &&
        !(res.status === 404 && res.body.error === "not_found")) {
      return result(STATES.UNCHECKABLE, "Proof endpoint did not return a usable inclusion or absence response.");
    }
    rootRes = await fetchJson(ORIGIN + "/root.json");
  } catch {
    return result(STATES.UNCHECKABLE, "Proof or independently fetched root unavailable.");
  }
  const root = rootRes?.body;
  if (rootRes?.status !== 200 || !isObj(root) ||
      root.kind !== "csoai.public-root/v1" ||
      root.schema !== ORIGIN + "/schema/public-root-v1.json" ||
      root.did_intended !== "did:web:csoai.org#board-attestation-1" ||
      !Number.isSafeInteger(root.card_count) || root.card_count < 0 || root.card_count > 10000 ||
      typeof root.as_of !== "string" || !Number.isFinite(Date.parse(root.as_of)) ||
      !Array.isArray(root.card_sha256) || root.card_sha256.length > 10000) {
    return result(STATES.UNCHECKABLE, "No supported bounded signed public-root envelope.");
  }
  const leaves = root.card_sha256;
  if (new Set(leaves).size !== leaves.length) {
    return result(STATES.UNCHECKABLE, "Duplicate public-card identities; unique position cannot be established.");
  }
  let verdict;
  try { verdict = await verifyPublicRoot(root); }
  catch { return result(STATES.UNCHECKABLE, "The shared root verifier could not complete."); }
  if (verdict.state !== STATES.VALID) {
    return result(verdict.state === STATES.INVALID ? STATES.INVALID : STATES.UNCHECKABLE,
      "Independent public-root verification: " + verdict.state + ". " + verdict.reasons.join(", "));
  }
  const d = res.body;
  const extra = { merkle_root: root.merkle_root, as_of: root.as_of, root_signature: "VALID", signed_card_count: root.card_count };
  if (d.error === "not_found") {
    if (leaves.includes(sha)) return result(STATES.UNCHECKABLE, "Proof unavailable, but the independently verified root contains this identity.", extra);
    return result(STATES.INVALID, "Not a leaf of the independently verified published root. This is not a signature verdict for the requested card.", extra);
  }
  if (typeof d.card_count !== "number" || !Number.isSafeInteger(d.card_count)) {
    return result(STATES.UNCHECKABLE, "The proof has no safe card_count; its tree size is unbounded.", extra);
  }
  if (d.merkle_root !== root.merkle_root || d.as_of !== root.as_of) {
    return result(STATES.UNCHECKABLE, "Proof and signed root refer to different snapshots; retry without assuming invalidity.", extra);
  }
  if (!Number.isSafeInteger(d.index) || d.index < 0 || d.index >= root.card_count) {
    return result(STATES.INVALID, "The proof index is outside the independently signed root count.", extra);
  }
  if (d.card_count !== root.card_count || d.sha256 !== sha || leaves[d.index] !== sha) {
    return result(STATES.INVALID, "Proof identity, index or count disagrees with the independently signed root.", extra);
  }
  if (!Array.isArray(d.proof) || d.proof.length !== Math.ceil(Math.log2(root.card_count)) || d.proof.some(h => typeof h !== "string" || !HEX64.test(h))) {
    return result(STATES.INVALID, "Malformed Merkle proof.", extra);
  }
  let width = root.card_count, index = d.index, node = sha, used = 0;
  try {
    while (width > 1) {
      if (used >= d.proof.length) return result(STATES.INVALID, "Merkle path is truncated.", extra);
      const sibling = d.proof[used++];
      if (index % 2 === 0 && index + 1 === width && sibling !== node) {
        return result(STATES.INVALID, "Odd-tail proof does not pair the final node with itself.", extra);
      }
      node = await merkleRootFromProof(node, index, [sibling]);
      index = Math.floor(index / 2);
      width = Math.ceil(width / 2);
    }
  } catch {
    return result(STATES.UNCHECKABLE, "Merkle hashing could not complete.", extra);
  }
  if (used !== d.proof.length || node !== root.merkle_root) {
    return result(STATES.INVALID, "Merkle path does not reproduce the independently signed root with its exact size.", extra);
  }
  return result(STATES.VALID, "Leaf " + d.index + " of " + root.card_count + " in the signed root published " + root.as_of + "; Ed25519, complete leaf list, count, position and " + used + "-step path verified locally. Publication age is not proof of current applicability.", { ...extra, index: d.index });
}

/** Which sha to look up for inclusion: the verified id, or a public-root wrapper's card.sha256. */
export function inclusionSha(input, verified) {
  if (verified?.id && HEX64.test(verified.id)) return verified.id;
  if (isObj(input)) {
    if (isObj(input.card) && typeof input.card.sha256 === "string") return input.card.sha256;
    if (typeof input.sha256 === "string") return input.sha256;
  }
  return null;
}
