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
 * Verify the exact v1 public root *before* treating an inclusion proof as valid.
 * Source: scripts/publish_public_root.py ENVELOPE_PREIMAGE_KEYS and
 * public/signed/HOW-TO-VERIFY-ROOT.md. No private key, live DID fetch or
 * alternate authority. This is historical inclusion, NOT measurement freshness.
 *
 * A root delivered by the same server as /api/proof is NOT itself a trust anchor:
 * the envelope's Ed25519 signature must verify under the PINNED board key, the
 * declared leaf count must match the full list, and the list must reproduce the
 * signed Merkle digest. This is intentionally specific to public-root/v1,
 * whose odd-tail tree is NOT an RFC 6962 / capsule inclusion tree.
 */
const ROOT_DID = "did:web:csoai.org#board-attestation-1";
const ROOT_SCHEMA = "https://councilof.ai/schema/public-root-v1.json";
const ROOT_PREIMAGE = ["as_of", "card_count", "did_intended", "kind", "merkle_root", "schema"];
const HEX128 = /^[0-9a-f]{128}$/;
const fail = (state, reason) => ({ state, reason });

export async function merkleRootFromLeaves(hashes) {
  if (!Array.isArray(hashes) || hashes.length < 1 || hashes.length > 8192 ||
      hashes.some((h) => typeof h !== "string" || !HEX64.test(h))) {
    throw new Error("ROOT_LEAF_ROSTER_INVALID");
  }
  let level = hashes.map(hexToBytes);
  while (level.length > 1) {
    const next = [];
    for (let i = 0; i < level.length; i += 2) {
      const left = level[i], right = level[i + 1] ?? left;
      const pair = new Uint8Array(64);
      pair.set(left);
      pair.set(right, 32);
      next.push(new Uint8Array(await crypto.subtle.digest("SHA-256", pair)));
    }
    level = next;
  }
  return bytesToHex(level[0]);
}

/** Return the computed root, or an error if the path does not fit signed tree size. */
export async function boundedMerkleRootFromProof(leafHex, index, proof, treeSize) {
  if (typeof leafHex !== "string" || !HEX64.test(leafHex) ||
      !Number.isSafeInteger(index) || !Number.isSafeInteger(treeSize) ||
      index < 0 || treeSize < 1 || treeSize > 8192 || index >= treeSize ||
      !Array.isArray(proof) || proof.length > 16 ||
      proof.some((h) => typeof h !== "string" || !HEX64.test(h))) {
    throw new Error("INVALID_BOUND_PROOF_FIELDS");
  }
  let node = hexToBytes(leafHex), i = index, size = treeSize, step = 0;
  while (size > 1) {
    if (step >= proof.length) throw new Error("TRUNCATED_PROOF");
    const sibling = hexToBytes(proof[step++]);
    // In the old public-root algorithm, an odd tail duplicates itself exactly.
    // An arbitrary sibling in that position must never be accepted.
    if (i % 2 === 0 && i + 1 === size && bytesToHex(sibling) !== bytesToHex(node)) {
      throw new Error("ODD_TAIL_NOT_DUPLICATED");
    }
    const pair = new Uint8Array(64);
    if (i % 2 === 0) { pair.set(node); pair.set(sibling, 32); }
    else { pair.set(sibling); pair.set(node, 32); }
    node = new Uint8Array(await crypto.subtle.digest("SHA-256", pair));
    i = Math.floor(i / 2);
    size = Math.ceil(size / 2);
  }
  if (step !== proof.length) throw new Error("PROOF_HAS_EXTRA_LEVELS");
  return bytesToHex(node);
}

export async function verifyPublicRootEnvelope(root) {
  if (!isObj(root) || root.kind !== "csoai.public-root/v1" || root.schema !== ROOT_SCHEMA ||
      root.did_intended !== ROOT_DID || typeof root.as_of !== "string" ||
      !Number.isSafeInteger(root.card_count) || root.card_count < 1 || root.card_count > 8192 ||
      !Array.isArray(root.card_sha256) || root.card_sha256.length < 1 ||
      typeof root.merkle_root !== "string" || !HEX64.test(root.merkle_root) ||
      typeof root.sig_ed25519 !== "string" || !HEX128.test(root.sig_ed25519)) {
    return fail(STATES.UNCHECKABLE, "Public-root/v1 fields or signature encoding are missing or unsupported.");
  }
  if (root.card_sha256.length !== root.card_count) {
    return fail(STATES.INVALID, "Public root declared card_count conflicts with its published leaf list.");
  }
  if (root.card_sha256.some((h) => typeof h !== "string" || !HEX64.test(h))) {
    return fail(STATES.UNCHECKABLE, "Public root contains a malformed leaf digest.");
  }
  const anchor = PINNED_ANCHORS.find((k) => k.id === ROOT_DID);
  if (!anchor || !HEX64.test(anchor.hex)) {
    return fail(STATES.UNCHECKABLE, "Board signer is absent from the extension's pinned trust anchors.");
  }
  const preimage = Object.fromEntries(ROOT_PREIMAGE.map((k) => [k, root[k]]));
  if (hasNonAscii(preimage)) {
    return fail(STATES.UNCHECKABLE, "Non-ASCII root preimage is not supported by this bounded verifier.");
  }
  try {
    const key = await crypto.subtle.importKey("raw", hexToBytes(anchor.hex), { name: "Ed25519" }, false, ["verify"]);
    const ok = await crypto.subtle.verify("Ed25519", key, hexToBytes(root.sig_ed25519),
      new TextEncoder().encode(JSON.stringify(preimage)));
    if (!ok) return fail(STATES.INVALID, "Public-root signature does not verify under the pinned board key.");
    if (await merkleRootFromLeaves(root.card_sha256) !== root.merkle_root) {
      return fail(STATES.INVALID, "Published public-root leaf roster does not reproduce the signed Merkle root.");
    }
  } catch {
    return fail(STATES.UNCHECKABLE, "Browser could not complete public-root Ed25519 or Merkle verification.");
  }
  return { state: STATES.VALID, reason: "Pinned Ed25519 envelope and complete signed leaf roster verified.", root };
}

/** Only the fixed public route is requested; never trust a root supplied in the proof JSON. */
async function readAuthenticatedRoot(fetchJson) {
  let response;
  try { response = await fetchJson(`${ORIGIN}/root.json`); }
  catch { return fail(STATES.UNCHECKABLE, "Signed /root.json could not be retrieved."); }
  if (response?.status !== 200 || !isObj(response.body)) {
    return fail(STATES.UNCHECKABLE, "Signed /root.json was unavailable or not JSON.");
  }
  return verifyPublicRootEnvelope(response.body);
}

/**
 * Public-root membership is only VALID after independently verifying /root.json:
 * pinned issuer signature, complete leaf list, root digest, signed count and
 * the exact position-dependent proof. A proof emitted by the same service is
 * not itself a signed trust statement. Unavailable means UNCHECKABLE.
 */
export async function checkInclusion(sha, fetchJson) {
  if (typeof sha !== "string" || !HEX64.test(sha)) {
    return fail(STATES.UNCHECKABLE, "No 64-hex id to look up.");
  }
  const url = `${ORIGIN}/api/proof?sha=${sha}`;
  let res;
  try { res = await fetchJson(url); }
  catch { return { ...fail(STATES.UNCHECKABLE, "GET /api/proof could not be reached."), url }; }
  const d = res?.body;
  if (!isObj(d)) {
    return { ...fail(STATES.UNCHECKABLE, "GET /api/proof returned no JSON body."), url };
  }
  const isInclusion = d.kind === "inclusion";
  const isMissing = d.error === "not_found";
  if (!isInclusion && !isMissing) {
    return { ...fail(STATES.UNCHECKABLE, `Unexpected /api/proof response (HTTP ${res?.status ?? "?"}).`), url };
  }
  const authenticated = await readAuthenticatedRoot(fetchJson);
  if (authenticated.state !== STATES.VALID) {
    return { state: authenticated.state, reason: authenticated.reason, url };
  }
  const root = authenticated.root;
  if (isMissing) {
    if (root.card_sha256.includes(sha)) {
      return { ...fail(STATES.UNCHECKABLE, "Proof API reported not_found for a leaf in the verified signed root."), url };
    }
    return { state: STATES.INVALID,
      reason: "The hash is not a leaf of the verified signed public root. This is not a finding of forgery.",
      url, merkle_root: root.merkle_root, as_of: root.as_of };
  }
  if (!Array.isArray(d.proof) || !Number.isSafeInteger(d.index) ||
      !Number.isSafeInteger(d.card_count) ||
      typeof d.merkle_root !== "string" || !HEX64.test(d.merkle_root)) {
    return { ...fail(STATES.UNCHECKABLE, "Proof lacks its position, path or signed tree-size metadata."), url };
  }
  if (d.index < 0 || d.index >= root.card_count ||
      d.card_count !== root.card_count || d.merkle_root !== root.merkle_root ||
      d.as_of !== root.as_of || d.sha256 !== sha || root.card_sha256[d.index] !== sha) {
    return { ...fail(STATES.INVALID, "Proof fields or leaf position contradict the authenticated signed root."), url };
  }
  let recomputed;
  try { recomputed = await boundedMerkleRootFromProof(sha, d.index, d.proof, root.card_count); }
  catch (err) {
    return { ...fail(STATES.INVALID, `Merkle inclusion proof violates its signed tree size or path rule: ${err.message}.`), url };
  }
  if (recomputed !== root.merkle_root) {
    return { ...fail(STATES.INVALID, "Proof path does not reproduce the authenticated signed Merkle root."), url };
  }
  return { state: STATES.VALID,
    reason: `Leaf ${d.index} of ${root.card_count}: Ed25519-signed root and ${d.proof.length}-step inclusion proof verified. Historical membership only; freshness not assessed.`,
    url, merkle_root: root.merkle_root, as_of: root.as_of, index: d.index };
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
