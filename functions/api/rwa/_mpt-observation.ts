/** Read a pinned MPT ledger entry from multiple public XRP Ledger peers. */
const PEERS = ["https://xrplcluster.com/", "https://s2.ripple.com:51234/", "https://honeycluster.io/"];
const HEX_64 = /^[0-9A-F]{64}$/i;
const MAX_BODY_BYTES = 32 * 1024;
const MAX_UINT64 = 18446744073709551615n;

export const MPT_ISSUANCE_ID = /^[0-9A-F]{48}$/i;
export const MPT_LEDGER_HASH = HEX_64;
const MPT_ISSUER = /^r[1-9A-HJ-NP-Za-km-z]{24,34}$/;
const SCHEMA = "csoai.xrpl-mpt-observation/0.1";

type Entry = {
  ledger_index: number;
  entry_index: string;
  issuer_account: string;
  flags: number;
  asset_scale: number;
  outstanding_amount_atomic: string;
};

type Reading =
  | { peer: string; state: "read"; entry: Entry }
  | { peer: string; state: "unavailable" | "conflict" };

function object(value: unknown): Record<string, unknown> {
  return value && typeof value === "object" && !Array.isArray(value)
    ? value as Record<string, unknown>
    : {};
}

function uint(value: unknown, max: number): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= 0 && value <= max;
}

async function readBody(response: Response): Promise<unknown> {
  if (!response.ok || !response.body) return null;
  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8", { fatal: true });
  let bytes = 0;
  let text = "";
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) return JSON.parse(text + decoder.decode());
      bytes += value.byteLength;
      if (bytes > MAX_BODY_BYTES) {
        await reader.cancel();
        return null;
      }
      text += decoder.decode(value, { stream: true });
    }
  } finally {
    reader.releaseLock();
  }
}

async function readPeer(peer: string, issuanceId: string, ledgerHash: string, fetcher: typeof fetch): Promise<Reading> {
  try {
    const response = await fetcher(peer, {
      method: "POST",
      // Workers supports manual redirects. readBody rejects 3xx without following them.
      redirect: "manual",
      signal: AbortSignal.timeout(4500),
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ method: "ledger_entry", params: [{ ledger_hash: ledgerHash, mpt_issuance: issuanceId }] }),
    });
    const reply = object(object(await readBody(response)).result);
    if (reply.error === "entryNotFound") return { peer, state: "conflict" };
    if (reply.status !== "success" || reply.validated !== true) return { peer, state: "unavailable" };

    const entry = object(reply.node);
    const ledgerIndex = reply.ledger_index;
    const flags = entry.Flags;
    const scale = entry.AssetScale ?? 0;
    const amount = entry.OutstandingAmount;
    if (reply.ledger_hash !== ledgerHash || entry.mpt_issuance_id !== issuanceId ||
        entry.LedgerEntryType !== "MPTokenIssuance" || typeof reply.index !== "string" ||
        !HEX_64.test(reply.index) || entry.index !== reply.index ||
        !uint(ledgerIndex, 0xffffffff) || ledgerIndex === 0 ||
        !uint(flags, 0xffffffff) || !uint(scale, 255) ||
        typeof entry.Issuer !== "string" || !MPT_ISSUER.test(entry.Issuer) ||
        typeof amount !== "string" || !/^(0|[1-9][0-9]{0,19})$/.test(amount) || BigInt(amount) > MAX_UINT64) {
      return { peer, state: "conflict" };
    }
    return {
      peer, state: "read",
      entry: { ledger_index: ledgerIndex, entry_index: reply.index, issuer_account: entry.Issuer,
        flags, asset_scale: scale, outstanding_amount_atomic: amount },
    };
  } catch {
    return { peer, state: "unavailable" };
  }
}

export async function observeMpt(issuanceId: string, ledgerHash: string, fetcher = fetch) {
  const replies = await Promise.all(PEERS.map(peer => readPeer(peer, issuanceId, ledgerHash, fetcher)));
  const reads = replies.filter((reply): reply is Extract<Reading, { state: "read" }> => reply.state === "read");
  const fingerprints = new Set(reads.map(({ entry }) => JSON.stringify(entry)));
  const conflicts = replies.some(reply => reply.state === "conflict") || fingerprints.size > 1;
  const state = conflicts ? "SOURCE_DISAGREEMENT" : reads.length < 2 ? "INSUFFICIENT_SOURCES" : "OBSERVED";
  return {
    schema: SCHEMA,
    scope: "unsigned_xrpl_ledger_observation",
    network: "xrpl-mainnet",
    observed_at: new Date().toISOString(),
    mpt_issuance_id: issuanceId,
    ledger_hash: ledgerHash,
    state,
    sources: replies.map(({ peer, state: sourceState }) => ({ peer, state: sourceState })),
    entry: state === "OBSERVED" ? reads[0].entry : null,
    ownership: "NOT_ESTABLISHED",
    share_class_binding: "NOT_ESTABLISHED",
    off_chain_reconciliation: "NOT_OBSERVED",
    settlement: "NOT_OBSERVED",
  };
}
