import { postSettlementStore, postObservationState } from "../_bookkeeping_budget";
import { recordPaidResponse, markPaidUndeliveredResponse } from "../_x402_delivery_record";
// functions/api/feeds/provider-diff.ts — the provider document diff feed.
//
//   free   GET /api/feeds/provider-diff                 → latest state per target + the recent diffs,
//                                                        read from /feeds/provider-diff/index.json
//                                                        (committed by the daily watcher). Never typed here.
//   free   GET /api/feeds/provider-diff?provider=openai → the same, filtered.
//   402    GET /api/feeds/provider-diff?history=1       → the signed historical batch (every diff leaf +
//                                                        its inclusion proof, assembled) behind an x402
//                                                        challenge. The amount lives ONLY in accepts[].
//   402    GET /api/feeds/provider-diff?invoice=gbp&commissioned_by=<org>
//                                                      → the same artefact, or a bespoke per-partner target
//                                                        list on the same method, settled by a CSOAI LTD
//                                                        invoice in GBP. No amount here; the invoice states it.
//
// What is sold: assembly + a durable independent signature over facts that are already public and
// recomputable for free (the leaves are in /feeds/provider-diff/leaves/, the signed copies in /cards/).
// What is never sold: a verdict on any change, a grade, the content of any page (never captured).
// Doctrine: measurement not certification; verify free forever; hash-only; buyer-led.
import { headFromGet } from "../_head";
import {
  verifyX402Payment,
  x402Accepts,
  buildPaymentRequiredV2,
  declareBazaarHttpGet,
  paymentRequiredResponseSigned,
  CSOAI_LID,
  type X402Env,
} from "../_x402";
import { railMode } from "../_x402_config";
import { SKUS } from "../_skus";
import { PROVIDER_DIFF_DESCRIPTION } from "../_x402_descriptions";
import { invoiceHandoff, recordInvoiceRequest } from "../_invoice_handoff";

type Env = X402Env & { REVENUE_KV?: KVNamespace; LEADS?: KVNamespace };

const SKU_ID = "provider_diff_feed";
const INDEX_PATH = "/feeds/provider-diff/index.json";
const STATE_PATH = "/feeds/provider-diff/state.json";
const ATTESTS = "the bytes at this URL changed between the two times shown — nothing about what changed or why";
const INVOICE_ISSUER = "CSOAI LTD (England and Wales, company 16939677), 3rd Floor 86-90 Paul Street, London EC2A 4NE";
const INVOICE_CONTACT = "contact@csoai.org";

type IndexDoc = {
  schema?: string;
  as_of?: string | null;
  normaliser?: string;
  n_targets?: number;
  n_runs?: number;
  counts?: Record<string, number>;
  last_run?: Record<string, unknown> | null;
  targets?: Array<Record<string, unknown> & { id: string; provider: string; surface: string }>;
  recent_diffs?: Array<Record<string, unknown> & { id: string; provider: string; surface: string }>;
  n_diffs_total?: number;
  doctrine?: unknown;
};

const json = (body: unknown, status = 200, extraHeaders: Record<string, string> = {}) =>
  new Response(JSON.stringify(body, null, 2), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": status === 200 ? "public, max-age=300" : "no-store",
      "access-control-allow-origin": "*",
      ...extraHeaders,
    },
  });

async function getJson<T>(u: string): Promise<
  | { ok: true; body: T; reason?: never }
  | { ok: false; reason: string; body?: never }
> {
  try {
    const r = await fetch(u);
    if (!r.ok) return { ok: false, reason: `HTTP ${r.status}` };
    return { ok: true, body: (await r.json()) as T };
  } catch (e) {
    return { ok: false, reason: (e as Error).message };
  }
}

/** A safe reference for an invoice line: letters, digits, dot, dash, underscore; ≤64 chars. */
function refToken(s: string | null): string | null {
  if (!s) return null;
  const t = s.trim().replace(/[^A-Za-z0-9._-]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 64);
  return t || null;
}

export const onRequestGet: PagesFunction<Env> = async ({ request, env }) => {
  const url = new URL(request.url);
  const origin = url.origin;
  const provider = (url.searchParams.get("provider") || "").toLowerCase().trim();
  const surface = (url.searchParams.get("surface") || "").toLowerCase().trim();
  const wantHistory = url.searchParams.get("history") === "1";
  const wantInvoice = (url.searchParams.get("invoice") || "").toLowerCase() === "gbp";
  const commissionedBy = refToken(url.searchParams.get("commissioned_by"));
  const resourceUrl = new URL("/api/feeds/provider-diff?history=1", origin).toString();

  const idx = await getJson<IndexDoc>(`${origin}${INDEX_PATH}`);
  const index: IndexDoc = idx.ok ? idx.body : {};
  const targets = (index.targets || []).filter(
    (t) => (!provider || t.provider === provider) && (!surface || t.surface === surface),
  );
  const diffs = (index.recent_diffs || []).filter(
    (d) => (!provider || d.provider === provider) && (!surface || d.surface === surface),
  );

  const sku = SKUS[SKU_ID];
  const free = {
    schema: "csoai.feeds.provider-diff/0.1",
    kind: "recent",
    one_line:
      "Hash-only, robots-honouring daily capture of AI-provider public documents (terms, usage policy, model cards, pricing, safety policy, Article 50 marking statements). A diff is a change of normalised sha256 between two captures. Content is never stored.",
    as_of: index.as_of ?? null,
    normaliser: index.normaliser ?? null,
    n_targets: index.n_targets ?? null,
    n_runs: index.n_runs ?? null,
    counts: index.counts ?? null,
    last_run: index.last_run ?? null,
    index_readable: idx.ok,
    ...(idx.ok ? {} : { index_unreadable: idx.reason, note: "No capture has been committed yet, or the index could not be read. Nothing here is typed by hand — an unreadable index is reported, not guessed." }),
    filter: { provider: provider || null, surface: surface || null },
    targets,
    recent_diffs: diffs,
    n_diffs_total: index.n_diffs_total ?? null,
    attests: ATTESTS,
    states: {
      OK: "HTTP 200 with a body; hashed; diffable",
      UNCHECKABLE: "robots.txt disallow / unreadable, or an anti-bot challenge — not fetched or not trusted; never bypassed",
      UNKNOWN: "non-200, network error, empty — never reported as unchanged",
    },
    free_forever: {
      index: `${origin}${INDEX_PATH}`,
      state_history: `${origin}${STATE_PATH}`,
      leaves: `${origin}/feeds/provider-diff/leaves/`,
      verify: `${origin}/gspc-verify`,
      root: `${origin}/root.json`,
      method: `${origin}/docs/PROVIDER-DIFF-FEED.md`,
    },
    paid: {
      sku: SKU_ID,
      rail: sku ? sku.rail : "x402-or-invoice",
      artifact: sku ? sku.artifact : null,
      sells: sku ? sku.sells : null,
      how: {
        x402: `${resourceUrl} (the 402 body states the amount; nowhere else)`,
        invoice_gbp: `${origin}/api/feeds/provider-diff?invoice=gbp&commissioned_by=<org>`,
      },
      never: ["a grade", "a verdict on any change", "the content of any page", "a place on the board"],
    },
    lid: CSOAI_LID,
    rail: railMode(env),
  };

  // ── invoice door (GBP, buyer-led). No amount in the body; the invoice carries it. ──
  if (wantInvoice) {
    const reference = `provider-diff/${commissionedBy || "unnamed"}/${(index.as_of || new Date().toISOString()).slice(0, 10)}`;
    // This door answered with a reference and stored nothing, so a partner asking for the annual
    // bespoke feed left no trace at all. LEADS is bound, so record it and report what happened.
    const recorded = await recordInvoiceRequest(env.LEADS, {
      reference,
      sku: SKU_ID,
      what: "provider document diff feed: signed historical batch or bespoke per-partner feed",
      commissioned_by: commissionedBy,
    });
    return json(
      {
        schema: "csoai.feeds.provider-diff/0.1",
        kind: "invoice-required",
        sku: SKU_ID,
        rail: "invoice",
        currency: "GBP",
        issuer: INVOICE_ISSUER,
        contact: INVOICE_CONTACT,
        reference,
        commissioned_by: commissionedBy,
        ...(commissionedBy ? {} : { note_commissioned_by: "add ?commissioned_by=<your organisation> so the reference names you" }),
        artifact: sku ? sku.artifact : null,
        options: [
          "signed historical batch: every diff leaf to date with its inclusion proof to the signed root, assembled as one document",
          "bespoke per-partner feed: your own target list (URLs you name) captured on the same method, hash-only, delivered on your cadence",
        ],
        amount: "stated on the invoice, never here",
        what_you_get_for_free_anyway: free.free_forever,
        never: free.paid.never,
        next: recorded
          ? `the request is recorded against the reference; the owner issues the invoice (an agent never moves funds)`
          : `email ${INVOICE_CONTACT} quoting the reference; the owner issues the invoice (an agent never moves funds)`,
        handoff: invoiceHandoff(
          reference,
          "provider document diff feed: signed historical batch or bespoke per-partner feed",
          recorded,
        ),
        lid: CSOAI_LID,
      },
      402,
    );
  }

  if (!wantHistory) return json(free);

  // ── x402 door: the signed historical batch ──
  const description = PROVIDER_DIFF_DESCRIPTION;
  const accepts = x402Accepts(env, resourceUrl, { skuId: SKU_ID, tier: "history_batch", description });
  // Computed once, used twice: the 402 advertises this block and the paid path echoes the SAME
  // object into the PaymentPayload sent to the facilitator (specs/extensions/bazaar.md, Client
  // Behavior) — that echo is what gets a resource catalogued.
  const bazaar = declareBazaarHttpGet({
    method: "GET",
    queryParams: { history: "1" },
    // `since` is declared here because the blob must match the door. An undeclared parameter
    // is exactly the mismatch that stopped /api/free-door indexing on 2026-09-05, where
    // info.input carried a key the schema's additionalProperties:false refused.
    queryParamsSchema: {
      properties: {
        history: { type: "string", const: "1" },
        since: { type: "string", description: "ISO-8601 instant; return only diffs newer than this" },
      },
      required: ["history"],
    },
    outputExample: { schema: "csoai.feeds.provider-diff/0.1", kind: "history", diffs: [], leaves: {}, root: {} },
  });
  // DELTA SINCE THE LAST RECEIPT. Without this the paid batch was identical on every call —
  // index, state, every leaf, root — so a subscriber who paid twice received the same bytes
  // twice and had no reason to buy again. `since` is an ISO-8601 instant, matched against each
  // diff's own fetched_at, which is the only time this feed records.
  //
  // Absent `since` returns the full batch, exactly as before. A malformed `since` is a 400 and
  // never a silent full batch: quietly ignoring a cursor would bill for a delta and deliver
  // everything, which is the failure a buyer cannot see.
  const sinceRaw = (url.searchParams.get("since") || "").trim();
  let since: number | null = null;
  if (sinceRaw) {
    const t = Date.parse(sinceRaw);
    if (Number.isNaN(t)) {
      return json(
        { schema: "csoai.feeds.provider-diff/0.1", error: "bad_request",
          reason: "since must be an ISO-8601 instant, e.g. since=2026-09-01T00:00:00Z" },
        400,
      );
    }
    since = t;
  }

  const payment = await verifyX402Payment(request, env, resourceUrl, accepts[0], { bazaar });

  if (!payment.ok) {
    const paymentRequired = buildPaymentRequiredV2({
      resourceUrl,
      description,
      serviceName: "CSOAI Provider Diff Feed",
      tags: ["diff", "terms", "model-card", "article-50", "x402"],
      accepts,
      bazaar,
      csoai: {
        schema: "csoai.feeds.provider-diff/0.1",
        per: "history-batch",
        lid: CSOAI_LID,
        preview: { n_targets: free.n_targets, n_diffs_total: free.n_diffs_total, as_of: free.as_of, recent_free: `${origin}/api/feeds/provider-diff` },
        // named in the challenge itself: where a stranger looks for free, and what settling buys
        free_preview: `${origin}/api/feeds/provider-diff`,
        deliverable: "every provider-terms diff leaf to date, assembled, with its inclusion proof to the signed public root",
        invoice_alternative: `${origin}/api/feeds/provider-diff?invoice=gbp&commissioned_by=<org>`,
        rail: railMode(env),
        not_paid_reason: payment.reason,
        never: free.paid.never,
        catalog: `${origin}/api/x402`,
      },
    });
    return paymentRequiredResponseSigned(paymentRequired, env);
  }

  // Paid: assemble from the published bytes. Every block is what is already served; nothing invented.
  const [state, root] = await Promise.all([
    getJson<Record<string, unknown>>(`${origin}${STATE_PATH}`),
    getJson<Record<string, unknown>>(`${origin}/root.json`),
  ]);
  const allDiffs = (index.recent_diffs || []) as Array<
    Record<string, unknown> & { leaf?: string | null; fetched_at?: string | null }
  >;

  const selected = since === null
    ? allDiffs
    : allDiffs.filter((d) => {
        const f = d.fetched_at ? Date.parse(String(d.fetched_at)) : NaN;
        // A diff with no readable fetched_at is INCLUDED: dropping it would silently withhold a
        // paid row on the strength of a missing field. Absent is not "older than the cursor".
        return Number.isNaN(f) ? true : f > since!;
      });

  const leaves: Record<string, unknown> = {};
  let leavesComplete = true;
  await Promise.all(
    selected.map(async (d) => {
      if (!d.leaf) { leavesComplete = false; return; }
      const r = await getJson<Record<string, unknown>>(`${origin}${d.leaf}`);
      leaves[String(d.leaf)] = r.ok ? r.body : { unreadable: r.reason };
      if (!r.ok) leavesComplete = false;
    }),
  );

  const assemblyComplete = idx.ok && state.ok && root.ok && leavesComplete;
  if (assemblyComplete && env.REVENUE_KV) {
    try {
      const n = Number((await postSettlementStore(env.REVENUE_KV,payment).get("count:provider_diff_history")) || "0") + 1;
      await postSettlementStore(env.REVENUE_KV,payment).put("count:provider_diff_history", String(n));
    } catch {
      /* never blocks a paid deliverable */
    }
  }

  const prepared = json(
    {
      schema: "csoai.feeds.provider-diff/0.1",
      kind: "history",
      note: "Assembled from the published bytes: the index, the append-only state, every diff leaf the index lists, and the current signed root. Signed copies of each leaf live at /cards/<sha256>.json with a proof to root.json. Nothing here is a verdict on any change.",
      as_of: index.as_of ?? null,
      // What the buyer actually received, and against what cursor — so a delta can be checked
      // rather than trusted. total_available is the full set the index lists at this moment.
      delta: {
        since: sinceRaw || null,
        returned: selected.length,
        total_available: allDiffs.length,
        note: sinceRaw
          ? "Only diffs whose fetched_at is later than `since`. A diff with no readable fetched_at is included rather than withheld."
          : "No `since` given, so this is the full batch. Pass since=<ISO-8601> to receive only what is new to you.",
      },
      index: idx.ok ? index : { unreadable: idx.reason },
      state: state.ok ? state.body : { unreadable: state.reason },
      leaves,
      root: root.ok ? root.body : { unreadable: root.reason },
      settle: payment.settlement || null,
      verify: `${origin}/gspc-verify`,
      lid: CSOAI_LID,
    },
    200,
    { "cache-control": "no-store", ...(payment.paymentResponse ? { "x-payment-response": payment.paymentResponse } : {}) },
  );
  if (!assemblyComplete) return markPaidUndeliveredResponse(prepared, payment.ok, payment.paymentResponse);
  return recordPaidResponse(prepared, { kv: env.REVENUE_KV, observationState:postObservationState(payment), buyer: payment.ok?payment.buyer:undefined, buyerState:payment.ok?payment.purchaseState:undefined, paymentResponse:payment.ok?payment.paymentResponse:undefined, transaction: payment.settlement?.transaction, resource: resourceUrl, confirmedPaid: payment.ok, successfulOutput: true });
};

/** Gold-402's gate POSTs {}. Query string still selects the paid tier; body is ignored. */
export const onRequestPost = onRequestGet;

// HEAD answers as GET would, with no body and never with a payment (functions/api/_head.ts).
export const onRequestHead = headFromGet(onRequestGet);
