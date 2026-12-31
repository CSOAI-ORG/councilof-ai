import { postSettlementStore, postObservationState } from "../_bookkeeping_budget";
import { captureBuyerRequest, type SettledBuyer } from "../_buyer_purchase";
import { recordPaidResponse } from "../_x402_delivery_record";
/**
 * /api/art50/marking-evidence — the Article 50 marking-evidence pack.
 *
 * ONE QUESTION, MEASURED BY BYTES: does this generative output carry a machine-readable mark that
 * the named methods can DETECT, right now? The answer reports point-in-time observations and
 * fetched_at, beside the verbatim Article 50(2) text (hash + EUR-Lex URL) and the dates it turns
 * on, each with its verbatim basis (see functions/_lib/art50Law.ts). A record is Ed25519-signed
 * under did:web:csoai.org#board-attestation-1 when signing succeeds with the Pages key; inspect
 * signed and unsigned_reason, then verify any signature. Neither a reported time nor a signature establishes
 * independent observation, signer identity, root inclusion or an independently verified timestamp.
 * This is not a conformity opinion, a guarantee or a certificate.
 *
 *   GET  ?url=<https://…>                      fetch the bytes (≤ 20 MiB), measure
 *   POST <raw bytes>                           buyer-supplied bytes (any non-JSON content-type)
 *   POST {"url"|"bytes_b64"|"manifest_b64"}    JSON form; manifest_b64 = manifest-only mode
 *
 *   &preview=1&publisher_check=1               FREE: explicitly check the official publisher validators at use
 *   &preview=1                                 FREE: the same measurement, unsigned, no card sha
 *   (no flag)                                  x402 rail: 402 challenge (price lives only there)
 *                                              → paid: card-v0 leaf; inspect signature state
 *   &commissioned_by=<org>&invoice=gbp         invoice rail: pack now, payment
 *                                              {mode:"invoice-gbp", reference:"CSOAI-A50-<id>"} —
 *                                              the owner invoices in GBP; no price stated here.
 *
 * SCOPE, IN EVERY PACK (owner-approved, 7 Oct 2026; functions/_lib/art50Scope.ts): the pack detects C2PA
 * and IPTC metadata only; NOT_DETECTED does not mean "unmarked", because Article 50(2) is
 * technology-neutral; and CSOAI is a C2PA member. The preview, the 402 and the delivered pack carry
 * `scope`, and the signed leaf carries its short form.
 *
 * WORDING RULE (binding): results read "marking not detected by method <z>". Never "absent",
 * never "non-compliant"/"compliant"/"certified"/"safe". Watermarks are spoofable and strippable,
 * so the pack attests DETECTION at a time, never a guarantee about the generator.
 *
 * WHAT IS DETERMINISTIC (functions/_lib/c2pa.ts): C2PA manifest-store presence, assertion hashes,
 * the c2pa.hash.data hard binding, and the COSE_Sign1 claim signature under the leaf's own key;
 * IPTC DigitalSourceType from XMP. WHAT IS UNCHECKABLE (and why, in `gaps`): chain trust (no trust
 * list bundled), SynthID and every keyed watermark (no public key-free detector), and the
 * open-source DWT-DCT detector (public, but not implemented in this Function). An input whose C2PA
 * structure exceeds the parser's resource budget is UNCHECKABLE too: the free preview says so with
 * the reason, and the x402 and invoice rails refuse it (422, payment_taken: false) before any
 * payment is verified or an invoice reference is made.
 */
import { headFromGet } from "../_head";
import { verifyX402Payment, x402Accepts, buildPaymentRequiredV2, declareBazaarHttpGet, paymentRequiredResponseSigned, hasPaymentHeader, CSOAI_LID, type X402Env } from "../_x402";
import { railMode } from "../_x402_config";
import { signPayload, cardV0, canonicalBytes, PAYLOAD_CAP_BYTES } from "../../_lib/cardSign";
import { inspectC2pa, sha256, xmpDigitalSourceType, type C2paInspection } from "../../_lib/c2pa";
import { base64ToBytes } from "../../_lib/base64";
import { ART50_SOURCES, ART50_DATES, art50LawBlock, art50TextSha256 } from "../../_lib/art50Law";
import { invoiceHandoff, recordInvoiceRequest, INVOICE_CONTACT } from "../_invoice_handoff";
import { ART50_MARKING_EVIDENCE_DESCRIPTION } from "../_x402_descriptions";
import { ART50_SCOPE, ART50_SCOPE_SIGNED } from "../../_lib/art50Scope";
import { mapBindingsFor, BINDING_NOTE } from "../../_lib/provisionBinding";

import { frozenComparisonReceipt, type AssetBinding } from "../../_lib/frozenComparisonReceipt";

type Env = X402Env & { ASSETS?: AssetBinding; BOARD_SIGN_KEY_PKCS8_B64?: string; REVENUE_KV?: KVNamespace; LEADS?: KVNamespace };

export const KIND = "csoai.art50.marking-evidence/0.1";
/** The route mapping is pinned by the corpus. Issued leaves commit to the complete comparison
 * receipt by digest; the pack's law block retains the receipt without exhausting the 3 KiB leaf. */
export const PROVISIONS = mapBindingsFor(null, KIND);
const provisionsBlock = { provisions: PROVISIONS, provisions_note: BINDING_NOTE };
export const SURFACE = "art50.marking-evidence";
const SKU = "art50_marking_evidence";
const MAX_BYTES = 20 * 1024 * 1024;
const ORG_RE = /^[A-Za-z0-9][A-Za-z0-9 .,&'()_/-]{1,79}$/;

const json = (body: unknown, status = 200, extra: Record<string, string> = {}) =>
  new Response(JSON.stringify(body, null, 2), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", "access-control-allow-origin": "*", ...extra },
  });

// ───────────────────────────── input ─────────────────────────────
type Input = {
  bytes: Uint8Array | null;
  manifest: Uint8Array | null;
  source: "url" | "upload" | "manifest-only" | null;
  url: string | null;
  http: { status: number; content_type: string | null; content_length: number | null } | null;
  error: string | null;
};

function urlAllowed(u: URL): string | null {
  if (u.protocol !== "https:" && u.protocol !== "http:") return "url must be http(s)";
  const h = u.hostname.toLowerCase();
  if (h === "localhost" || h.endsWith(".localhost") || h.endsWith(".internal") || /^(127\.|10\.|0\.|169\.254\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|\[?::1\]?$|\[?fc|\[?fd)/.test(h)) {
    return "url must be public";
  }
  return null;
}

async function fetchAsset(raw: string): Promise<Input> {
  let u: URL;
  try {
    u = new URL(raw);
  } catch {
    return { bytes: null, manifest: null, source: null, url: raw, http: null, error: "url not parseable" };
  }
  const bad = urlAllowed(u);
  if (bad) return { bytes: null, manifest: null, source: null, url: raw, http: null, error: bad };
  const ctl = new AbortController();
  const t = setTimeout(() => ctl.abort(), 20_000);
  try {
    const r = await fetch(u.toString(), { signal: ctl.signal, redirect: "follow", headers: { accept: "*/*", "user-agent": "csoai-art50-marking-evidence/0.1 (+https://councilof.ai)" } });
    const http = { status: r.status, content_type: r.headers.get("content-type"), content_length: r.headers.get("content-length") ? Number(r.headers.get("content-length")) : null };
    if (!r.ok) return { bytes: null, manifest: null, source: null, url: raw, http, error: `fetch returned HTTP ${r.status}` };
    if (http.content_length != null && http.content_length > MAX_BYTES) return { bytes: null, manifest: null, source: null, url: raw, http, error: `content-length ${http.content_length} exceeds ${MAX_BYTES} byte cap` };
    const buf = new Uint8Array(await r.arrayBuffer());
    if (buf.byteLength > MAX_BYTES) return { bytes: null, manifest: null, source: null, url: raw, http, error: `body ${buf.byteLength} exceeds ${MAX_BYTES} byte cap` };
    if (buf.byteLength === 0) return { bytes: null, manifest: null, source: null, url: raw, http, error: "empty body" };
    return { bytes: buf, manifest: null, source: "url", url: raw, http, error: null };
  } catch (e) {
    return { bytes: null, manifest: null, source: null, url: raw, http: null, error: `fetch failed: ${(e as Error).name || e}` };
  } finally {
    clearTimeout(t);
  }
}

async function readInput(request: Request, url: URL): Promise<Input> {
  const none: Input = { bytes: null, manifest: null, source: null, url: null, http: null, error: null };
  if (request.method === "POST") {
    const ct = (request.headers.get("content-type") || "").toLowerCase();
    if (ct.includes("application/json")) {
      let body: Record<string, unknown>;
      try {
        body = (await request.json()) as Record<string, unknown>;
      } catch {
        return { ...none, error: "body must be JSON" };
      }
      if (typeof body.bytes_b64 === "string" && body.bytes_b64) {
        try {
          const b = base64ToBytes(body.bytes_b64);
          if (b.byteLength === 0) return { ...none, error: "bytes_b64 decodes to an empty body" };
          if (b.byteLength > MAX_BYTES) return { ...none, error: `bytes_b64 exceeds ${MAX_BYTES} byte cap` };
          return { ...none, bytes: b, source: "upload" };
        } catch {
          return { ...none, error: "bytes_b64 not decodable" };
        }
      }
      if (typeof body.manifest_b64 === "string" && body.manifest_b64) {
        try {
          const manifest = base64ToBytes(body.manifest_b64);
          if (manifest.byteLength === 0) return { ...none, error: "manifest_b64 decodes to an empty body" };
          if (manifest.byteLength > MAX_BYTES) return { ...none, error: `manifest_b64 exceeds ${MAX_BYTES} byte cap` };
          return { ...none, manifest, source: "manifest-only" };
        } catch {
          return { ...none, error: "manifest_b64 not decodable" };
        }
      }
      if (typeof body.url === "string" && body.url) return fetchAsset(body.url);
      return { ...none, error: "JSON body needs url, bytes_b64 or manifest_b64" };
    }
    const buf = new Uint8Array(await request.arrayBuffer());
    if (buf.byteLength === 0) return { ...none, error: "empty body" };
    if (buf.byteLength > MAX_BYTES) return { ...none, error: `body exceeds ${MAX_BYTES} byte cap` };
    return { ...none, bytes: buf, source: "upload" };
  }
  const q = (url.searchParams.get("url") || "").trim();
  if (q) return fetchAsset(q);
  return none;
}

// ───────────────────────────── measurement ─────────────────────────────
type Check = { method: string; result: string; note?: string };

/** The reason codes behind every UNCHECKABLE line. Short, because they ride inside the ≤3KB leaf. */
const GAPS: Record<string, string> = {
  "c2pa.chain-trust": "no C2PA trust list bundled; the leaf verifies its own signature only (anchor with c2patool --trust separately)",
  "watermark.synthid": "no public key-free detector: SynthID text detection needs the deployer's watermark keys (github.com/google-deepmind/synthid-text); image/audio/video detection is Google-hosted, not public",
  "watermark.keyed": "detectors published (Meta Stable Signature / Video Seal, github.com/facebookresearch/videoseal) but keyed to the deployer's private key; Digimarc/IMATAG proprietary",
  "watermark.dwtdct": "public detector exists (ShieldMnt/invisible-watermark, the Stable Diffusion 'SDV2' DWT-DCT mark) but is not implemented in this Function",
  "text.watermark": "no public detector for statistical text watermarks without the deployer's keys",
};

export type Measurement = {
  subject: { sha256: string | null; bytes: number | null; container: string; source: Input["source"]; url: string | null };
  checked: Check[];
  unmeasured: string[];
  gaps: Record<string, string>;
  statements: string[];
  detail: C2paInspection | null;
};

export async function measure(input: Input): Promise<Measurement> {
  const asset = input.bytes;
  const c2 = asset || input.manifest ? await inspectC2pa(asset, input.manifest ?? undefined) : null;
  const dst = asset ? xmpDigitalSourceType(asset) : null;
  const checked: Check[] = [];
  const unmeasured: string[] = [];
  const gaps: Record<string, string> = {};
  const statements: string[] = [];
  const gap = (k: string, why = GAPS[k]) => {
    unmeasured.push(k);
    gaps[k] = why;
  };

  if (c2) {
    const present = c2.manifest_store_present;
    if (c2.parser_budget_exceeded) {
      const reason = c2.signature.reason ?? "C2PA parser resource budget exceeded";
      checked.push({ method: "c2pa.manifest-store", result: "UNCHECKABLE", note: reason });
      statements.push("marking UNCHECKABLE by method c2pa.manifest-store: parser resource budget exceeded");
      gap("c2pa.manifest-store", reason);
      for (const method of ["c2pa.assertion-hashes", "c2pa.hard-binding", "c2pa.claim-signature"]) {
        checked.push({ method, result: "UNCHECKABLE", note: reason });
        gap(method, reason);
      }
    } else {
      checked.push({ method: "c2pa.manifest-store", result: present ? "DETECTED" : "NOT_DETECTED", ...(present ? { note: `${c2.manifest_count} manifest(s); active ${c2.active_manifest_label ?? "?"}; generator ${c2.claim?.claim_generator ?? "?"}` } : {}) });
      statements.push(present ? "marking detected by method c2pa.manifest-store" : "marking not detected by method c2pa.manifest-store");
    }
    if (present) {
      checked.push({ method: "c2pa.assertion-hashes", result: c2.assertion_hashes.status, ...(c2.assertion_hashes.reason ? { note: c2.assertion_hashes.reason } : { note: `${c2.assertion_hashes.checked} recomputed` }) });
      checked.push({ method: "c2pa.hard-binding", result: c2.data_hash.status, ...(c2.data_hash.reason ? { note: c2.data_hash.reason } : { note: `${c2.data_hash.binding} ${c2.data_hash.alg ?? ""} ${c2.data_hash.exclusions} exclusion(s)`.trim() }) });
      checked.push({ method: "c2pa.claim-signature", result: c2.signature.status, note: c2.signature.reason ?? `${c2.signature.cose_alg} by leaf ${c2.signature.leaf_cn ?? "?"}; chain ${c2.signature.chain_length ?? "?"}; timestamp ${c2.signature.timestamp ?? "?"}` });
      statements.push(`claim signature ${c2.signature.status}; hard binding ${c2.data_hash.status}; chain trust UNCHECKABLE`);
      if (c2.data_hash.status === "UNCHECKABLE") gap("c2pa.hard-binding", c2.data_hash.reason || "not recomputable");
    }
    gap("c2pa.chain-trust");
  } else {
    gap("c2pa.manifest-store", "no bytes or manifest supplied");
  }

  if (asset) {
    checked.push({ method: "iptc.digitalSourceType", result: dst ? "DETECTED" : "NOT_DETECTED", ...(dst ? { note: dst } : {}) });
    statements.push(dst ? `marking detected by method iptc.digitalSourceType (${dst})` : "marking not detected by method iptc.digitalSourceType");
  } else {
    gap("iptc.digitalSourceType", "asset bytes not supplied");
  }

  for (const k of ["watermark.synthid", "watermark.keyed", "watermark.dwtdct", "text.watermark"]) gap(k);
  statements.push("watermarks UNCHECKABLE by this Function (see gaps): a mark not detected here may still exist, and a mark detected here can be forged — detection at a time, not a guarantee");

  return {
    subject: {
      sha256: asset ? await sha256(asset) : input.manifest ? await sha256(input.manifest) : null,
      bytes: asset ? asset.byteLength : input.manifest ? input.manifest.byteLength : null,
      container: c2?.container ?? "unknown",
      source: input.source,
      url: input.url,
    },
    checked,
    unmeasured,
    gaps,
    statements,
    detail: c2,
  };
}

/**
 * HOW SHORT THE SIGNED LEAF'S FREE TEXT IS, BY LEVEL (7 Oct 2026). Level 0 is the historical shape.
 * signPayload refuses a payload over PAYLOAD_CAP_BYTES, and on the x402 rail it runs AFTER the
 * facilitator has settled — so a leaf that does not fit used to mean a buyer charged and handed a
 * bare 500 (measured on the pod: a re-saved AI JPEG with IPTC DETECTED and the C2PA notes at 120
 * characters came to 3,254 bytes). fitLeafPayload walks these levels until the leaf fits, and the
 * handler runs it BEFORE settlement with the widest payment block a settle can add. Only free text
 * shortens: every method, result, statement, gap code, the scope and the law block stay. The full
 * text rides in the response's `measurement` whenever a level above 0 was used.
 */
export const LEAF_TRIM_LEVELS = [
  { note: 120, statement: 200, gap: 150 },
  { note: 60, statement: 160, gap: 80 },
  { note: 0, statement: 120, gap: 40 },
  { note: 0, statement: 80, gap: 0 },
] as const;

/**
 * The widest payment block a settlement can put in the leaf, for the pre-settlement fit: an EVM
 * transaction hash is 66 characters and a Solana signature at most 88; payers are 42 or 44. Each
 * field here is longer than any of those, so a leaf that fits with this block fits with the real one.
 */
export const PAYMENT_BLOCK_WORST_CASE: Record<string, unknown> = {
  mode: "x402",
  network: "n".repeat(64),
  transaction: "t".repeat(132),
  payer: "p".repeat(132),
};

/** The signed leaf body at a trim level, the smallest level that fits the cap, or null when none does. */
export async function fitLeafPayload(
  m: Measurement,
  fetched_at: string,
  payment: Record<string, unknown> | null,
  cap: number = PAYLOAD_CAP_BYTES,
  regulatoryReceiptSha256?: string,
): Promise<{ payload: Record<string, unknown>; level: number; bytes: number } | null> {
  for (let level = 0; level < LEAF_TRIM_LEVELS.length; level++) {
    const payload = await leafPayload(m, fetched_at, payment, level);
    if (regulatoryReceiptSha256) payload.regulatory_context = { sha256: regulatoryReceiptSha256, current_law_claim_state: "REVIEW_REQUIRED" };
    const bytes = canonicalBytes(payload).byteLength;
    if (bytes <= cap) return { payload, level, bytes };
  }
  return null;
}

/** The signed leaf body. Kept under 3072 bytes by fitLeafPayload: statements + short notes, never the verbatim prose. */
async function leafPayload(m: Measurement, fetched_at: string, payment: Record<string, unknown> | null, level = 0): Promise<Record<string, unknown>> {
  const t = LEAF_TRIM_LEVELS[level];
  return {
    kind: KIND,
    attests: "point-in-time observations by methods in checked[] at the reported fetched_at; signature and root inclusion require separate checks — not a conformity opinion, not a guarantee",
    subject: { sha256: m.subject.sha256, bytes: m.subject.bytes, container: m.subject.container, source: m.subject.source },
    fetched_at,
    checked: m.checked.map((c) => (c.note && t.note > 0 ? { method: c.method, result: c.result, note: c.note.slice(0, t.note) } : { method: c.method, result: c.result })),
    statements: m.statements.slice(0, 4).map((s) => s.slice(0, t.statement)),
    scope: ART50_SCOPE_SIGNED,
    gaps: Object.fromEntries(Object.entries(m.gaps).map(([k, v]) => [k, v.slice(0, t.gap)])),
    ...(level > 0 ? { trim_level: level } : {}),
    law: {
      article: "Art 50(2) Reg (EU) 2024/1689",
      text_sha256: await art50TextSha256(),
      url: ART50_SOURCES.eur_lex,
      applies_from: ART50_DATES.applies_from,
      pre_existing_until: ART50_DATES.pre_existing_systems_until,
      pre_existing_basis: "Art 111(4) Reg (EU) 2024/1689, added by Reg (EU) 2026/1744 Art 1(39)(b)",
    },
    ...(payment ? { payment } : {}),
    lid: CSOAI_LID,
  };
}

async function invoiceReference(org: string, subjectSha: string | null, fetched_at: string): Promise<string> {
  const h = await sha256(new TextEncoder().encode(`${org}|${subjectSha ?? "-"}|${fetched_at}`));
  return `CSOAI-A50-${h.slice(0, 10).toUpperCase()}`;
}

// ───────────────────────────── handler ─────────────────────────────
const handle: PagesFunction<Env> = async ({ request, env }) => {
  const purchaseRequest=captureBuyerRequest(request);
  let buyer:SettledBuyer|undefined;let buyerState:string|undefined;
  const url = new URL(request.url);
  const origin = url.origin;
  const resourceUrl = new URL("/api/art50/marking-evidence", origin).toString();
  const preview = url.searchParams.get("preview") === "1";
  const invoice = url.searchParams.get("invoice") === "gbp";
  const org = (url.searchParams.get("commissioned_by") || "").trim();
  if (invoice && !ORG_RE.test(org)) {
    return json({ schema: KIND, error: "bad_request", reason: "invoice=gbp needs commissioned_by=<organisation> (2–80 chars of letters, digits, space . , & ' ( ) _ / -)" }, 400);
  }

  // THE CHALLENGE NAMES THE RESOURCE THE BUYER ASKED FOR, QUERY INCLUDED (2026-09-26). A GET is
  // priced per named output (`url=`), and this door used to advertise the bare path in
  // resource.url and accepts[].resource while every other door kept its query — so the facilitator
  // and any index heard of a different resource from the one paid for. A POST (bytes/manifest in
  // the body) has no query to keep. functions/.well-known/x402-listing-parity.test.ts pins it.
  const namedOutput = request.method === "GET" ? url.searchParams.get("url") : null;
  const challengeUrl = (() => {
    if (!namedOutput) return resourceUrl;
    const u = new URL(resourceUrl);
    u.searchParams.set("url", namedOutput);
    return u.toString();
  })();

  const input = await readInput(request, url);
  if (input.error) return json({ schema: KIND, error: "uncheckable", reason: input.error, url: input.url, http: input.http }, input.error.includes("cap") ? 413 : 400);
  if (!input.source) {
    if (preview) {
      return json(
        {
          schema: KIND,
          error: "bad_request",
          reason: "supply url=<https://…> or POST the bytes / a manifest to measure",
        },
        400,
      );
    }
    if (hasPaymentHeader(request)) {
      return json(
        {
          schema: KIND,
          error: "bad_request",
          reason: "supply url=<https://…> or POST the bytes / a manifest to measure before presenting payment",
        },
        400,
      );
    }
    const description = ART50_MARKING_EVIDENCE_DESCRIPTION;
    // The discovery 402 advertises the price a real request is charged (the pack), not another SKU's.
    const accepts = x402Accepts(env, challengeUrl, { skuId: SKU, tier: "pack", description });
    // Computed once, used twice: the 402 advertises this block and the paid path echoes the SAME
    // object into the PaymentPayload sent to the facilitator (specs/extensions/bazaar.md, Client
    // Behavior) — that echo is what gets a resource catalogued.
    const bazaar = declareBazaarHttpGet({
      method: "GET",
      queryParams: { url: "https://councilof.ai/og-image.png" },
      queryParamsSchema: {
        properties: {
          url: { type: "string", format: "uri", description: "HTTPS URL of the output to measure" },
          preview: { type: "string", const: "1" },
        },
        required: ["url"],
      },
      outputExample: { schema: KIND, measurement: { checked: [] } },
    });
    const payment = await verifyX402Payment(purchaseRequest, env, challengeUrl, accepts[0], { bazaar });
    if (!payment.ok) {
      return paymentRequiredResponseSigned(
        buildPaymentRequiredV2({
          resourceUrl: challengeUrl,
          description,
          serviceName: "CSOAI Art50 Marking",
          tags: ["art50", "marking", "c2pa", "x402"],
          accepts,
          bazaar,
          csoai: { schema: KIND, lid: CSOAI_LID, never: ["conformity", "certificate"] },
        }),
        env,
      );
    }
    return json(
      {
        schema: KIND,
        error: "bad_request",
        reason: "supply url=<https://…> or POST the bytes / a manifest to measure",
      },
      400,
    );
  }
  const fetched_at = new Date().toISOString();
  const m = await measure(input);
  // The free-preview self-link, when one exists: the same measurement, unsigned, for the
  // same input. A URL input re-measures by that URL; an upload / manifest-only input has
  // no URL to re-measure by, so the field is omitted rather than pointing at a bare
  // ?preview=1 (which is a 400 by design — no input to measure).
  const freePreview = input.url
    ? `${resourceUrl}?preview=1&url=${encodeURIComponent(input.url)}`
    : null;
  // No measurable input means no deliverable. Reject it before either the x402 facilitator or
  // invoice-reference path is entered; payment may never precede deliverability validation.
  if (!m) return json({ schema: KIND, error: "bad_request", reason: "supply url=<https://…> or POST the bytes / a manifest to measure" }, 400);

  const checkPublisher = !m.detail?.parser_budget_exceeded && (preview || hasPaymentHeader(request) || invoice);
  const regulatory = await frozenComparisonReceipt(env.ASSETS, new Date().toISOString(), PROVISIONS, checkPublisher);
  const law = {
    ...await art50LawBlock(), regulatory_context: regulatory.receipt,
    receipt_verification: "POST the complete pack to /api/verify to check the receipt digest alongside the card signature.",
  };
  const description = ART50_MARKING_EVIDENCE_DESCRIPTION;

  // FREE preview — the full measurement, unsigned. Nothing withheld but the signature.
  if (preview) {
    return json({
      schema: KIND,
      mode: "preview",
      publisher_check: "Add publisher_check=1 to this preview to request fresh checks of the named EU publisher representations.",
      signed: false,
      fetched_at,
      scope: ART50_SCOPE,
      measurement: m,
      ...provisionsBlock,
      law,
      how_to_commission: {
        x402: `${resourceUrl} (same request without preview=1 — the 402 carries the price)`,
        invoice_gbp: `${resourceUrl}?commissioned_by=<organisation>&invoice=gbp`,
      },
      note: "Preview: unsigned observations and explicit UNCHECKABLE limits; no signature or card.",
    });
  }

  if (m.detail?.parser_budget_exceeded) {
    return json({
      schema: KIND, error: "parser_resource_limit", state: "UNCHECKABLE",
      reason: m.detail.signature.reason, payment_taken: false,
      ...(freePreview ? { free_preview: freePreview } : {}),
    }, 422);
  }

  let payment: Record<string, unknown> | null = null;
  let paymentResponseHeader: string | undefined;
  let invoiceRecorded = false;
  if (invoice) {
    const reference = await invoiceReference(org, m.subject.sha256, fetched_at);
    payment = { mode: "invoice-gbp", reference, commissioned_by: org, currency: "GBP" };
    // Record it, so the quotation can say whether CSOAI actually has the request.
    invoiceRecorded = await recordInvoiceRequest(env.LEADS, {
      reference,
      sku: "art50_marking_evidence",
      what: "Article 50 marking evidence",
      commissioned_by: org,
    });
  } else {
    const accepts = x402Accepts(env, challengeUrl, { skuId: SKU, tier: "pack", description });
    // Computed once, used twice: the 402 advertises this block and the paid path echoes the SAME
    // object into the PaymentPayload sent to the facilitator (specs/extensions/bazaar.md, Client
    // Behavior) — that echo is what gets a resource catalogued.
    const bazaar = declareBazaarHttpGet({
      method: "GET",
      queryParams: { url: input.url || "https://example.org/output.jpg" },
      queryParamsSchema: {
        properties: {
          url: { type: "string", description: "Public URL of the generative output to measure (≤ 20 MiB); or POST the bytes" },
          preview: { type: "string", description: "1 = free unsigned measurement" },
        },
        required: ["url"],
      },
      outputExample: {
        schema: "https://councilof.ai/schema/card-v0.json",
        surface: SURFACE,
        payload: { kind: KIND, checked: [{ method: "c2pa.manifest-store", result: "NOT_DETECTED" }], statements: ["marking not detected by method c2pa.manifest-store"] },
        sig_ed25519: "<hex or null>",
        unmeasured: ["root_inclusion", "watermark.synthid"],
      },
    });
    // THE LEAF MUST FIT BEFORE ANY MONEY MOVES (7 Oct 2026). verifyX402Payment settles; a leaf too
    // big to sign after that is a buyer charged for nothing. The measurement is already known here,
    // so fit it now with the widest payment block a settle can add, and refuse before settling if
    // even the shortest level cannot fit.
    if (!(await fitLeafPayload(m, fetched_at, PAYMENT_BLOCK_WORST_CASE, PAYLOAD_CAP_BYTES, regulatory.sha256))) {
      return json(
        {
          schema: KIND,
          error: "undeliverable",
          reason: `this output's signed leaf cannot fit the ${PAYLOAD_CAP_BYTES}-byte cap at any trim level, so no payment is asked for or settled; the free preview still measures it`,
          payment_taken: false,
          ...(freePreview ? { free_preview: freePreview } : {}),
        },
        422,
      );
    }
    const paid = await verifyX402Payment(purchaseRequest, env, challengeUrl, accepts[0], { bazaar });
    if (!paid.ok) {
      const paymentRequired = buildPaymentRequiredV2({
        resourceUrl: challengeUrl,
        description,
        serviceName: "CSOAI Article 50 marking evidence",
        tags: ["article-50", "c2pa", "marking", "measurement", "x402"],
        accepts,
        bazaar,
        csoai: {
          schema: KIND,
          per: "pack (1 output × 1 point in time)",
          lid: CSOAI_LID,
          never: ["conformity opinion", "guarantee", "certificate", "grade"],
          deliverable: "one card-v0 leaf, surface art50.marking-evidence, ≤3KB payload, Ed25519-signed when the Pages key is present",
          scope: ART50_SCOPE,
          preview: m,
          regulatory_context: regulatory.receipt,
          ...(freePreview ? { free_preview: freePreview } : {}),
          invoice_gbp: `${resourceUrl}?commissioned_by=<organisation>&invoice=gbp`,
          rail: railMode(env),
          not_paid_reason: paid.reason,
          catalog: `${origin}/api/x402`,
        },
      });
      return paymentRequiredResponseSigned(paymentRequired, env);
    }
    payment = { mode: "x402", network: paid.settlement?.network || null, transaction: paid.settlement?.transaction || null, payer: paid.settlement?.payer || null };
    paymentResponseHeader = paid.paymentResponse;
    buyer=paid.buyer;buyerState=paid.purchaseState;
    Object.defineProperty(payment,"observationBudget",{value:paid.observationBudget,enumerable:false});
  }

  // PAID AND NOT SIGNED IS NEVER A BARE 500 (7 Oct 2026). By here the buyer has paid (x402 settled,
  // or an invoice marked paid). If the leaf still cannot be signed, the answer carries what was
  // measured, the payment as settled, a recorded failure and the refund path — never just an error.
  const paidNotSigned = async (reason: string): Promise<Response> => {
    const key = `art50-undelivered:${String(payment!.transaction ?? payment!.reference ?? fetched_at)}`;
    const failure = { at: fetched_at, reason, payment, subject_sha256: m.subject.sha256, url: m.subject.url };
    let recorded: string | null = null;
    if (env.REVENUE_KV) {
      try {
        await postSettlementStore(env.REVENUE_KV,payment!).put(key, JSON.stringify(failure));
        recorded = `REVENUE_KV ${key}`;
      } catch {
        recorded = null;
      }
    }
    const ref = String(payment!.transaction ?? payment!.reference ?? "(none named)");
    const subject = `CSOAI art50 paid, not delivered: ${ref}`;
    const body = `Payment: ${JSON.stringify(payment)}\nOutput sha256: ${m.subject.sha256 ?? "unknown"}\nAt: ${fetched_at}\nReason: ${reason}\n\nPlease refund this payment or re-issue the signed pack.`;
    return json(
      {
        schema: KIND,
        error: "paid_not_delivered",
        reason: `the signed pack could not be issued after payment: ${reason}`,
        payment_settled: payment!.mode === "x402" ? !!payment!.transaction || null : null,
        payment,
        delivered: "the measurement below, unsigned; no card was issued",
        scope: ART50_SCOPE,
        measurement: m,
        law,
        failure_recorded: recorded !== null,
        failure_record: recorded,
        refund: {
          how: `Email ${INVOICE_CONTACT} with the transaction or reference below. CSOAI LTD refunds the payment or re-issues the signed pack; do not pay again for the same output.`,
          reference: ref,
          contact: INVOICE_CONTACT,
          mailto: `mailto:${INVOICE_CONTACT}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`,
        },
        note: "Payment may have settled even though this answer is not 200. Check the transaction before retrying.",
      },
      500,
      paymentResponseHeader ? { "x-payment-response": paymentResponseHeader } : {},
    );
  };

  const fitted = await fitLeafPayload(m, fetched_at, payment, PAYLOAD_CAP_BYTES, regulatory.sha256);
  if (!fitted) return paidNotSigned(`payload exceeds the ${PAYLOAD_CAP_BYTES}-byte cap at every trim level`);
  const payload = fitted.payload;
  let leaf;
  try {
    leaf = await signPayload(payload, env.BOARD_SIGN_KEY_PKCS8_B64);
  } catch (e) {
    return paidNotSigned((e as Error).message);
  }
  const tx = payment.transaction as string | null | undefined;
  const card = cardV0({
    surface: SURFACE,
    subject: m.subject.sha256 ? `sha256:${m.subject.sha256}` : (m.subject.url ?? "unknown"),
    as_of: fetched_at,
    source_urls: [resourceUrl, ...(m.subject.url ? [m.subject.url] : []), ART50_SOURCES.eur_lex, ART50_SOURCES.eur_lex_2026_1744, ...(tx ? [`https://basescan.org/tx/${tx}`] : [])],
    payload,
    leaf,
    tags: [`rail:${payment.mode}`, `sku:${SKU}`, "article-50"],
    unmeasured: m.unmeasured,
  });

  if (env.REVENUE_KV) {
    try {
      const n = Number((await postSettlementStore(env.REVENUE_KV,payment!).get("count:issuances")) || "0") + 1;
      await postSettlementStore(env.REVENUE_KV,payment!).put("count:issuances", String(n));
      await postSettlementStore(env.REVENUE_KV,payment!).put(`art50:${leaf.sha256}`, JSON.stringify({ subject: m.subject.sha256, payment, as_of: fetched_at }));
    } catch {
      /* a tally failure never blocks a deliverable */
    }
  }

  return recordPaidResponse(json(
    {
      schema: KIND,
      mode: payment.mode,
      scope: ART50_SCOPE,
      card,
      law,
      detail: m.detail,
      ...(fitted.level > 0
        ? {
            measurement: m,
            leaf_trim: `the signed leaf's free text (notes, statements, gap reasons) was shortened to trim level ${fitted.level} of ${LEAF_TRIM_LEVELS.length - 1} to fit the ${PAYLOAD_CAP_BYTES}-byte cap; every method, result and gap code is kept, and the full text is in measurement`,
          }
        : {}),
      signed: !!leaf.sig_ed25519,
      unsigned_reason: leaf.sig_ed25519 ? null : leaf.unsigned_reason?.startsWith("BOARD_SIGN_KEY") ? "no signing key bound in the Pages env (BOARD_SIGN_KEY_PKCS8_B64); the leaf is issued unsigned and says so in unmeasured[]" : leaf.unsigned_reason,
      bytes: leaf.bytes,
      payment,
      ...(payment.mode === "invoice-gbp"
        ? {
            invoice: {
              issuer: "CSOAI LTD (Companies House 16939677), 3rd Floor 86-90 Paul Street, London EC2A 4NE",
              currency: "GBP",
              reference: payment.reference,
              amount: null,
              amount_note: "stated on the owner-issued invoice, never by this Function",
              // Nothing here records the request — see _invoice_handoff.ts. Naming the issuer
              // without saying that reads as "an invoice is coming", and none is, because no one
              // at CSOAI has been told this happened.
              ...invoiceHandoff(String(payment.reference), "Article 50 marking evidence", invoiceRecorded),
            },
          }
        : {}),
      verify: `${origin}/gspc-verify`,
      verify_how: "paste `card` into the free checker at /gspc-verify, or POST it to /api/verify; both read card-v0 leaves under the pinned did:web:csoai.org#board-attestation-1 key",
      note: "Point-in-time C2PA and IPTC metadata observations at the reported fetched_at (see scope). The signed field reports whether this record carries a signature; verify it under the stated key. A signature or reported time does not establish independent observation, signer identity, or an independently verified timestamp. Root inclusion requires separate evidence. Not a conformity opinion, not a guarantee, not a certificate.",
    },
    200,
    paymentResponseHeader ? { "x-payment-response": paymentResponseHeader } : {},
  ), { kv: env.REVENUE_KV, observationState:postObservationState(payment!), buyer, buyerState, paymentResponse:paymentResponseHeader, transaction: typeof payment.transaction === "string" ? payment.transaction : null, resource: challengeUrl, confirmedPaid: payment.mode === "x402", successfulOutput: true });
};

export const onRequestGet = handle;
export const onRequestPost = handle;

// HEAD answers as GET would, with no body and never with a payment (functions/api/_head.ts).
export const onRequestHead = headFromGet(handle);
