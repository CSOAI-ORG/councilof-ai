#!/usr/bin/env node
/**
 * Producer for the A2A card's capabilities.extensions block.
 *
 * WHY (2026-09-06). The card advertised signed-receipts/v1 with a description reading
 * "Ed25519-signed task-outcome receipts plus a did:web key-trust convention" — which a reader takes
 * as "this agent attaches signed receipts". It does not. functions/api/a2a.ts says so in its own
 * header: "Not signed-receipts/v1: no receipt is attached until a server-side key exists to sign
 * one, and the card does not declare that extension until it is actually emitted." The code stated
 * the invariant; the card broke it. Probed live: POST /api/a2a returns a message with parts and no
 * receipt of any kind.
 *
 * Declaring an extension is not dishonest — required:false means "we know this extension", and we
 * authored the draft. Describing it as though it is emitted IS. So each entry now carries its STATE
 * in the first clause, and this script is what writes it, from what is true rather than what was
 * typed once.
 *
 *   node scripts/agent-card-extensions.mjs [--dry]
 * Then regenerate the signing input: python3 scripts/adapters/agent_card_jws.py
 */
import { readFileSync, writeFileSync, existsSync, readdirSync } from "node:fs";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const CARD = resolve(ROOT, "public/.well-known/agent-card.json");
const ALIAS = resolve(ROOT, "public/.well-known/agent.json");
const A2A_SRC = resolve(ROOT, "functions/api/a2a.ts");
const EXT_DIR = resolve(ROOT, "public/a2a/extensions");
const DRY = process.argv.includes("--dry");

const a2a = existsSync(A2A_SRC) ? readFileSync(A2A_SRC, "utf8") : "";
const X402_SRC = new URL("../functions/api/_x402.ts", import.meta.url).pathname;
const x402 = existsSync(X402_SRC) ? readFileSync(X402_SRC, "utf8") : "";

/**
 * Is the extension EMITTED by the door, or PUBLISHED as a draft we authored?
 * Read from the door's source, not assumed: an extension is emitted only if the handler actually
 * attaches it to a response.
 */
function stateOf(slug) {
  const emits = new RegExp(`(receipt|${slug})\\s*[:=][^\\n]*attach|attachReceipt|signedReceipt`, "i").test(a2a);
  return emits ? "EMITTED" : "PUBLISHED-NOT-EMITTED";
}

/**
 * TWO DIFFERENT RECEIPTS, ON TWO DIFFERENT RAILS, and conflating them would put a false
 * capability on the card:
 *
 *   signed-receipts/v1   an A2A TASK-OUTCOME receipt attached to a message response. a2a.ts
 *                        attaches none, and stateOf() reads that from its source.
 *   offer-and-receipt    an x402 SETTLEMENT receipt on the HTTP 402 doors. Landed in #1663.
 *
 * The second was about to be typed EMITTED, because everything that is not signed-receipts took
 * that branch unconditionally. It is not an unconditional capability: offers require the board
 * key, and receipts additionally require a facilitator-confirmed settle that names a payer. A
 * state nobody derives is a state nobody can falsify, which is the defect this whole function
 * exists to prevent — so the conditional state is read from the settlement path's source too.
 */
function x402ReceiptState() {
  const importsOfferEmitter = /import\s*\{[^}]*\battachOffers\b[^}]*\}\s*from\s*"\.\/_x402_offer"/.test(x402);
  const importsReceiptSigner = /import\s*\{[^}]*\bsignReceipt\b[^}]*\}\s*from\s*"\.\/_x402_receipt"/.test(x402);
  const offerChecksKey = /attachOffers\([^;]*BOARD_SIGN_KEY_PKCS8_B64/.test(x402);
  const receiptChecksPayerAndKey = /if\s*\(!settlement\.payer\)[\s\S]*else if\s*\(!pkcs8\)[\s\S]*receiptGap/.test(x402);
  const emitsReceiptExtension = /receiptExtension\s*\(/.test(x402);
  return importsOfferEmitter && importsReceiptSigner && offerChecksKey && receiptChecksPayerAndKey && emitsReceiptExtension
    ? "CONDITIONAL"
    : "PUBLISHED-NOT-EMITTED";
}

/**
 * a2a-x402 (the x402 payments extension for A2A). The door serves it only when a request activates
 * it, and only for a metered skill's unpaid challenge. That is read from the door's source, like
 * the two states above: the URI must be one the handler accepts, and the handler must build the
 * Task. If either goes, the card stops saying the flow is served instead of going on saying it.
 */
const A2A_X402_URI = "https://github.com/google-agentic-commerce/a2a-x402/blob/main/spec/v0.2";
function a2aX402State() {
  const list = /export const A2A_X402_EXTENSION_URIS[^=]*=\s*\[([\s\S]*?)\];/.exec(a2a)?.[1] ?? "";
  const acceptsUri = list.includes(`"${A2A_X402_URI}"`);
  const buildsTask = /function x402TaskReply\s*\(/.test(a2a) && /TASK_STATE_INPUT_REQUIRED/.test(a2a);
  const readsPayload = /x402\.payment\.payload/.test(a2a);
  return acceptsUri && buildsTask && readsPayload ? "SERVED-ON-REQUEST" : "PUBLISHED-NOT-EMITTED";
}

/**
 * WHICH calls get a Task. The door issues one only for a narrowly defined public selection, because a
 * Task id is reversible base64url and must not carry a subject, a URL or any other paid input
 * (functions/api/a2a.ts x402PublicTaskInput). The first version of this entry said "a metered skill's
 * unpaid call is answered with a Task", which was true of one call and false of every other: a client
 * following the card would have waited for a Task id that never comes. So the limits are read from the
 * same function the door runs, and if that function stops looking the way this reads it, the producer
 * stops rather than printing limits nobody derived.
 */
function a2aX402TaskLimits() {
  const fn = /export function x402PublicTaskInput\s*\([\s\S]*?\n\}/.exec(a2a)?.[0];
  if (!fn) throw new Error("a2a.ts: x402PublicTaskInput not found — the card cannot say which calls get a payment Task");
  const tool = /if \(tool !== "([a-z_]+)"\) return false;/.exec(fn)?.[1];
  const oneKey = /Object\.keys\(input\)\.length !== 1/.test(fn) && /typeof input\.obligation !== "string"/.test(fn);
  const set = /const PUBLIC_BUNDLE_OBLIGATIONS = new Set\(\[([^\]]*)\]\)/.exec(a2a)?.[1];
  const obligations = set ? [...set.matchAll(/"([a-z0-9-]+)"/g)].map((m) => m[1]) : [];
  const context = /const PUBLIC_TASK_CONTEXT = \/\^\[A-Za-z0-9_-\]\{1,(\d+)\}\$\//.exec(a2a)?.[1];
  if (!tool || !oneKey || obligations.length === 0 || !context)
    throw new Error("a2a.ts: x402PublicTaskInput no longer has the shape this producer reads; update both together");
  return { tool, obligations, contextMax: Number(context) };
}

const EXTENSIONS = [
  {
    slug: "signed-receipts",
    uri: "https://councilof.ai/a2a/extensions/signed-receipts/v1/",
    required: false,
    lead: (state) =>
      state === "EMITTED"
        ? "Ed25519-signed task-outcome receipts, attached to responses from this agent."
        : "A DRAFT WE PUBLISH AND DO NOT YET EMIT: this agent attaches no receipt to a response today. "
        + "Declared because we author the specification, not because the door implements it.",
    tail:
      "Ed25519-signed task-outcome receipts plus a did:web key-trust convention for AgentCard signing "
      + "(A2A v1.0 §8.4). A receipt is evidence of what was claimed, not a certification, and a "
      + "signature over it is an integrity claim rather than a truth claim.",
  },
  {
    slug: "x402",
    uri: "https://councilof.ai/.well-known/x402.json",
    required: false,
    lead: () => "x402 discovery index for the agent pay rail (also GET /api/x402).",
    tail:
      // /feeds/receipts.xml was named here while it existed only on an unmerged branch. An agent
      // card is read by strangers, and a URL on it that 404s is a worse claim than a missing one:
      // it is the deployed-vs-written gap, published. What IS checkable is the chain — the
      // settlements are on Base with transaction hashes, and anyone can verify those without us.
      "Free door amount 0 at /api/free-door. Verification stays free. payTo is merchant not payer. "
      + "Self-settle is not revenue. Settlement is PROVEN on Base mainnet: transaction hashes are "
      + "published in docs/product/SETTLED-DOORS and verifiable on chain by anyone, independently "
      + "of this server. Measurement credential, never a grade.",
  },
  {
    // ADDED TO THE PRODUCER, 2026-09-06, because it was added to the ARTEFACT by #1663 and this
    // script rewrites capabilities.extensions WHOLESALE. The next regeneration would have deleted
    // a landed extension declaration with nothing reporting it — the artefact-and-producer rule
    // biting in the direction that removes work rather than the one that duplicates it.
    //
    // Text is #1663's own, unchanged: it was reviewed and merged, and it is careful about exactly
    // the thing that matters — a receipt proves this server signed those bytes, never that money
    // moved.
    slug: "offer-and-receipt",
    uri: "https://github.com/x402-foundation/x402/blob/69652a69798f0b08f95bef33318896e36e210f7e/specs/extensions/extension-offer-and-receipt.md",
    required: false,
    lead: (state) =>
      state === "CONDITIONAL"
        ? "x402 Offer & Receipt extension (v0.6), JWS profile — CONDITIONALLY EMITTED."
        : "x402 Offer & Receipt extension (v0.6), JWS profile — PUBLISHED, NOT EMITTED: the"
          + " settlement path does not currently sign, so treat the paragraph below as the"
          + " intended shape rather than what this server does today.",
    tail:
      "A signed offer is attached only when BOARD_SIGN_KEY_PKCS8_B64 is provisioned and an accepts[] "
      + "entry can be committed; otherwise the 402 carries csoai.offer_receipt with the gap and no "
      + "offer-receipt extension block. A signed receipt is attached only after facilitator-confirmed "
      + "settlement when the facilitator names a payer and the board key is available; otherwise the "
      + "paid artefact still delivers and receiptGap states why no signed receipt was attached. When "
      + "emitted, the format is jws, alg EdDSA, kid did:web:csoai.org#board-attestation-1, resolvable at "
      + "https://csoai.org/.well-known/did.json (an authorization mechanism the extension names "
      + "in section 4.5.1). eip712 is NOT emitted: the edge has no secp256k1 signer; when the optional "
      + "Ed25519 board key is provisioned it signs JWS. A format we cannot produce is better declared "
      + "missing than faked. A receipt "
      + "proves this server signed those bytes; it is not by itself proof that money moved, and "
      + "the transaction field, when present, is a claim to check against the chain.",
  },
  {
    // ADDED 2026-11-20 (discovery hygiene). The card's provider block said "CSOAI Ltd" with a URL and
    // nothing a stranger could look up. A2A v1.0 AgentProvider has exactly two fields (url,
    // organization), so the legal-entity identity cannot go there without inventing a field. An
    // AgentExtension carries `params` (google.protobuf.Struct) in the proto, so the identity travels
    // in a field the schema already has, and the register entry is the checkable source.
    slug: "provider-identity",
    uri: "https://councilof.ai/a2a/extensions/provider-identity/v1/",
    required: false,
    lead: () => "Legal-entity identity of the provider named in provider.organization.",
    tail:
      "CSOAI Ltd, a private limited company on the UK Companies House register, company number 16939677. "
      + "Check it at the register, not here: the registryUrl in params is the public Companies House entry. "
      + "Identity of the publisher, not an accreditation of anything it publishes.",
    params: {
      legalName: "CSOAI Ltd",
      registry: "UK Companies House",
      companyNumber: "16939677",
      registryUrl: "https://find-and-update.company-information.service.gov.uk/company/16939677",
      website: "https://councilof.ai",
    },
  },
  {
    // ADDED 2026-12-05. POST /api/a2a has answered an x402 A2A client with a Task since #4658
    // (22 Nov 2026), and GET /api/a2a describes it since #4806. The card did not declare the
    // extension, so a client that discovers us through the card, as the a2a-x402 specification
    // tells it to, never learned the flow exists and never sent the header that activates it.
    // required:false is the truth: a client that does not activate it gets the Message it always got.
    slug: "a2a-x402",
    uri: A2A_X402_URI,
    required: false,
    lead: (state) =>
      state === "SERVED-ON-REQUEST"
        ? "a2a-x402 payments extension (v0.2) — SERVED WHEN A REQUEST ACTIVATES IT, on POST /api/a2a."
        : "a2a-x402 payments extension (v0.2) — PUBLISHED, NOT SERVED: the door does not currently build"
          + " the payment Task, so treat the paragraph below as the intended shape rather than what this"
          + " agent does today.",
    tail: ({ tool, obligations, contextMax }) =>
      "Activate it with the X-A2A-Extensions (or A2A-Extensions) header naming this URI; the two v0.1 URIs "
      + "are accepted as well. A TASK IS ISSUED FOR ONE CALL ONLY: the " + tool + " skill with exactly one input, "
      + "obligation, set to " + obligations.slice(0, -1).join(", ") + " or " + obligations.at(-1) + ", and a contextId that, "
      + "when sent, is 1 to " + contextMax + " letters, digits, hyphens or underscores. The Task id is reversible "
      + "base64url, not encrypted, so nothing else may ride in it. Every other metered call, activated or not — "
      + "another metered skill, or " + tool + " with a subject or any further input — is answered with a Message "
      + "carrying the same x402 challenge, and is paid on the Message path: send the same selector again with "
      + "the PaymentPayload object in metadata[\"x402.payment.payload\"]. Do not wait for a Task id there. For the "
      + "one eligible call, the unpaid reply is a Task in state input-required whose status message carries "
      + "x402.payment.required, and nothing is charged. Pay by sending a Message that names that taskId with the "
      + "PaymentPayload object in metadata[\"x402.payment.payload\"]; the reply is the same Task, completed with "
      + "x402.payment.receipts when the route reports a settlement, or failed with x402.payment.error and the "
      + "route's reason. The Task is not stored: its id carries the request, GetTask answers TaskNotFound, and "
      + "only the paying or rejecting Message is answered. Without the header every reply is a Message, as before. "
      + "Free skills are never gated and verification stays free. Declaring this is not a claim that "
      + "anyone has paid: a Task proves this agent answered, and a receipt is a claim to check against the chain.",
  },
];

const published = existsSync(EXT_DIR) ? readdirSync(EXT_DIR) : [];
const out = EXTENSIONS.map((e) => {
  const state = e.slug === "signed-receipts" ? stateOf(e.slug)
    : e.slug === "offer-and-receipt" ? x402ReceiptState()
    : e.slug === "a2a-x402" ? a2aX402State()
    : "EMITTED";
  // A tail that depends on the door's limits is a function of them; the others are fixed text.
  const tail = typeof e.tail === "function" ? e.tail(a2aX402TaskLimits()) : e.tail;
  const ext = { uri: e.uri, required: e.required, description: `${e.lead(state)} ${tail}`.replace(/\s+/g, " ").trim() };
  // AgentExtension.params (proto field 4) is written only for an entry that declares it.
  return e.params ? { ...ext, params: e.params } : ext;
});

const cardSource = readFileSync(CARD, "utf8");
const card = JSON.parse(cardSource);
const before = JSON.stringify(card.capabilities.extensions);
card.capabilities.extensions = out;
const after = JSON.stringify(out);
const blob = JSON.stringify(card, null, 2) + "\n";
const canonicalBlob = before === after ? cardSource : blob;
const aliasMatches = existsSync(ALIAS) && readFileSync(ALIAS, "utf8") === canonicalBlob;

console.log(`  extensions: ${out.length}   published dirs: ${published.join(", ") || "none"}`);
for (const e of out) console.log(`    ${e.uri}\n      ${e.description.slice(0, 96)}…`);
if (before === after && aliasMatches) { console.log("  unchanged"); process.exit(0); }
if (DRY) {
  console.log(aliasMatches ? "  --dry: extension change; nothing written" : "  --dry: alias differs; nothing written");
  process.exit(0);
}
if (before !== after) writeFileSync(CARD, blob);
// the alias must serve the SAME BYTES; a card that differs by path is two cards
writeFileSync(ALIAS, canonicalBlob);
console.log(before === after ? "  repaired agent.json alias (same bytes)" : "  wrote agent-card.json and agent.json (same bytes)");
console.log("  NEXT: python3 scripts/adapters/agent_card_jws.py   # the signing input describes the card that is served");
