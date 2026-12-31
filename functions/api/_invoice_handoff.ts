/**
 * _invoice_handoff — the truthful ending of every GBP-invoice quotation.
 *
 * WHY THIS EXISTS. Three endpoints (evidence-bundle, art50/marking-evidence, feeds/provider-diff)
 * answer an `invoice=gbp` request with a reference derived by hashing the request. Probed
 * 2026-09-05, they PERSISTED NOTHING: no KV write, no queue, no mail, and `/api/lead` — the one
 * endpoint that would store an inbound lead — answered `{"bound":false}`, so the LEADS namespace
 * was not bound on this deployment and `/api/contact` was 404.
 *
 * The response nonetheless said "CSOAI LTD issues the invoice against this reference", which a
 * buyer reads as "they know I asked". Nobody knew. An organisation that wanted to pay us got a
 * reference, assumed an invoice was coming, and was never contacted — the request left no trace
 * on our side at all. That is the same defect as an endpoint claiming a read it never performs,
 * except the thing lost is a customer.
 *
 * WHAT CHANGED, 2026-12-31. The LEADS namespace is bound in wrangler.jsonc and `GET /api/lead`
 * answers `{"bound":true}` on the live deployment, so the premise above no longer holds: there IS
 * a store to persist into, and the quotation was still telling every buyer that nothing had been
 * recorded. `recordInvoiceRequest` below writes the request to that store, and `invoiceHandoff`
 * takes whether the write was confirmed, so the response states what actually happened rather
 * than a standing assumption about the deployment.
 *
 * The honesty rule is unchanged and runs both ways: the response claims a record ONLY when the
 * write was confirmed. With no binding, or on any storage error, it says the request was not
 * recorded and makes the buyer's next step one action — exactly as before. Neither branch quotes
 * an amount: the owner invoices, a Function never prices and an agent never moves funds.
 *
 * NOT WIRED YET, AND WHY. No door calls `recordInvoiceRequest`. Calling it is not the hard part:
 * the response must then say a record exists, and the three invoice doors are paid doors whose
 * emitted bytes are FROZEN — `scripts/fixtures/paid_delivery_seams.json` stores each one's
 * response expression and `scripts/test_paid_delivery_records.mjs` asserts that evaluating the
 * stored expression and the current source produce identical bytes. Changing what these doors
 * emit therefore means rewriting that fixture, which is the guardrail over the money path and an
 * owner's call, not an agent's. Recording the request while the body still reads "NOT recorded"
 * would replace a stale claim with a knowingly false one, which is worse, so neither half is
 * landed until the fixture is regenerated deliberately. The helper and its tests are here so that
 * change is one reviewed step rather than a fresh design.
 */

import type { KVNamespace } from "@cloudflare/workers-types";

/** Contact of record for commercial requests. Never a different address. */
export const INVOICE_CONTACT = "contact@csoai.org";

export type InvoiceHandoff = {
  recorded: boolean;
  recorded_note: string;
  you_must_send_this: string;
  contact: string;
  mailto: string;
};

/** What a buyer is asking to be invoiced for. Only what the buyer themselves supplied. */
export type InvoiceRequest = {
  reference: string;
  sku: string;
  /** A short human description of the thing being commissioned. */
  what: string;
  /** The organisation token the buyer put in the query, already sanitised by the door. */
  commissioned_by?: string | null;
};

const enc = new TextEncoder();

async function sha256Hex(value: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", enc.encode(value));
  return Array.from(new Uint8Array(digest))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

/**
 * recordInvoiceRequest — put the request in the LEADS store so the owner learns it happened.
 *
 * Keyed by the reference, not by a fresh uuid: the reference is derived from the request, so a
 * buyer who reloads the quotation, or a crawler that follows `?invoice=gbp`, updates ONE record
 * instead of filling the namespace with duplicates. `first_seen` is preserved across repeats so
 * the owner can see when the interest started.
 *
 * Stores only what the buyer supplied through the query. No IP address, no user agent, no
 * headers: a quotation is not a reason to start logging people.
 *
 * Returns true only when the write was confirmed. Never throws — a storage fault must not turn
 * a buyer's quotation into an error page.
 */
export async function recordInvoiceRequest(
  leads: KVNamespace | undefined,
  req: InvoiceRequest,
): Promise<boolean> {
  if (!leads) return false;
  try {
    const key = `lead:invoice:${(await sha256Hex(req.reference)).slice(0, 32)}`;
    const now = new Date().toISOString();
    let firstSeen = now;
    try {
      const prior = await leads.get(key);
      if (prior) {
        const parsed = JSON.parse(prior) as { first_seen?: string };
        if (typeof parsed.first_seen === "string") firstSeen = parsed.first_seen;
      }
    } catch {
      // An unreadable prior record is not a reason to drop the new one.
    }
    await leads.put(
      key,
      JSON.stringify({
        schema: "csoai.invoice-request/0.1",
        kind: "invoice-request",
        reference: req.reference,
        sku: req.sku,
        what: req.what,
        commissioned_by: req.commissioned_by ?? null,
        first_seen: firstSeen,
        last_seen: now,
        source: "councilof.ai invoice=gbp door",
        notification_state: "NOT_CONFIGURED",
      }),
    );
    return true;
  } catch {
    return false;
  }
}

/**
 * handoff — what a buyer must do, given what the store did or did not accept.
 * `what` is a short human description of the thing being commissioned.
 * `stored` is the confirmed result of recordInvoiceRequest, never an assumption.
 */
export function invoiceHandoff(reference: string, what: string, stored = false): InvoiceHandoff {
  const subject = `CSOAI invoice request ${reference}`;
  const body =
    `Reference: ${reference}\n` +
    `Requested: ${what}\n\n` +
    `Please raise the invoice for this reference.\n\n` +
    (stored
      ? `(This request is recorded against the reference above. This email adds a reply address ` +
        `to it; CSOAI already has the request itself.)`
      : `(This message is not sent by CSOAI — the endpoint that produced this reference stores ` +
        `nothing, so this email is the only thing that tells CSOAI the request exists.)`);
  return {
    recorded: stored,
    recorded_note: stored
      ? "This request IS recorded against the reference above, so CSOAI can see that you asked " +
        "and what for. Nothing is sent to you automatically: no notification is configured, so " +
        "the owner reads these and replies. Asking again updates the same record rather than " +
        "creating a second one."
      : "This request was NOT recorded. No datastore is bound to this deployment, so nothing here " +
        "has told CSOAI that you asked. The reference is derived from your request, not stored " +
        "against it — requesting the same thing again returns the same reference and still tells " +
        "nobody.",
    you_must_send_this: stored
      ? `Nothing further is required for CSOAI to see this request. Email the reference to ` +
        `${INVOICE_CONTACT} if you want the reply to reach a particular person or address.`
      : `Email the reference to ${INVOICE_CONTACT}. Until you do, no invoice can be raised, ` +
        "because no one at CSOAI knows this request happened.",
    contact: INVOICE_CONTACT,
    mailto: `mailto:${INVOICE_CONTACT}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`,
  };
}
