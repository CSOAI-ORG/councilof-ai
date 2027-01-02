/**
 * Shared fail-closed Capsule-x402 v2 door runtime for functions/api/capsule/*.ts.
 *
 * Enforces every estate invariant in one place:
 *   1. PATH-SCOPED 402 PRIVACY: resource.url and accepts[].resource carry the bare path
 *      (never a buyer's query target), matching OFFERS[path].pathScoped in /.well-known/x402.json.
 *   2. UNPAID DISCOVERY BEFORE WORK: an unpaid GET without ?preview=1 or ?invoice=gbp answers 402
 *      immediately with the canonical description so Bazaar indexers and offline parity tests
 *      discover the door without touching external networks.
 *   3. FREE PREVIEW (?preview=1): executes the deterministic check and returns HTTP 200 unsigned,
 *      with zero price strings and explicit verification links.
 *   4. GBP INVOICE HANDOFF (?commissioned_by=<org>&invoice=gbp): validates org syntax, persists
 *      `invoice:<ISO>:<ref>` to LEADS KV via recordInvoiceHandoff when bound, and issues the
 *      card-v0 record under mode "invoice-gbp" with zero currency literals.
 *   5. READ BEFORE SETTLE ON X-PAYMENT: runs the computation first; if input is invalid or the
 *      measurement returns UNCHECKABLE, returns 400/402 without calling facilitator /settle.
 *   6. <= 3 KB CANONICAL LEAF & ED25519 SIGNING: signs under did:web:csoai.org#board-attestation-1
 *      when BOARD_SIGN_KEY_PKCS8_B64 is provisioned; otherwise emits sig_ed25519: null honestly.
 */
import { postObservationState, postSettlementStore } from "../_bookkeeping_budget";
import { recordPaidResponse } from "../_x402_delivery_record";
import {
  verifyX402Payment,
  x402Accepts,
  buildPaymentRequiredV2,
  declareBazaarHttpGet,
  paymentRequiredResponseSigned,
  hasPaymentHeader,
  CSOAI_LID,
  type X402Env,
} from "../_x402";
import { railMode } from "../_x402_config";
import { invoiceHandoff } from "../_invoice_handoff";
import { signPayload, cardV0, sha256Hex, canonicalBytes, PAYLOAD_CAP_BYTES } from "../../_lib/cardSign";

async function recordCapsuleInvoiceLead(
  reference: string,
  what: string,
  commissionedBy: string,
  observedAt: string,
  leads?: KVNamespace,
) {
  const base = invoiceHandoff(reference, what);
  if (!leads) return base;
  try {
    await leads.put(
      `invoice:${observedAt}:${reference}`,
      JSON.stringify({
        kind: "invoice_handoff",
        reference,
        what,
        commissioned_by: commissionedBy,
        created_at: observedAt,
      }),
    );
    return {
      ...base,
      recorded: true as const,
      recorded_note: "Invoice request reference recorded in LEADS datastore for owner invoicing.",
    };
  } catch {
    return base;
  }
}

export type CapsuleEnv = X402Env & {
  BOARD_SIGN_KEY_PKCS8_B64?: string;
  REVENUE_KV?: KVNamespace;
  LEADS?: KVNamespace;
  HITL_KV?: KVNamespace;
};

export type CapsuleComputation =
  | {
      ok: false;
      status: 400 | 422;
      error: string;
      reason: string;
    }
  | {
      ok: true;
      uncheckable?: boolean;
      uncheckableReason?: string;
      subject: string;
      state: string;
      capsulePayload: Record<string, unknown>;
      detail?: Record<string, unknown>;
      sourceUrls: string[];
      unmeasured?: string[];
      tags?: string[];
    };

export type CapsuleDoorSpec = {
  path: string;
  schema: string;
  surface: string;
  skuId: string;
  skuBand: string;
  productId: string;
  invoicePrefix: string;
  invoiceWhat: string;
  serviceName: string;
  description: string;
  deliverable: string;
  tags: string[];
  never: string[];
  exampleQueryParams: Record<string, string>;
  queryParamsSchema: {
    properties: Record<string, Record<string, unknown>>;
    required?: string[];
  };
  outputExample: Record<string, unknown>;
  compute: (request: Request, url: URL, env: CapsuleEnv) => Promise<CapsuleComputation>;
};

const ORG_RE = /^[A-Za-z0-9][A-Za-z0-9 .,&'()_/-]{1,79}$/;

export const jsonResponse = (body: unknown, status = 200, extraHeaders: Record<string, string> = {}) =>
  new Response(JSON.stringify(body, null, 2), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": "no-store",
      "access-control-allow-origin": "*",
      ...extraHeaders,
    },
  });

export function checkPublicHttpsUrl(raw: string): { ok: true; url: URL } | { ok: false; reason: string } {
  let u: URL;
  try {
    u = new URL(raw);
  } catch {
    return { ok: false, reason: "target is not a valid URL" };
  }
  if (u.protocol !== "https:") return { ok: false, reason: "target must use https://" };
  if (u.username || u.password) return { ok: false, reason: "target must not carry credentials" };
  if (u.port && u.port !== "443") return { ok: false, reason: "target must use default port 443" };
  const h = u.hostname.toLowerCase();
  if (
    h === "localhost" ||
    !h.includes(".") ||
    /\.(localhost|local|internal|lan|home|arpa)$/.test(h) ||
    /^(127\.|10\.|0\.|169\.254\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|\[?::1\]?$|\[?fc|\[?fd)/.test(h) ||
    /^\d+\.\d+\.\d+\.\d+$/.test(h) ||
    h.includes(":")
  ) {
    return { ok: false, reason: "target must be a public DNS hostname" };
  }
  return { ok: true, url: u };
}

export async function runCapsuleDoor(request: Request, env: CapsuleEnv, spec: CapsuleDoorSpec): Promise<Response> {
  const url = new URL(request.url);
  const origin = url.origin;
  const resourceUrl = `${origin}${spec.path}`;
  const preview = url.searchParams.get("preview") === "1";
  const invoiceMode = (url.searchParams.get("invoice") || "").toLowerCase() === "gbp";
  const commissionedBy = (url.searchParams.get("commissioned_by") || "").trim();

  const accepts = x402Accepts(env, resourceUrl, {
    skuId: spec.skuId,
    tier: spec.skuBand,
    description: spec.description,
    productId: spec.productId,
  });
  const bazaar = declareBazaarHttpGet({
    method: "GET",
    queryParams: spec.exampleQueryParams,
    queryParamsSchema: spec.queryParamsSchema,
    outputExample: spec.outputExample,
  });

  const buildChallenge = (reason: string, extra: Record<string, unknown> = {}) => {
    const qs = new URLSearchParams({ ...spec.exampleQueryParams, preview: "1" }).toString();
    const paymentRequired = buildPaymentRequiredV2({
      resourceUrl,
      description: spec.description,
      serviceName: spec.serviceName,
      tags: spec.tags,
      accepts,
      bazaar,
      csoai: {
        schema: spec.schema,
        per: "request",
        lid: CSOAI_LID,
        never: spec.never,
        deliverable: spec.deliverable,
        free_preview: `${resourceUrl}?${qs}`,
        free_verification: [`${origin}/gspc-verify`, `${origin}/api/verify`],
        invoice_gbp: `${resourceUrl}?commissioned_by=<organisation>&invoice=gbp`,
        rail: railMode(env),
        catalog: `${origin}/api/x402`,
        not_paid_reason: reason,
        ...extra,
      },
    });
    return paymentRequiredResponseSigned(paymentRequired, env);
  };

  // Unpaid bare request without preview or invoice: answer 402 cleanly without touching external hosts.
  if (!preview && !invoiceMode && !hasPaymentHeader(request)) {
    const probe = await verifyX402Payment(request, env, resourceUrl, accepts[0], { bazaar });
    return buildChallenge(probe.reason);
  }

  if (invoiceMode && (!commissionedBy || !ORG_RE.test(commissionedBy))) {
    return jsonResponse(
      {
        schema: spec.schema,
        error: "bad_request",
        reason: "invoice=gbp requires commissioned_by=<organisation name, 2-80 safe chars>",
        settled: false,
      },
      400,
    );
  }

  const computed = await spec.compute(request, url, env);
  if (computed.ok === false) {
    return jsonResponse(
      {
        schema: spec.schema,
        error: computed.error,
        reason: computed.reason,
        settled: false,
      },
      computed.status,
    );
  }

  const observedAt = new Date().toISOString().replace(/\.\d{3}Z$/, "Z");
  const capsuleDigest = await sha256Hex(canonicalBytes(computed.capsulePayload));

  if (preview) {
    return jsonResponse({
      schema: spec.schema,
      kind: "preview",
      surface: spec.surface,
      subject: computed.subject,
      state: computed.state,
      observed_at: observedAt,
      capsule: {
        ...computed.capsulePayload,
        preview: true,
        capsule_id: null,
        preview_digest_sha256: capsuleDigest,
      },
      ...(computed.detail ? { detail: computed.detail } : {}),
      doctrine: "measurement, never certification; verification is free forever",
      authority_state: "NONE: measurement and evidence assembly only; grants zero execution authority",
      buy: {
        resource: resourceUrl,
        invoice_gbp: `${resourceUrl}?commissioned_by=<organisation>&invoice=gbp`,
        catalog: `${origin}/api/x402`,
      },
      verify_free: `${origin}/gspc-verify`,
      rail: railMode(env),
    });
  }

  // READ BEFORE SETTLE: never settle x402 or raise an invoice reference on an UNCHECKABLE target read.
  if (computed.uncheckable) {
    if (invoiceMode) {
      return jsonResponse(
        {
          schema: spec.schema,
          error: "uncheckable_before_invoice",
          reason: computed.uncheckableReason || "target read returned UNCHECKABLE; no invoice reference issued",
          state: computed.state,
          capsule: computed.capsulePayload,
          payment_taken: false,
        },
        422,
      );
    }
    return buildChallenge(
      `read before settle: ${computed.uncheckableReason || "UNCHECKABLE"}. Payment was not sent to facilitator.`,
      { read_before_settle: { state: computed.state, reason: computed.uncheckableReason || "UNCHECKABLE", settled: false } },
    );
  }

  let paymentRecord: Record<string, unknown>;
  let paymentResponseHeader: string | undefined;
  let paidVerify: Awaited<ReturnType<typeof verifyX402Payment>> | null = null;

  if (invoiceMode) {
    const refDigest = await sha256Hex(
      new TextEncoder().encode(`${spec.path}|${commissionedBy}|${computed.subject}|${capsuleDigest}`),
    );
    const reference = `${spec.invoicePrefix}-${refDigest.slice(0, 12).toUpperCase()}`;
    paymentRecord = {
      mode: "invoice-gbp",
      reference,
      commissioned_by: commissionedBy,
    };
  } else {
    paidVerify = await verifyX402Payment(request, env, resourceUrl, accepts[0], { bazaar });
    if (!paidVerify.ok) return buildChallenge(paidVerify.reason);
    paymentRecord = {
      mode: "x402",
      network: paidVerify.settlement?.network || null,
      transaction: paidVerify.settlement?.transaction || null,
      payer: paidVerify.settlement?.payer || null,
    };
    paymentResponseHeader = paidVerify.paymentResponse;
    Object.defineProperty(paymentRecord, "observationBudget", {
      value: paidVerify.observationBudget,
      enumerable: false,
    });
  }

  const leafPayload: Record<string, unknown> = {
    schema: spec.schema,
    surface: spec.surface,
    subject: computed.subject,
    state: computed.state,
    observed_at: observedAt,
    capsule_id: capsuleDigest,
    capsule: computed.capsulePayload,
    authority_state: "NONE",
    rail_mode: paymentRecord.mode,
  };

  if (canonicalBytes(leafPayload).byteLength > PAYLOAD_CAP_BYTES) {
    // Trim verbose arrays inside capsule while keeping every deterministic digest & state intact.
    leafPayload.capsule = {
      capsule_sha256: capsuleDigest,
      state: computed.state,
      subject: computed.subject,
      summary: computed.capsulePayload.summary ?? null,
    };
  }

  const leaf = await signPayload(leafPayload, env.BOARD_SIGN_KEY_PKCS8_B64);
  const tx = typeof paymentRecord.transaction === "string" ? paymentRecord.transaction : null;
  const card = cardV0({
    surface: spec.surface,
    subject: computed.subject,
    as_of: observedAt,
    source_urls: [resourceUrl, ...computed.sourceUrls, ...(tx ? [`https://basescan.org/tx/${tx}`] : [])],
    payload: leafPayload,
    leaf,
    tags: [`rail:${String(paymentRecord.mode)}`, `sku:${spec.skuId}`, ...(computed.tags || [])],
    unmeasured: computed.unmeasured || [],
  });

  if (env.REVENUE_KV && paymentRecord.mode === "x402") {
    try {
      const store = postSettlementStore(env.REVENUE_KV, paymentRecord);
      const n = Number((await store.get("count:issuances")) || "0") + 1;
      await store.put("count:issuances", String(n));
      await store.put(`capsule:${spec.skuId}:${leaf.sha256}`, JSON.stringify({ subject: computed.subject, state: computed.state, as_of: observedAt }));
    } catch {
      /* tally failure never blocks delivery */
    }
  }

  const invoiceBlock =
    paymentRecord.mode === "invoice-gbp"
      ? {
          invoice: {
            issuer: "CSOAI LTD (Companies House 16939677), 3rd Floor 86-90 Paul Street, London EC2A 4NE",
            currency: "GBP",
            reference: paymentRecord.reference,
            amount: null,
            amount_note: "stated on the owner-issued invoice, never by this Function",
            ...(await recordCapsuleInvoiceLead(
              String(paymentRecord.reference),
              `${spec.invoiceWhat} (${computed.subject})`,
              commissionedBy,
              observedAt,
              env.LEADS,
            )),
          },
        }
      : {};

  const response = jsonResponse(
    {
      schema: spec.schema,
      mode: paymentRecord.mode,
      surface: spec.surface,
      subject: computed.subject,
      state: computed.state,
      capsule_id: capsuleDigest,
      card,
      ...(computed.detail ? { detail: computed.detail } : {}),
      signed: Boolean(leaf.sig_ed25519),
      unsigned_reason: leaf.sig_ed25519 ? null : leaf.unsigned_reason,
      bytes: leaf.bytes,
      payment: paymentRecord,
      ...invoiceBlock,
      verify: `${origin}/gspc-verify`,
      verify_api: `${origin}/api/verify`,
      doctrine: "Measurement and evidence assembly only; never a conformity certificate, grade, or execution grant.",
    },
    200,
    {
      "x-csoai-capsule-id": capsuleDigest,
      "x-csoai-signed": leaf.sig_ed25519 ? "true" : "false",
      ...(paymentResponseHeader ? { "x-payment-response": paymentResponseHeader } : {}),
    },
  );

  if (paymentRecord.mode === "x402" && paidVerify) {
    return recordPaidResponse(response, {
      kv: env.REVENUE_KV,
      observationState: postObservationState(paymentRecord),
      buyer: paidVerify.buyer,
      buyerState: paidVerify.purchaseState,
      paymentResponse: paymentResponseHeader,
      transaction: tx,
      resource: resourceUrl,
      confirmedPaid: true,
      successfulOutput: true,
    });
  }
  return response;
}
