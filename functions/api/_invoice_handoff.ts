/**
 * _invoice_handoff — the truthful ending of every GBP-invoice quotation.
 *
 * When LEADS KV is unbound (or in offline tests), `invoiceHandoff` reports `recorded: false`
 * plainly. When LEADS KV IS bound in production (`GET /api/lead -> {"bound":true}`),
 * `recordInvoiceHandoff` persists `invoice:<ISO>:<reference>` into `LEADS` KV so no inbound
 * enterprise quotation vanishes if the buyer fails to complete `mailto:`, while still telling
 * the buyer to email `contact@csoai.org` (storage is not an automated invoice dispatch).
 */

/** Contact of record for commercial requests. Never a different address. */
export const INVOICE_CONTACT = "contact@csoai.org";

export type InvoiceHandoff = {
  recorded: boolean;
  recorded_note: string;
  you_must_send_this: string;
  contact: string;
  mailto: string;
};

export interface LeadsStoreLike {
  put(key: string, value: string): Promise<void>;
}

/**
 * handoff — synchronous unbound fallback (stores nothing and states so plainly).
 */
export function invoiceHandoff(reference: string, what: string): InvoiceHandoff {
  const subject = `CSOAI invoice request ${reference}`;
  const body =
    `Reference: ${reference}\n` +
    `Requested: ${what}\n\n` +
    `Please raise the invoice for this reference.\n\n` +
    `(This message is not sent by CSOAI — the endpoint that produced this reference stores ` +
    `nothing, so this email is the only thing that tells CSOAI the request exists.)`;
  return {
    recorded: false,
    recorded_note:
      "This request was NOT recorded. No datastore is bound to this deployment, so nothing here " +
      "has told CSOAI that you asked. The reference is derived from your request, not stored " +
      "against it — requesting the same thing again returns the same reference and still tells " +
      "nobody.",
    you_must_send_this:
      `Email the reference to ${INVOICE_CONTACT}. Until you do, no invoice can be raised, ` +
      "because no one at CSOAI knows this request happened.",
    contact: INVOICE_CONTACT,
    mailto: `mailto:${INVOICE_CONTACT}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`,
  };
}

/**
 * recordInvoiceHandoff — persists the quotation reference to LEADS KV when bound; falls back
 * honestly to `invoiceHandoff` (`recorded: false`) when unbound or on KV write failure.
 * Never includes a currency figure or price.
 */
export async function recordInvoiceHandoff(
  reference: string,
  what: string,
  commissionedBy: string,
  leads?: LeadsStoreLike,
): Promise<InvoiceHandoff> {
  const base = invoiceHandoff(reference, what);
  if (!leads) return base;
  try {
    const at = new Date().toISOString();
    await leads.put(
      `invoice:${at}:${reference}`,
      JSON.stringify({
        kind: "invoice_quotation",
        reference,
        commissioned_by: commissionedBy || null,
        requested: what,
        at,
        notification_state: "STORED_IN_LEADS_KV_NO_EMAIL_ALERT",
      }),
    );
    return {
      ...base,
      recorded: true,
      recorded_note:
        "Quotation reference stored in CSOAI LEADS KV. Storage does not trigger an automatic email " +
        "or issue an invoice without owner confirmation.",
      you_must_send_this:
        `Email reference ${reference} to ${INVOICE_CONTACT} with your billing contact so CSOAI Ltd can confirm scope and issue the invoice.`,
    };
  } catch {
    return base;
  }
}
