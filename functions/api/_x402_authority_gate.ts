/**
 * Candidate opt-in seam for an authority-bound paid artifact.
 * Existing routes do not call this function. No new payment or settle call.
 * The reader MUST independently authenticate current consensus and signatures;
 * this module only binds the result to the exact prepared HTTP response.
 */
import {
  markPaidUndeliveredResponse,
  recordPaidResponse,
  RETAINED_OUTPUT_MAX_BYTES,
  type PaidResponseOptions,
} from "./_x402_delivery_record";

export type AuthorityBinding = {
  transaction: string;
  resource: string;
  responseSha256: string;
};
export type CurrentAuthority = AuthorityBinding & {
  scope: "RELEASE_PAID_ARTIFACT_V1";
  decision: "ALLOW" | "HOLD" | "DENY";
  observedAtMs: number;
  expiresAtMs: number;
  revision: string;
};
export type TrustedAuthorityReader = (
  expected: Readonly<AuthorityBinding>,
  signal: AbortSignal,
) => Promise<CurrentAuthority | null>;

const AUTHORITY_DEADLINE_MS = 500;
const MAX_OBSERVATION_AGE_MS = 2000;

function held(response: Response, opts: PaidResponseOptions, reason: string): Response {
  const status = opts.confirmedPaid ? 503 : 402;
  const body = new Response(JSON.stringify({
    error: "AUTHORITY_NOT_RELEASED", reason, settlementObserved: opts.confirmedPaid,
    retryPayment: false,
  }), { status, headers: { "content-type": "application/json", "cache-control": "no-store" } });
  // Keep a recorded settlement echo only when the existing payment path confirmed it.
  const echo = opts.paymentResponse || response.headers.get("x-payment-response") ||
    response.headers.get("payment-response") || undefined;
  return markPaidUndeliveredResponse(body, opts.confirmedPaid, echo);
}

export async function recordAuthorityBoundPaidResponse(
  response: Response,
  opts: PaidResponseOptions,
  readCurrentAuthority?: TrustedAuthorityReader,
): Promise<Response> {
  if (!opts.confirmedPaid || !opts.successfulOutput || !response.ok || !response.body)
    return held(response, opts, "payment/output not confirmed");
  const tx = typeof opts.transaction === "string" ? opts.transaction.trim() : "";
  if (!tx || tx.length > 256 || /\s/.test(tx) || !opts.resource)
    return held(response, opts, "missing binding");
  if (!readCurrentAuthority) return held(response, opts, "authority unavailable");
  try {
    const bytes = new Uint8Array(await response.arrayBuffer());
    if (bytes.byteLength > RETAINED_OUTPUT_MAX_BYTES)
      return held(response, opts, "artifact above candidate bound");
    const digest = Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)),
      b => b.toString(16).padStart(2, "0")).join("");
    const expected = Object.freeze({ transaction: tx, resource: opts.resource, responseSha256: digest });
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    let observed: CurrentAuthority | null;
    try {
      observed = await Promise.race([
        Promise.resolve().then(() => readCurrentAuthority(expected, controller.signal)),
        new Promise<null>(resolve => { timer = setTimeout(() => { controller.abort(); resolve(null); }, AUTHORITY_DEADLINE_MS); }),
      ]);
    } finally {
      if (timer !== undefined) clearTimeout(timer);
    }
    const now = Date.now();
    if (!observed || observed.scope !== "RELEASE_PAID_ARTIFACT_V1" || observed.decision !== "ALLOW" ||
        observed.transaction !== expected.transaction || observed.resource !== expected.resource ||
        observed.responseSha256 !== expected.responseSha256 || typeof observed.revision !== "string" ||
        !observed.revision || !Number.isSafeInteger(observed.observedAtMs) ||
        !Number.isSafeInteger(observed.expiresAtMs) || observed.observedAtMs > now ||
        now - observed.observedAtMs > MAX_OBSERVATION_AGE_MS || observed.expiresAtMs <= now)
      return held(response, opts, "authority missing, stale, denied or mismatched");
    // The existing helper retains exact bytes; no new settlement, generation, or signing.
    return await recordPaidResponse(new Response(bytes, {
      status: response.status, statusText: response.statusText, headers: response.headers,
    }), opts);
  } catch {
    return held(response, opts, "authority/read failure");
  }
}
