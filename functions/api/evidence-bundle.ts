import { postSettlementStore, postObservationState } from "./_bookkeeping_budget";
import { recordPaidResponse, markPaidUndeliveredResponse } from "./_x402_delivery_record";
/**
 * GET /api/evidence-bundle — Tier 2: an evidence bundle mapped to ONE regulatory obligation.
 *
 *   free   ?obligation=<id>[&subject=<s>]      → the obligation record, the counsel gate, how many
 *                                                already-signed cards are relevant-to it, and the
 *                                                existing signed pack (Article 50) if one exists.
 *   402    &bundle=1                            → x402 challenge (amount lives ONLY here).
 *   free   ?provision=<CELEX:number>            → the same door addressed by frozen provision id (functions/api/_provisions.ts):
 *                                                 ladder state and capsule bindings, plus the obligation preview when an
 *                                                 existing obligation id stands for that provision. The obligation ids
 *                                                 (article-50, article-53, dora, cra) are accepted here as aliases. A
 *                                                 provision no obligation stands for has a free view and nothing to buy;
 *                                                 one that has an obligation buys exactly that obligation's bundle, at the
 *                                                 same resource URL, so the payment path is unchanged.
 *   paid   &bundle=1 + settled X-PAYMENT        → OSCAL 1.1.0 assessment-results assembled from the
 *                                                already-signed public/cards leaves (full card bytes
 *                                                + any retained inclusion proofs), plus ONE manifest card-v0
 *                                                (surface evidence.bundle, ≤3KB) signed when the Pages
 *                                                key is present, else sig_ed25519:null.
 *
 * HARD HONESTY RULES (same as scripts/evidence-pack-generate.mjs, which this wires, not rewrites):
 *   1. REUSE, NEVER FABRICATE — every observation is a real signed leaf from /cards-bundle.json.
 *   2. RELEVANT-TO, NEVER A DETERMINATION — observations, never satisfied/not-satisfied findings.
 *   3. DETERMINISTIC — the OSCAL body carries no clock; UUIDs are sha256-derived; last-modified is
 *      the newest card's own as_of. Only the manifest card's as_of is the issue time.
 *   4. COUNSEL GATE — obligations carry counsel_confirmed; where false the honesty note ships too.
 *   5. EMPTY IS EMPTY — zero relevant cards ⇒ the bundle says so (and the 402 preview said so
 *      before anyone paid). A buyer is never sold an empty bundle blind.
 */
import { headFromGet } from "./_head";
import {
  verifyX402Payment,
  x402Accepts,
  buildPaymentRequiredV2,
  declareBazaarHttpGet,
  paymentRequiredResponseSigned,
  hasPaymentHeader,
  CSOAI_LID,
  type X402Env,
} from "./_x402";
import { railMode } from "./_x402_config";
import { OBLIGATIONS, resolveObligation, isRelevant, type CardLite, type Obligation } from "./_obligations";
import { resolveProvision, provisionView, PROVISION_USAGE } from "./_provisions";
import { invoiceHandoff, recordInvoiceRequest, INVOICE_CONTACT } from "./_invoice_handoff";
import { signPayload, cardV0, sha256Hex } from "../_lib/cardSign";
import { EVIDENCE_BUNDLE_DESCRIPTION } from "./_x402_descriptions";
import { readCardsBundle } from "./_cards_bundle";

type Env = X402Env & { BOARD_SIGN_KEY_PKCS8_B64?: string; REVENUE_KV?: KVNamespace; LEADS?: KVNamespace };

type Wrapper = { card: Record<string, unknown> & { sha256?: string; sig_ed25519?: string | null; subject?: string; surface?: string; tags?: string[]; did?: string; as_of?: string }; proof?: string[] };

const json = (body: unknown, status = 200, extraHeaders: Record<string, string> = {}) =>
  new Response(JSON.stringify(body, null, 2), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", "access-control-allow-origin": "*", ...extraHeaders },
  });

async function uuidFrom(name: string): Promise<string> {
  const h = await sha256Hex(new TextEncoder().encode(name));
  const b = h.slice(0, 32).split("");
  b[12] = "5";
  b[16] = "89ab"[parseInt(h[16], 16) % 4];
  const s = b.join("");
  return `${s.slice(0, 8)}-${s.slice(8, 12)}-${s.slice(12, 16)}-${s.slice(16, 20)}-${s.slice(20, 32)}`;
}

async function loadCards(origin: string): Promise<{ wrappers: Record<string, Wrapper>; merkle_root: string | null; as_of: string | null; source: string; read_ok: boolean }> {
  // Every wrapper on disk, through the index and its 16 shards since the 22 Nov split
  // (functions/api/_cards_bundle.ts). Only real signed cards are kept, as each shard arrives.
  const r = await readCardsBundle(origin, { keep: (_sha, w) => !!(w && w.card && w.card.sha256 && w.card.sig_ed25519) });
  if (!r.ok) return { wrappers: {}, merkle_root: null, as_of: null, source: `${r.failed ?? r.source} ${r.reason}`, read_ok: false };
  // The canonical producer always owns a cards object; missing/array values establish no absence.
  return { wrappers: r.cards as Record<string, Wrapper>, merkle_root: r.merkle_root, as_of: r.as_of, source: r.source, read_ok: r.cards_object };
}

function lite(sha: string, w: Wrapper): CardLite {
  const c = w.card;
  return {
    sha256: c.sha256 || sha,
    subject: String(c.subject || ""),
    surface: String(c.surface || ""),
    tags: Array.isArray(c.tags) ? c.tags : [],
    did: c.did || null,
    as_of: c.as_of || null,
    proof_len: Array.isArray(w.proof) ? w.proof.length : 0,
  };
}

async function oscal(ob: Obligation, subject: string, selected: { sha: string; w: Wrapper; l: CardLite }[], merkle_root: string | null, origin: string) {
  const newest = selected.map((s) => s.l.as_of || "").sort().at(-1) || null;
  const observations = await Promise.all(
    selected.map(async ({ sha, w, l }) => ({
      uuid: await uuidFrom(`obs:${sha}`),
      title: `Signed measurement leaf ${sha.slice(0, 16)}`,
      description: `${l.surface} — ${l.subject}. Relevant-to ${ob.control_id}; never a determination.`,
      methods: ["TEST"],
      types: ["signed-measurement-card"],
      collected: l.as_of,
      subjects: [{ type: "component", title: l.subject }],
      relevant_evidence: [{ href: `${origin}/cards/${sha.slice(0, 16)}.json`, description: "card-v0 leaf with any retained Merkle inclusion proof (verify supported cards free at /gspc-verify)" }],
      props: [
        { name: "sha256", value: sha },
        { name: "sig_ed25519", value: String(w.card.sig_ed25519) },
        { name: "did", value: l.did || "" },
        { name: "relation", value: "relevant-to" },
        { name: "proof_len", value: String(l.proof_len) },
      ],
    })),
  );
  return {
    "assessment-results": {
      uuid: await uuidFrom(`ar:${ob.id}:${subject}:${merkle_root || ""}`),
      metadata: {
        title: `CSOAI evidence bundle — ${ob.title} — subject: ${subject || "(none given — obligation-wide selection)"}`,
        "last-modified": newest,
        version: "0.1",
        "oscal-version": "1.1.0",
        roles: [{ id: "measurement-body", title: "Independent measurement body (CSOAI Ltd, UK 16939677) — measures, never certifies" }],
        props: [
          { name: "obligation", value: ob.obligation },
          { name: "regulator", value: ob.regulator },
          { name: "statutory_maximum_anchor", value: ob.statutory_maximum },
          { name: "counsel_confirmed", value: String(ob.counsel_confirmed) },
          { name: "merkle_root", value: merkle_root || "" },
          { name: "determination", value: "NONE — observations only; the subject's auditor keeps the compliance call" },
          ...(ob.review_note ? [{ name: "review_note", value: ob.review_note }] : []),
        ],
        remarks: ob.honesty || "Counsel-confirmed obligation anchor. Measurement, not certification.",
      },
      "import-ap": { href: `${origin}/methodology` },
      results: [
        {
          uuid: await uuidFrom(`res:${ob.id}:${subject}`),
          title: `Observations relevant-to ${ob.control_id}`,
          description: "Each observation is an already-signed CSOAI card. No finding asserts satisfied/not-satisfied.",
          start: newest,
          "reviewed-controls": { "control-selections": [{ "include-controls": [{ "control-id": ob.control_id }] }] },
          observations,
          findings: [],
        },
      ],
    },
  };
}

export const onRequestGet: PagesFunction<Env> = async ({ request, env }) => {
  const url = new URL(request.url);
  const origin = url.origin;
  const obRaw = (url.searchParams.get("obligation") || "").trim();
  const subject = (url.searchParams.get("subject") || "").trim().slice(0, 120);
  const bundle = url.searchParams.get("bundle") === "1";
  const provRaw = (url.searchParams.get("provision") || "").trim();
  let obPick = obRaw ? resolveObligation(obRaw) : null;

  // ?provision= — the door addressed by frozen provision id. Checked before payment is looked at, so an
  // unknown provision or one with nothing to buy can never reach the facilitator.
  let provisionBlock: Record<string, unknown> | null = null;
  if (provRaw) {
    if (obRaw)
      return json({ schema: "csoai.evidence-bundle/0.1", error: "provision_and_obligation", reason: "pass either provision or obligation, not both", usage: PROVISION_USAGE }, 400);
    const r = resolveProvision(provRaw);
    if (!r)
      return json(
        {
          schema: "csoai.evidence-bundle/0.1",
          error: "unknown_provision",
          provision: provRaw.slice(0, 64),
          reason: "not a provision id of the frozen manifest and not an existing obligation id",
          manifest: `${origin}/interop/frozen-provision-hashes.json`,
          usage: PROVISION_USAGE,
        },
        404,
      );
    provisionBlock = provisionView(r, origin);
    if (!r.obligation) {
      const body = {
        schema: "csoai.evidence-bundle/0.1",
        kind: "provision_preview",
        provision: provisionBlock,
        obligation: null,
        buy: null,
        buy_note: "No evidence bundle is offered for this provision: no existing obligation id stands for it. The view is free and complete.",
        free_verify: `${origin}/gspc-verify`,
        never: ["conformity determination", "certificate", "score", "rank"],
      };
      // Nothing to deliver, so a presented payment or a bundle request is refused before any settlement.
      if (bundle || hasPaymentHeader(request))
        return json({ ...body, kind: undefined, error: "no_bundle_for_provision", reason: "drop bundle=1 and any payment: this provision has a free view only" }, 400);
      return json(body);
    }
    obPick = r.obligation;
  }
  const ob = obPick;

  if (!ob) {
    const listing = {
      schema: "csoai.evidence-bundle/0.1",
      error: obRaw ? "unknown_obligation" : "missing_obligation",
      obligations: Object.values(OBLIGATIONS).map((o) => ({ id: o.id, control_id: o.control_id, title: o.title, counsel_confirmed: o.counsel_confirmed, existing_pack: o.existing_pack })),
      usage: "GET /api/evidence-bundle?obligation=article-50|article-53|dora|cra&subject=<s>  (add &bundle=1 to buy the assembled OSCAL bundle)",
      never: ["conformity determination", "certificate", "score", "rank"],
    };
    // Unpaid bare/unknown-obligation stays 402 so an indexer can discover the door.
    // A presented payment must never settle: there is nothing to deliver yet.
    if (hasPaymentHeader(request)) {
      return json({ ...listing, reason: "pass obligation=<article-50|article-53|dora|cra>&bundle=1 before presenting payment" }, obRaw ? 404 : 400);
    }
    const resourceUrl = new URL("/api/evidence-bundle?obligation=article-50&bundle=1", origin).toString();
    const description = EVIDENCE_BUNDLE_DESCRIPTION;
    const accepts = x402Accepts(env, resourceUrl, { skuId: "evidence_bundle", tier: "bundle", description });
    // Computed once, used twice: the 402 advertises this block and the paid path echoes the SAME
    // object into the PaymentPayload sent to the facilitator (specs/extensions/bazaar.md, Client
    // Behavior) — that echo is what gets a resource catalogued.
    const bazaar = declareBazaarHttpGet({
      method: "GET",
      queryParams: { obligation: "article-50", bundle: "1" },
      queryParamsSchema: {
        properties: {
          obligation: { type: "string", enum: Object.keys(OBLIGATIONS) },
          subject: { type: "string" },
          bundle: { type: "string", const: "1" },
        },
        required: ["obligation", "bundle"],
      },
      outputExample: { schema: "csoai.evidence-bundle/0.1", kind: "bundle" },
    });
    const payment = await verifyX402Payment(request, env, resourceUrl, accepts[0], { bazaar });
    if (!payment.ok) {
      return paymentRequiredResponseSigned(
        buildPaymentRequiredV2({
          resourceUrl,
          description,
          serviceName: "CSOAI Evidence Bundle",
          tags: ["evidence", "oscal", "eu-ai-act", "dora", "cra"],
          accepts,
          bazaar,
          csoai: { ...listing, lid: CSOAI_LID },
        }),
        env,
      );
    }
    return json(listing, obRaw ? 404 : 400);
  }

  const corpus = await loadCards(origin);
  const selected = Object.entries(corpus.wrappers)
    .map(([sha, w]) => ({ sha, w, l: lite(sha, w) }))
    .filter(({ l }) => isRelevant(l, subject, ob))
    .sort((a, b) => a.sha.localeCompare(b.sha));

  // A `subject` is a SUBSTRING match over card subject/surface/tags (isRelevant, _obligations.ts),
  // so a buyer who follows the documented contract and passes a model id can match NOTHING while the
  // same obligation holds hundreds of signed cards. The preview already has to say "empty"
  // (EMPTY IS EMPTY, above) — but a bare zero is a dead end: the buyer cannot see what the obligation
  // does match, so discovery stops before the paid door is ever considered. When a subject was given
  // and matched nothing, name the subjects this obligation DOES match so the free preview hands back
  // a purchase path instead of a stop. Absent on every successful selection — additive only.
  const availableSubjects = ((): string[] | undefined => {
    if (!subject || selected.length) return undefined;
    const obligationWide = Object.entries(corpus.wrappers)
      .map(([sha, w]) => ({ sha, w, l: lite(sha, w) }))
      .filter(({ l }) => isRelevant(l, "", ob));
    if (!obligationWide.length) return undefined;
    return Array.from(new Set(obligationWide.map(({ l }) => l.subject).filter(Boolean))).slice(0, 20);
  })();

  // A free preview returns at most 40 cards to keep the response bounded.
  // Compute temporal coverage from the ENTIRE selected set before slicing: the
  // first 40 are ordered by SHA, not by as_of. A bounded list is not a random
  // sample or the latest observation. This adds source-declared metadata only;
  // it verifies neither a card signature nor a regulatory finding.
  const sourceDated = selected.map(({ sha, l }) => ({
    sha, as_of: l.as_of, ms: typeof l.as_of === "string" ? Date.parse(l.as_of) : NaN,
  })).filter((x) => Number.isFinite(x.ms))
    .sort((a, b) => b.ms - a.ms || a.sha.localeCompare(b.sha));
  const newestCard = sourceDated[0] ?? null;
  const freshness = {
    scope: "ALL_RELEVANT_SIGNED_CARDS",
    source_state: "SOURCE_DECLARED_NOT_INDEPENDENTLY_VERIFIED",
    relevant_card_count: selected.length,
    returned_card_count: Math.min(selected.length, 40),
    card_list_truncated: selected.length > 40,
    dated_card_count: sourceDated.length,
    timing_coverage: selected.length === 0 ? "EMPTY" :
      sourceDated.length === selected.length ? "COMPLETE" : "PARTIAL",
    newest_relevant_card_as_of: newestCard?.as_of ?? null,
    newest_relevant_card_sha256: newestCard?.sha ?? null,
  };
  const preview = {
    obligation: { id: ob.id, control_id: ob.control_id, title: ob.title, obligation: ob.obligation, regulator: ob.regulator, counsel_confirmed: ob.counsel_confirmed, honesty: ob.honesty, ...(ob.review_note ? { review_note: ob.review_note } : {}), existing_pack: ob.existing_pack ? `${origin}${ob.existing_pack}` : null },
    subject: subject || null,
    relevant_signed_cards: selected.length,
    freshness,
    ...(availableSubjects
      ? {
          available_subjects: availableSubjects,
          available_subjects_note:
            "`subject` matches a card's subject, surface or tags as a substring, so a model id can match nothing. These are the subjects this obligation does match; omit `subject` for the whole obligation selection.",
        }
      : {}),
    cards: selected.slice(0, 40).map(({ sha, l }) => ({ sha256: sha, surface: l.surface, subject: l.subject, as_of: l.as_of, url: `${origin}/cards/${sha.slice(0, 16)}.json` })),
    corpus: { as_of: corpus.as_of, merkle_root: corpus.merkle_root, read_from: corpus.source, signed_cards_total: Object.keys(corpus.wrappers).length },
    relation: "relevant-to — never a determination",
    ...(provisionBlock ? { provision: provisionBlock } : {}),
    free_verify: `${origin}/gspc-verify`,
  };

  // FREE PROCUREMENT VIEW (format=procurement). One route, no new SKU, signer or price: the EU AI
  // Act Article 50 pack (/packs/eu-article-50) is folded into the GPAI pack (/gpai-evidence,
  // obligation article-53) as rows of the SAME preview, built from the SAME signed corpus with the
  // SAME relevance rule. Plain-text answer blocks a buyer can paste into a procurement form.
  // Measured, never certified: CSOAI is not a notified body and this is not a conformity assessment.
  if ((url.searchParams.get("format") || "").toLowerCase() === "procurement") {
    if (bundle) {
      return json({ schema: "csoai.evidence-bundle/0.1", error: "procurement_view_is_free", reason: "format=procurement is the free preview view; drop bundle=1 (the paid OSCAL bundle is unchanged)" }, 400);
    }
    if (ob.regulator !== "eu-ai-act") {
      return json({ schema: "csoai.evidence-bundle/0.1", error: "procurement_view_scope", reason: "format=procurement covers the EU AI Act GPAI pack (article-53, with article-50 folded in)", obligations: ["article-53", "article-50"] }, 400);
    }
    // A failed corpus read establishes no zero-card observation. Keep this free view's HTTP
    // response contract; the explicit state and unknown count carry the retrieval limitation.
    if (!corpus.read_ok) {
      return json({
        schema: "csoai.evidence-bundle/0.1", kind: "procurement", format: "procurement",
        status: "UNCHECKABLE", error: "corpus_unavailable", subject: subject || null, rows: [],
        corpus: { ...preview.corpus, signed_cards_total: null, read_state: "UNCHECKABLE" },
        reason: "The measurement corpus was unavailable or did not provide a cards object. No conclusion about the presence of relevant measurements was established.",
        relation: preview.relation, free_verify: preview.free_verify, price: null,
        statement: "Measurement, not certification.",
      });
    }
    const rowFor = (o: Obligation) => {
      const sel = Object.entries(corpus.wrappers)
        .map(([sha, w]) => ({ sha, l: lite(sha, w) }))
        .filter(({ l }) => isRelevant(l, subject, o))
        .sort((a, b) => a.sha.localeCompare(b.sha));
      const urls = sel.slice(0, 40).map(({ sha }) => `${origin}/cards/${sha.slice(0, 16)}.json`);
      const status = sel.length ? "MEASURED" : "UNMEASURED";
      const text = [
        `${o.title}.`,
        sel.length
          ? `Measured: ${sel.length} signed measurement card(s) are relevant to this obligation${subject ? ` for subject "${subject}"` : ""} (public root ${corpus.merkle_root || "unavailable"}, as of ${corpus.as_of || "unknown"}).`
          : `UNMEASURED: no signed measurement card is relevant to this obligation${subject ? ` for subject "${subject}"` : ""} in the current public root.`,
        sel.length ? `Card IDs (sha256): ${sel.slice(0, 40).map((s) => s.sha).join(", ")}${sel.length > 40 ? ` (+${sel.length - 40} more)` : ""}.` : null,
        `Verify each card free at ${origin}/gspc-verify.`,
        o.counsel_confirmed ? null : "Obligation mapping not yet confirmed by counsel.",
        "Relevant-to only; never a determination. This is independent measurement, not a conformity assessment and not certification. CSOAI is not a notified body.",
      ].filter(Boolean).join(" ");
      return { obligation_id: o.id, control_id: o.control_id, title: o.title, status, relevant_signed_cards: sel.length, card_urls: urls, existing_pack: o.existing_pack ? `${origin}${o.existing_pack}` : null, counsel_confirmed: o.counsel_confirmed, honesty: o.honesty, answer_text: text };
    };
    const gpai = OBLIGATIONS["article-53"];
    const art50 = OBLIGATIONS["article-50"];
    return json({
      schema: "csoai.evidence-bundle/0.1",
      kind: "procurement",
      format: "procurement",
      pack: { id: "gpai", href: `${origin}${gpai.existing_pack}`, folded: [{ id: "eu-article-50", href: `${origin}${art50.existing_pack}` }] },
      subject: subject || null,
      rows: [rowFor(gpai), rowFor(art50)],
      corpus: preview.corpus,
      relation: "relevant-to — never a determination",
      free_verify: `${origin}/gspc-verify`,
      price: null,
      statement: "Measured, not certified. CSOAI is not a notified body; nothing here is a conformity assessment, certificate, score or rank.",
      never: ["conformity determination", "certificate", "score", "rank"],
    });
  }

  // An unreadable corpus is unknown, not an empty selection. Refuse before issuing a
  // quotation or entering payment verification/settlement; a readable empty corpus stays valid.
  if (!corpus.read_ok) {
    return json({
      schema: "csoai.evidence-bundle/0.1",
      status: "UNCHECKABLE", error: "corpus_unavailable",
      obligation: preview.obligation, subject: subject || null,
      relevant_signed_cards: null,
      corpus: { ...preview.corpus, signed_cards_total: null, read_state: "UNCHECKABLE" },
      reason: "The measurement corpus was unavailable or did not provide a cards object. No conclusion about the presence of relevant measurements was established. No payment was verified or settled by this request.",
      relation: preview.relation, free_verify: preview.free_verify,
    }, 503);
  }

  const resourceUrl = new URL(`/api/evidence-bundle?obligation=${ob.id}&bundle=1${subject ? `&subject=${encodeURIComponent(subject)}` : ""}`, origin).toString();
  const previewUrl = new URL(resourceUrl);
  previewUrl.searchParams.delete("bundle");

  // THE HUMAN DOOR. This SKU declares rail "x402-or-invoice" and its notes describe "a CSOAI LTD
  // invoice for a first human deal", but the 402 challenge named no way to ask for one — so a
  // buyer with a budget and no Base wallet reached a demand for USDC and stopped there. Most
  // organisations that need an Article 50 evidence pack cannot pay in USDC at all; they raise a
  // PO. That is not a payment bug, it is the entire enterprise path being unreachable.
  //
  // What this does NOT do is release the bundle. The SKU's own rule is that the owner invoices
  // and "the Function only issues the reference": an agent must never commit CSOAI LTD to a deal
  // or hand over an assembled pack against an unsettled promise. So this returns a quotation —
  // a stable reference, exactly what the pack would cover, and who to talk to — and nothing else.
  //
  // NO AMOUNT APPEARS HERE. A price lives only inside a 402 challenge or on the invoice the owner
  // issues. Naming a figure on this path would put a price on a plain GET, which is the thing the
  // estate does not do.
  const invoiceGbp = url.searchParams.get("invoice") === "gbp";
  const commissionedBy = (url.searchParams.get("commissioned_by") || "").trim().slice(0, 120);
  if (invoiceGbp) {
    if (!commissionedBy) {
      return json({
        schema: "csoai.evidence-bundle/0.1",
        error: "missing_commissioned_by",
        reason: "an invoice is raised to a named organisation — pass &commissioned_by=<legal entity>",
        usage: `${resourceUrl}&invoice=gbp&commissioned_by=<legal entity>`,
      }, 400);
    }
    const reference = `CSOAI-EB-${(await sha256Hex(new TextEncoder().encode(`${ob.id}|${subject}|${commissionedBy.toLowerCase()}`))).slice(0, 12).toUpperCase()}`;
    // Record the request before answering, so the response can state what the store actually did.
    const recorded = await recordInvoiceRequest(env.LEADS, {
      reference,
      sku: "evidence_bundle",
      what: `evidence bundle for ${ob.id}${subject ? ` on ${subject}` : ""}`,
      commissioned_by: commissionedBy,
    });
    return json({
      schema: "csoai.evidence-bundle/0.1",
      kind: "quotation",
      mode: "invoice-gbp",
      reference,
      commissioned_by: commissionedBy,
      covers: {
        obligation: preview.obligation,
        subject: subject || null,
        relevant_signed_cards: preview.relevant_signed_cards,
        corpus_merkle_root: preview.corpus.merkle_root,
        artifact: "evidence-bundle assembly requested; scope, deliverables and delivery terms require owner confirmation before ordering",
      },
      next: [
        // "CSOAI LTD issues the invoice against this reference" used to stand alone here, and a
        // buyer reads that as "they know I asked". For most of 2026 nobody knew: this endpoint
        // stored nothing and /api/lead reported {"bound":false}. LEADS is bound now, so the first
        // line reports the confirmed write — and still names the buyer's action when there is none.
        recorded
          ? "CSOAI HAS THIS REQUEST — it is recorded against the reference below; no notification is configured, so the owner reads these."
          : "NOTHING HERE HAS TOLD CSOAI THAT YOU ASKED — email the reference to contact@csoai.org, or no invoice can be raised.",
        "CSOAI LTD issues the invoice against this reference once it receives it — no amount is quoted on this endpoint.",
        "The bundle is assembled and delivered once that invoice settles.",
        "Nothing is assembled or released by this request, and no agent can commit the owner to a deal.",
      ],
      handoff: invoiceHandoff(reference, `evidence bundle for ${ob.id}${subject ? ` on ${subject}` : ""}`, recorded),
      contact: INVOICE_CONTACT,
      entity: "CSOAI LTD (England & Wales, Companies House 16939677), 3rd Floor, 86–90 Paul Street, London EC2A 4NE",
      free_preview: `${origin}/api/evidence-bundle?obligation=${ob.id}${subject ? `&subject=${encodeURIComponent(subject)}` : ""}`,
      also: { agent_rail: resourceUrl, how: "GET the resource → 402 → pay accepts[] → retry with X-PAYMENT" },
      never: ["conformity determination", "certificate", "score", "rank"],
    });
  }

  if (!bundle) {
    return json({ schema: "csoai.evidence-bundle/0.1", kind: "preview", ...preview, buy: { resource: resourceUrl, how: "GET the resource → 402 → pay the accepts[] entry (x402) → retry with X-PAYMENT", invoice: { how: `${resourceUrl}&invoice=gbp&commissioned_by=<legal entity>`, note: "for a buyer who cannot pay USDC: returns a quotation reference, never an amount and never the pack — CSOAI LTD invoices and delivers on settlement" }, catalog: `${origin}/api/x402`, explainer: `${origin}/pricing` }, rail: railMode(env) });
  }

  const description = EVIDENCE_BUNDLE_DESCRIPTION;
  const accepts = x402Accepts(env, resourceUrl, { skuId: "evidence_bundle", tier: "bundle", description });
  // Computed once, used twice: the 402 advertises this block and the paid path echoes the SAME
  // object into the PaymentPayload sent to the facilitator (specs/extensions/bazaar.md, Client
  // Behavior) — that echo is what gets a resource catalogued.
  const bazaar = declareBazaarHttpGet({
    method: "GET",
    queryParams: { obligation: ob.id, bundle: "1", ...(subject ? { subject } : {}) },
    queryParamsSchema: {
      properties: {
        obligation: { type: "string", enum: Object.keys(OBLIGATIONS) },
        subject: { type: "string", description: "Subject the cards must name (model id / instrument / vendor)" },
        bundle: { type: "string", const: "1" },
      },
      required: ["obligation", "bundle"],
    },
    outputExample: { schema: "csoai.evidence-bundle/0.1", kind: "bundle", oscal: { "assessment-results": {} }, cards: {}, manifest_card: { surface: "evidence.bundle" } },
  });
  const payment = await verifyX402Payment(request, env, resourceUrl, accepts[0], { bazaar });

  if (!payment.ok) {
    const paymentRequired = buildPaymentRequiredV2({
      resourceUrl,
      description,
      serviceName: "CSOAI Evidence Bundle",
      tags: ["evidence", "oscal", "eu-ai-act", "dora", "cra"],
      accepts,
      bazaar,
      csoai: { schema: "csoai.evidence-bundle/0.1", per: "bundle", lid: CSOAI_LID, never: ["conformity determination", "certificate", "score", "rank"], preview,
        free_preview: previewUrl.toString(),
        deliverable: "selected existing card objects for this subject and obligation, the OSCAL assessment-results wrapper, and an assembly manifest; assembly does not verify input-card signatures; the response reports manifest signing status and any unsigned reason; zero selected cards stays zero; any existing_pack link is separate; no new measurement or conformity determination",
        rail: railMode(env), not_paid_reason: payment.reason, catalog: `${origin}/api/x402`, invoice: { how: `${resourceUrl}&invoice=gbp&commissioned_by=<legal entity>`, note: "a buyer who cannot pay USDC can ask for a CSOAI LTD invoice — the reference is issued here, the amount only on the invoice" } },
    });
    return paymentRequiredResponseSigned(paymentRequired, env);
  }

  // Paid path — assemble. Empty stays empty (and the preview already said so).
  const as_of = new Date().toISOString();
  const tx = payment.settlement?.transaction || null;
  const paidFailure = (reason: string) => markPaidUndeliveredResponse(json({
    schema: "csoai.evidence-bundle/0.1", error: "uncheckable", state: "PAID_NOT_DELIVERED",
    reason, settle: payment.settlement || null,
    note: "Payment settled, but this output was not delivered. Preserve the settlement receipt and reconcile the transaction with CSOAI before any reissue; do not automatically retry or pay again.",
  }, 500), payment.ok, payment.paymentResponse);
  let body: Awaited<ReturnType<typeof oscal>>;
  try {
    body = await oscal(ob, subject || "(unspecified subject)", selected, corpus.merkle_root, origin);
  } catch (e) {
    return paidFailure(e instanceof Error ? e.message : String(e));
  }
  const cards: Record<string, Wrapper> = {};
  for (const { sha, w } of selected) cards[sha] = w;
  const payload: Record<string, unknown> = {
    status: selected.length ? "ASSEMBLED" : "ASSEMBLED-EMPTY",
    obligation: ob.id,
    control_id: ob.control_id,
    subject: subject || null,
    counsel_confirmed: ob.counsel_confirmed,
    merkle_root: corpus.merkle_root,
    card_sha256: selected.slice(0, 30).map((s) => s.sha.slice(0, 16)),
    card_count: selected.length,
    relation: "relevant-to",
    determination: "NONE",
    settle: { network: payment.settlement?.network || null, transaction: tx },
    lid: CSOAI_LID,
  };
  let leaf;
  try {
    leaf = await signPayload(payload, env.BOARD_SIGN_KEY_PKCS8_B64);
  } catch (e) {
    return paidFailure(e instanceof Error ? e.message : String(e));
  }
  const manifest_card = cardV0({
    surface: "evidence.bundle",
    subject: `${ob.control_id}:${subject || "unspecified"}`,
    as_of,
    source_urls: [resourceUrl, ...(tx ? [`https://basescan.org/tx/${tx}`] : []), corpus.source.startsWith("http") ? corpus.source : `${origin}/cards-bundle.json`],
    payload,
    leaf,
    tags: ["rail:x402", "sku:evidence_bundle", `obligation:${ob.id}`],
    unmeasured: ob.counsel_confirmed ? [] : ["counsel_confirmation"],
  });

  if (env.REVENUE_KV) {
    try {
      const n = Number((await postSettlementStore(env.REVENUE_KV,payment).get("count:proofs")) || "0") + 1;
      await postSettlementStore(env.REVENUE_KV,payment).put("count:proofs", String(n));
    } catch {
      /* never blocks a paid deliverable */
    }
  }

  return recordPaidResponse(json(
    {
      schema: "csoai.evidence-bundle/0.1",
      kind: "bundle",
      obligation: preview.obligation,
      subject: subject || null,
      oscal: body,
      cards,
      existing_pack: ob.existing_pack ? { href: `${origin}${ob.existing_pack}`, note: "already-signed pack files (detached Ed25519 .sig.json) — download alongside" } : null,
      manifest_card,
      signed: !!leaf.sig_ed25519,
      unsigned_reason: leaf.unsigned_reason,
      verify: `${origin}/gspc-verify`,
      note: "Observations only. No finding asserts satisfied/not-satisfied. Measurement, not certification.",
    },
    200,
    payment.paymentResponse ? { "x-payment-response": payment.paymentResponse } : {},
  ), { kv: env.REVENUE_KV, observationState:postObservationState(payment), buyer: payment.ok?payment.buyer:undefined, buyerState:payment.ok?payment.purchaseState:undefined, paymentResponse:payment.ok?payment.paymentResponse:undefined, transaction: payment.settlement?.transaction, resource: resourceUrl, confirmedPaid: payment.ok, successfulOutput: true });
};

/** Gold-402's gate POSTs {}. Query string still selects the paid tier; body is ignored. */
export const onRequestPost = onRequestGet;

// HEAD answers as GET would, with no body and never with a payment (functions/api/_head.ts).
export const onRequestHead = headFromGet(onRequestGet);
