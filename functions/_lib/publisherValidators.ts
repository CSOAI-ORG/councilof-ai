const HOST = "https://publications.europa.eu";
const STRONG_ETAG = /^"[\x21\x23-\x7e]{1,128}"$/;
const DURATION_MS = 12000;
const KINDS = ["notice", "selected"] as const;
type Kind = typeof KINDS[number];
type ObjectRow = Record<string, unknown>;
type Check = { state: string; at: string; etag?: string };
type Result = Record<string, Partial<Record<Kind, Check>>>;

const object = (value: unknown): value is ObjectRow => !!value && typeof value === "object" && !Array.isArray(value);
const result = (state: string, etag?: string): Check => ({ state, at: new Date().toISOString(), ...(etag ? { etag } : {}) });

/** Check only validator pairs captured on the publisher GET that produced the digest. Each HEAD
 * targets that exact official resource. An ETag match concerns representation metadata. */
async function checkOne(meta: unknown, kind: Kind, signal: AbortSignal, fetcher: typeof fetch) {
  if (!object(meta) || typeof meta.source_url !== "string" || typeof meta.etag !== "string")
    return result("BASELINE_UNAVAILABLE");
  if (!STRONG_ETAG.test(meta.etag)) return result("BASELINE_VALIDATOR_WEAK_OR_INVALID");
  try {
    const url = new URL(meta.source_url);
    if (url.origin !== HOST || !url.pathname.startsWith("/resource/cellar/") || url.search || url.hash || url.username || url.password)
      return result("BASELINE_SOURCE_INVALID");
    const accept = kind === "notice" ? "application/rdf+xml" : "application/xhtml+xml, text/html;q=0.9";
    const response = await fetcher(url.href, { method: "HEAD", headers: { accept, "cache-control": "no-cache" }, redirect: "manual", cache: "no-store", signal });
    if (response.status !== 200 || response.redirected) return result("PUBLISHER_UNAVAILABLE");
    const etag = response.headers.get("etag");
    if (!etag || !STRONG_ETAG.test(etag)) return result("PUBLISHER_VALIDATOR_MISSING_OR_WEAK");
    return etag === meta.etag ? result("MATCH") : result("CHANGED", etag);
  } catch {
    return result(signal.aborted ? "DEADLINE" : "PUBLISHER_UNAVAILABLE");
  }
}

export async function checkPublisherValidators(
  documents: Record<string, unknown>, expectedInstruments: string[], fetcher: typeof fetch = fetch, deadlineMs = DURATION_MS,
) {
  const byInstrument: Result = {};
  const jobs: { id: string; kind: Kind; meta: unknown }[] = [];
  for (const id of expectedInstruments) {
    byInstrument[id] = {};
    const doc = documents[id];
    for (const kind of KINDS) jobs.push({ id, kind, meta: object(doc) ? doc[kind] : null });
  }
  const signal = AbortSignal.timeout(deadlineMs);
  // A custom transport can ignore AbortSignal. Its late response cannot alter this receipt.
  const deadline = new Promise<Check>(resolve => signal.addEventListener("abort", () => resolve(result("DEADLINE")), { once: true }));
  // At most four simultaneous official requests and one deadline for the entire set.
  async function worker() {
    for (let job = jobs.shift(); job; job = jobs.shift()) {
      byInstrument[job.id][job.kind] = signal.aborted ? result("DEADLINE") : await Promise.race([checkOne(job.meta, job.kind, signal, fetcher), deadline]);
    }
  }
  await Promise.all(Array.from({ length: Math.min(4, jobs.length) }, worker));
  const all = Object.values(byInstrument).flatMap(v => Object.values(v));
  const matched = all.filter(v => v.state === "MATCH").length;
  const changed = all.filter(v => v.state === "CHANGED").length;
  return {
    method: "OFFICIAL_HEAD_STRONG_ETAG", cache_seconds: 0, deadline_ms: deadlineMs,
    expected: all.length, matched, changed, unknown: all.length - matched - changed,
    current_source_claim: changed ? "HOLD_RECAPTURE" : all.length > 0 && matched === all.length ? "NAMED_VALIDATORS_MATCH" : "HOLD_UNCONFIRMED",
    by_instrument: byInstrument,
  };
}
