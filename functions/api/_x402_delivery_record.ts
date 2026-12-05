import { ownedOutputBinding, type SettledBuyer } from "./_buyer_purchase";
/** Transaction-linked CSOAI delivery evidence joined to a settled x402 transaction.
 *
 * This is NOT part of the x402 offer-receipt JWS and is deliberately unsigned bookkeeping.
 * It records prepared HTTP body bytes; this is not proof of network receipt.
 * KV get-then-put is not an atomic cross-region append-only operation.
 * The x402 receipt remains immutable and spec-shaped; this record is linked only by transaction.
 */
export const DELIVERY_RECORD_SCHEMA = "csoai.x402.delivery-record/0.1";
export const DELIVERY_KEY_PREFIX = "delivery:tx:";
// Private values in the existing namespace; receipt and delivery metadata stay body-free.
export const RETAINED_OUTPUT_SCHEMA = "csoai.x402.prepared-output/0.1";
export const RETAINED_OUTPUT_KEY_PREFIX = "delivery:body:v1:tx:";
export const RETAINED_OUTPUT_MAX_BYTES = 1024 * 1024;
export const RETAINED_OUTPUT_MAX_HEADER_BYTES = 8192;
export const RETAINED_OUTPUT_HEADERS = [
  "content-type", "content-disposition", "content-language", "content-encoding",
  "etag", "last-modified", "x-csoai-card-sha256", "x-csoai-feed-sha256",
  "x-csoai-sig-ed25519", "x-csoai-did", "x-csoai-payload-sha256", "x-csoai-regulatory-receipt", "x-csoai-regulatory-receipt-encoding",
  "x-payment-response", "payment-response",
] as const;
export const retainedOutputTxKey = (transaction: string): string =>
  `${RETAINED_OUTPUT_KEY_PREFIX}${transaction}`;

export type DeliveryRecord = {
  schema: typeof DELIVERY_RECORD_SCHEMA;
  transaction: string;
  resource: string;
  response_sha256: string;
  response_bytes: number;
  content_type: string;
  delivered_at: string;
  settled_tx_key: string;
  receipt_tx_key: string;
  signed: false;
  claim_boundary: string;
};

type KvLike = {
  get: (key: string) => Promise<string | null>;
  put: (key: string, value: string) => Promise<void>;
};

export type DeliveryStoreResult = {
  stored: boolean;
  existing: boolean;
  conflict: boolean;
  reason: string;
  key: string | null;
  write_outcome_unknown?: boolean;
};

export const deliveryTxKey = (transaction: string): string =>
  `${DELIVERY_KEY_PREFIX}${transaction}`;

function requiredTransaction(value: string): string {
  const tx = String(value || "").trim();
  if (!tx || tx.length > 256 || /\s/.test(tx)) throw new Error("transaction must be a non-empty token no longer than 256 characters");
  return tx;
}

export function buildDeliveryRecord(opts: {
  transaction: string;
  resource: string;
  response_sha256: string;
  response_bytes: number;
  content_type?: string | null;
  delivered_at?: string;
}): DeliveryRecord {
  const transaction = requiredTransaction(opts.transaction);
  const digest = String(opts.response_sha256 || "").trim();
  if (!/^[a-f0-9]{64}$/.test(digest)) throw new Error("response_sha256 must be 64 lowercase hexadecimal characters");
  if (!Number.isSafeInteger(opts.response_bytes) || opts.response_bytes < 0) throw new Error("response_bytes must be a non-negative safe integer");
  const resource = String(opts.resource || "").trim();
  if (!resource) throw new Error("resource is required");
  const delivered_at = opts.delivered_at || new Date().toISOString();
  const parsed = Date.parse(delivered_at);
  if (!Number.isFinite(parsed)) throw new Error("delivered_at must be ISO-8601 parseable");
  return {
    schema: DELIVERY_RECORD_SCHEMA,
    transaction,
    resource,
    response_sha256: digest,
    response_bytes: opts.response_bytes,
    content_type: opts.content_type == null ? "application/json; charset=utf-8" : String(opts.content_type),
    delivered_at: new Date(parsed).toISOString(),
    settled_tx_key: `settled:tx:${transaction}`,
    receipt_tx_key: `receipt:tx:${transaction}`,
    signed: false,
    claim_boundary:
      "Exact prepared HTTP-body identity recorded by the CSOAI server after a confirmed settle. This unsigned record covers the underlying HTTP artifact, not a re-enveloped MCP response. It does not prove buyer receipt/acceptance, payment finality, semantic truth, or retained bytes.",
  };
}

function isDeliveryRecord(value: unknown): value is DeliveryRecord {
  if (!value || typeof value !== "object" || Array.isArray(value)) return false;
  const v = value as DeliveryRecord;
  try {
    return v.schema === DELIVERY_RECORD_SCHEMA &&
      typeof v.transaction === "string" && requiredTransaction(v.transaction) === v.transaction &&
      typeof v.resource === "string" && v.resource.trim().length > 0 &&
      typeof v.response_sha256 === "string" && /^[a-f0-9]{64}$/.test(v.response_sha256) &&
      Number.isSafeInteger(v.response_bytes) && v.response_bytes >= 0 &&
      typeof v.content_type === "string" &&
      typeof v.delivered_at === "string" && Number.isFinite(Date.parse(v.delivered_at)) &&
      v.settled_tx_key === `settled:tx:${v.transaction}` &&
      v.receipt_tx_key === `receipt:tx:${v.transaction}` && v.signed === false &&
      typeof v.claim_boundary === "string" && v.claim_boundary.length > 0;
  } catch { return false; }
}

function sameDelivery(a: DeliveryRecord, b: DeliveryRecord): boolean {
  return a.schema === b.schema &&
    a.transaction === b.transaction &&
    a.resource === b.resource &&
    a.response_sha256 === b.response_sha256 &&
    a.response_bytes === b.response_bytes &&
    a.content_type === b.content_type;
}

// One total storage budget, shared by get and put. KV has no cancellation API.
export const DELIVERY_STORE_DEADLINE_MS = 250;
class DeliveryStorageTimeout extends Error {
  constructor(readonly phase: "get" | "put", readonly invoked: boolean) {
    super(`KV ${phase} deadline exceeded`);
  }
}
function storageBudget() {
  let expired = false;
  let phase: "get" | "put" = "get";
  let invoked = false;
  let timer: ReturnType<typeof setTimeout> | undefined;
  // Per-call timer: no global timer and no arithmetic on Workers' I/O-bound clocks.
  const timeout = new Promise<never>((_, reject) => {
    timer = setTimeout(() => { expired = true; reject(new DeliveryStorageTimeout(phase, invoked)); }, DELIVERY_STORE_DEADLINE_MS);
  });
  return {
    async run<T>(operation: () => Promise<T>, nextPhase: "get" | "put"): Promise<T> {
      if (expired) throw new DeliveryStorageTimeout(nextPhase, false);
      phase = nextPhase;
      invoked = false;
      return await Promise.race([timeout, Promise.resolve().then(() => {
        if (expired) throw new DeliveryStorageTimeout(nextPhase, false);
        invoked = true;
        return operation();
      })]);
    },
    clear() { if (timer !== undefined) clearTimeout(timer); },
  };
}

async function storeDeliveryWithinBudget(kv: KvLike | undefined, record: DeliveryRecord, budget: ReturnType<typeof storageBudget>): Promise<DeliveryStoreResult> {
  if (!kv) return { stored: false, existing: false, conflict: false, reason: "no REVENUE_KV bound", key: null };
  const key = deliveryTxKey(record.transaction);
  try {
    const current = await budget.run(() => kv.get(key), "get");
    if (current !== null) {
      try {
        const parsed = JSON.parse(current) as DeliveryRecord;
        if (isDeliveryRecord(parsed) && sameDelivery(parsed, record)) return { stored: false, existing: true, conflict: false, reason: "identical delivery already recorded", key };
        return { stored: false, existing: true, conflict: true, reason: "existing delivery record differs; refusing overwrite", key };
      } catch {
        return { stored: false, existing: true, conflict: true, reason: "existing delivery record is unreadable; refusing overwrite", key };
      }
    }
    await budget.run(() => kv.put(key, JSON.stringify(record)), "put");
    return { stored: true, existing: false, conflict: false, reason: "written", key };
  } catch (e) {
    if (e instanceof DeliveryStorageTimeout) {
      const unknown = e.phase === "put" && e.invoked;
      return { stored: false, existing: false, conflict: false, write_outcome_unknown: unknown,
        reason: unknown ? "KV put deadline exceeded; write outcome UNKNOWN, may commit later; no automatic retry" : "KV storage deadline exceeded before a write; no put attempted", key };
    }
    return { stored: false, existing: false, conflict: false, reason: `kv write failed: ${(e as Error).message}`, key };
  }
}

export async function storeDeliveryRecord(kv: KvLike | undefined, record: DeliveryRecord): Promise<DeliveryStoreResult> {
  const budget = storageBudget();
  try { return await storeDeliveryWithinBudget(kv, record, budget); }
  finally { budget.clear(); }
}

export async function readDeliveryByTransaction(kv: KvLike | undefined, transaction: string): Promise<DeliveryRecord | null> {
  if (!kv) return null;
  let tx: string;
  try { tx = requiredTransaction(transaction); } catch { return null; }
  const budget = storageBudget();
  try {
    const raw = await budget.run(() => kv.get(deliveryTxKey(tx)), "get");
    if (!raw) return null;
    const parsed = JSON.parse(raw) as DeliveryRecord;
    return isDeliveryRecord(parsed) && parsed.transaction === tx ? parsed : null;
  } catch {
    return null;
  } finally { budget.clear(); }
}

export type PaidResponseOptions = {
  kv?: KvLike;
  transaction?: string | null;
  resource: string;
  confirmedPaid: boolean;
  successfulOutput: boolean;
  paymentResponse?: string;
  buyer?: SettledBuyer;
  buyerState?: string;
  observationState?:string;
};

function deliveryHeaders(response: Response, state: string, paymentResponse?: string): Headers {
  const headers = new Headers(response.headers);
  headers.set("x-csoai-delivery-record-state", state);
  if (paymentResponse) headers.set("x-payment-response", paymentResponse);
  // Successful routes already put the settlement echo on their response. Expose that
  // existing header too, without requiring the caller to repeat it in options.
  const exposed = (headers.get("access-control-expose-headers") || "").split(",").map(v => v.trim()).filter(Boolean);
  for (const name of ["x-csoai-delivery-record-state", ...(headers.has("x-payment-response") ? ["x-payment-response"] : [])]) {
    if (!exposed.some(v => v.toLowerCase() === name)) exposed.push(name);
  }
  headers.set("access-control-expose-headers", exposed.join(", "));
  return headers;
}


/** Private prepared-output envelope. It is unsigned and is never included in receipt JSON.
 * KV get/put remains non-atomic; recovery must compare this envelope with delivery metadata.
 * No TTL, automatic deletion, retention SLA or customer-access capability is introduced.
 */
async function retainOutputWithinBudget(kv: KvLike, record: DeliveryRecord,
  response: Response, bytes: Uint8Array, budget: ReturnType<typeof storageBudget>, paymentResponse?: string, buyer?: SettledBuyer): Promise<string> {
  if (bytes.byteLength > RETAINED_OUTPUT_MAX_BYTES) return "NOT_RETAINED_TOO_LARGE";
  const headerSource = new Headers(response.headers);
  if (paymentResponse) headerSource.set("x-payment-response", paymentResponse);
  const headers = RETAINED_OUTPUT_HEADERS
    .filter(name => headerSource.has(name))
    .map(name => [name, headerSource.get(name)!]);
  if (new TextEncoder().encode(JSON.stringify({ status_text: response.statusText, headers })).byteLength > RETAINED_OUTPUT_MAX_HEADER_BYTES)
    return "NOT_RETAINED_HEADERS_TOO_LARGE";
  try {
    const key = retainedOutputTxKey(record.transaction);
    // Never replace an earlier/orphaned body or backfill a previous metadata-only delivery.
    if (await budget.run(() => kv.get(key), "get") !== null) return "CONFLICT";
    let binary = "";
    for (let offset = 0; offset < bytes.length; offset += 8192)
      binary += String.fromCharCode(...bytes.subarray(offset, offset + 8192));
    const envelope = {
      schema: RETAINED_OUTPUT_SCHEMA,
      ...(ownedOutputBinding(buyer,record.transaction,record.resource) ? {buyer_binding:ownedOutputBinding(buyer,record.transaction,record.resource)} : {}),
      transaction: record.transaction, resource: record.resource,
      delivery_tx_key: deliveryTxKey(record.transaction),
      response_sha256: record.response_sha256, response_bytes: bytes.byteLength,
      content_type: record.content_type,
      status: response.status, status_text: response.statusText, headers,
      delivered_at: record.delivered_at, body_base64: btoa(binary), signed: false,
      claim_boundary: "Private exact prepared HTTP body. Unsigned server bookkeeping; not proof of buyer receipt, acceptance or payment finality. Operator recovery only.",
    };
    await budget.run(() => kv.put(key, JSON.stringify(envelope)), "put");
    return "RETAINED";
  } catch (error) {
    if (error instanceof DeliveryStorageTimeout)
      return error.phase === "put" && error.invoked ? "UNKNOWN" : "NOT_RETAINED_DEADLINE";
    return "ERROR";
  }
}

function retentionHeaders(response: Response, state: string, buyerState?: string,observationState?:string): Headers {
  const headers = new Headers(response.headers);
  const name = "x-csoai-output-retention-state";
  headers.set(name, state);
  if(buyerState)headers.set("x-csoai-purchase-state",buyerState);
  if(observationState)headers.set("x-csoai-bookkeeping-state",observationState);
  const exposed = (headers.get("access-control-expose-headers") || "").split(",").map(v => v.trim()).filter(Boolean);
  if (!exposed.some(v => v.toLowerCase() === name)) exposed.push(name);
  if(buyerState && !exposed.some(v=>v.toLowerCase()==="x-csoai-purchase-state"))exposed.push("x-csoai-purchase-state");
  if(observationState&&!exposed.some(v=>v.toLowerCase()==="x-csoai-bookkeeping-state"))exposed.push("x-csoai-bookkeeping-state");
  headers.set("access-control-expose-headers", exposed.join(", "));
  return headers;
}

/** Call only at an inspected successful paid-output seam, never on status alone.
 * Finite, already-prepared response bytes are consumed once and returned unchanged.
 * Original bodies up to the engineering cap are retained privately in the existing KV.
 * Settlement, signing and HTTP output bytes are unchanged; retention is reported separately.
 */
export async function recordPaidResponse(response: Response, opts: PaidResponseOptions): Promise<Response> {
  if (!opts.confirmedPaid || !opts.successfulOutput || !response.ok || !response.body) return response;
  const bytes = new Uint8Array(await response.arrayBuffer());
  const transaction = typeof opts.transaction === "string" ? opts.transaction.trim() : "";
  let state = transaction ? (opts.kv ? "ERROR" : "UNRECORDED_NO_STORE") : "UNRECORDED_NO_TRANSACTION";
  let retention = transaction ? (opts.kv ? "ERROR" : "NOT_RETAINED_NO_STORE") : "NOT_RETAINED_NO_TRANSACTION";
  if (transaction && opts.kv) {
    let budget: ReturnType<typeof storageBudget> | undefined;
    try {
      const hash = await crypto.subtle.digest("SHA-256", bytes);
      const response_sha256 = Array.from(new Uint8Array(hash), b => b.toString(16).padStart(2, "0")).join("");
      const record = buildDeliveryRecord({
        transaction, resource: opts.resource, response_sha256, response_bytes: bytes.byteLength,
        content_type: response.headers.get("content-type") || "",
      });
      // One anchored 250ms budget for metadata AND body I/O, never a timer per helper.
      budget = storageBudget();
      const result = await storeDeliveryWithinBudget(opts.kv, record, budget);
      state = result.write_outcome_unknown ? "UNKNOWN" : result.stored ? "WRITTEN" : result.conflict ? "CONFLICT" : result.existing ? "ALREADY_RECORDED" : "ERROR";
      retention = result.write_outcome_unknown ? "UNKNOWN" : result.conflict ? "CONFLICT" :
        result.existing ? "EXISTING_UNCHECKED" : result.stored
          ? await retainOutputWithinBudget(opts.kv, record, response, bytes, budget, opts.paymentResponse, opts.buyer) : "ERROR";
    } catch { state = "ERROR"; retention = "ERROR"; }
    finally { budget?.clear(); }
  }
  const result = new Response(bytes, { status: response.status, statusText: response.statusText, headers: deliveryHeaders(response, state, opts.paymentResponse) });
  return new Response(result.body, { status: result.status, statusText: result.statusText, headers: retentionHeaders(result, retention, opts.buyerState,opts.observationState) });
}

/** A verified settlement followed by failed output is not successful delivery.
 * Preserve the original failure body/status and settlement echo without writing a row.
 */
export function markPaidUndeliveredResponse(response: Response, confirmedPaid: boolean, paymentResponse?: string): Response {
  if (!confirmedPaid) return response;
  const headers = deliveryHeaders(response, "NOT_DELIVERED", paymentResponse);
  headers.set("x-csoai-delivery-state", "PAID_NOT_DELIVERED");
  if (!(headers.get("access-control-expose-headers") || "")
    .split(",").some(name => name.trim().toLowerCase() === "x-csoai-delivery-state")) {
    headers.append("access-control-expose-headers", "x-csoai-delivery-state");
  }
  return new Response(response.body, { status: response.status, statusText: response.statusText, headers });
}
