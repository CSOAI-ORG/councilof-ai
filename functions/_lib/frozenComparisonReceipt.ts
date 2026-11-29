import frozen from "../../public/interop/frozen-provision-hashes.json";
import { canonicalBytes, sha256Hex } from "./cardSign";
import type { ProvisionBinding } from "./provisionBinding";

export const REPORT_PATH = "/mechanism/frozen-live-comparison.json";
const ANCHORS: Record<string, string> = frozen.anchors;
const MAX_CAPTURE_AGE_MS = 60_000;
const MAX_REPORT_BYTES = 2 * 1024 * 1024;
const MATCH = "MATCHED_FROZEN_DIGEST_AT_CAPTURE";
const DIFFERENT = "DIFFERS_FROM_FROZEN_DIGEST_AT_CAPTURE";
const MISSING = "COMPARABLE_CAPTURE_UNAVAILABLE";
const HEX = /^[0-9a-f]{64}$/;

export type AssetBinding = { fetch(request: Request): Promise<Response> };

function record(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function utcTime(value: unknown): number {
  if (typeof value !== "string" || !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|\+00:00)$/.test(value))
    throw new Error("invalid UTC timestamp");
  const millis = Date.parse(value);
  if (!Number.isFinite(millis)) throw new Error("invalid UTC timestamp");
  return millis;
}

function inspectReport(report: unknown, checkedAt: number, bindings: ProvisionBinding[]) {
  if (!record(report) || report.schema !== "csoai.frozen-live-comparison/1" ||
      report.corpus_root !== frozen.corpus_root || report.normaliser_version !== frozen.normaliser_version ||
      !record(report.by_provision) || !record(report.documents) || Object.keys(report.by_provision).length !== Object.keys(ANCHORS).length)
    throw new Error("unrecognised corpus or denominator");
  const observedAt = utcTime(report.observed_at);
  if (observedAt > checkedAt) throw new Error("future report");
  const counts = { matched_at_capture: 0, changed_at_capture: 0, unavailable: 0, bounded_extracts: 0, fresh_at_use: 0, older_than_60s: 0 };
  const mappedIds = new Set(bindings.map(b => b.provision_id));
  const mapped: Record<string, unknown> = {};
  for (const [id, anchor] of Object.entries(ANCHORS)) {
    const row = report.by_provision[id];
    if (!record(row) || row.frozen_sha256 !== anchor) throw new Error("missing or unpinned provision");
    const capture = row.capture;
    let freshness = "UNOBSERVED";
    if (capture === null) {
      if (row.comparison !== MISSING) throw new Error("missing capture labelled as compared");
      counts.unavailable++;
    } else {
      if (!record(capture) || capture.normaliser_version !== frozen.normaliser_version ||
          typeof capture.source_sha256 !== "string" || !HEX.test(capture.source_sha256) ||
          typeof capture.normalised_sha256 !== "string" || !HEX.test(capture.normalised_sha256) ||
          typeof capture.source_url !== "string" || typeof capture.source_version !== "string" || !capture.source_version)
        throw new Error("malformed provision capture");
      const instrument = id.split(":")[0];
      const document = report.documents[instrument];
      const expectedEdition = new RegExp("^0" + instrument.slice(1) + "-\\d{8}$");
      if (!record(document) || document.state !== "EDITION_OBSERVED" || document.selected_version !== capture.source_version ||
          !(capture.source_version === instrument || expectedEdition.test(capture.source_version)) || !record(document.selected) ||
          document.selected.source_url !== capture.source_url || document.selected.source_sha256 !== capture.source_sha256 ||
          document.selected.fetched_at !== capture.fetched_at || typeof row.bounded_extract !== "boolean")
        throw new Error("capture differs from the selected source edition");
      if (row.bounded_extract) counts.bounded_extracts++;
      const source = new URL(capture.source_url);
      if (source.origin !== "https://publications.europa.eu" || !source.pathname.startsWith("/resource/cellar/") ||
          source.username || source.password || source.search || source.hash) throw new Error("unexpected source");
      const capturedAt = utcTime(capture.fetched_at);
      if (capturedAt > observedAt) throw new Error("capture postdates report");
      const same = capture.normalised_sha256 === anchor;
      if (row.comparison !== (same ? MATCH : DIFFERENT)) throw new Error("unreproducible comparison");
      if (same) counts.matched_at_capture++; else counts.changed_at_capture++;
      if (checkedAt - capturedAt <= MAX_CAPTURE_AGE_MS) {
        counts.fresh_at_use++;
        freshness = "WITHIN_60S_AT_USE";
      } else {
        counts.older_than_60s++;
        freshness = "OLDER_THAN_60S_AT_USE";
      }
    }
    if (mappedIds.has(id)) mapped[id] = { ...row, freshness };
  }
  return { observed_at: report.observed_at, counts, mapped };
}

async function readReport(response: Response) {
  if (!response.ok || !response.body) throw new Error("report unavailable");
  const reader = response.body.getReader();
  let size = 0;
  const chunks: Uint8Array[] = [];
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      size += value.length;
      if (size > MAX_REPORT_BYTES) throw new Error("report too large");
      chunks.push(value);
    }
  } catch (e) {
    await reader.cancel().catch(() => {});
    throw e;
  } finally {
    reader.releaseLock();
  }
  const bytes = new Uint8Array(size);
  let offset = 0;
  for (const chunk of chunks) { bytes.set(chunk, offset); offset += chunk.length; }
  return bytes;
}

/** Evaluate the complete pinned EU manifest before issuance. Source observations can be missing,
 * stale or different. None of these states establishes worldwide coverage or legal applicability. */
export async function frozenComparisonReceipt(
  assets: AssetBinding | undefined, checkedAt: string, bindings: ProvisionBinding[],
) {
  const base = {
    schema: "csoai.measurement-regulatory-receipt/1", checked_at: checkedAt, corpus_root: frozen.corpus_root,
    scoped_provisions: Object.keys(ANCHORS).length, scope: "EU_FROZEN_V1", report_path: REPORT_PATH,
    comparison_unit: "English extraction spans, normaliser " + frozen.normaliser_version,
    freshness_objective_seconds: MAX_CAPTURE_AGE_MS / 1000,
    global_coverage: "UNESTABLISHED", current_law_claim_state: "REVIEW_REQUIRED",
    bindings,
  };
  let outcome;
  let reportHash: string | null = null;
  try {
    if (!assets) throw new Error("missing asset binding");
    // Resolve the release's own static asset. Never accept a report or URL from a buyer.
    const request = new Request("https://councilof.ai" + REPORT_PATH, { redirect: "error", signal: AbortSignal.timeout(3000) });
    const response = await assets.fetch(request);
    const bytes = await readReport(response);
    reportHash = await sha256Hex(bytes);
    const report = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes));
    outcome = { state: "REPORT_CHECKED", ...inspectReport(report, utcTime(checkedAt), bindings) };
  } catch {
    outcome = { state: reportHash ? "REPORT_INVALID" : "REPORT_UNAVAILABLE", observed_at: null, counts: null, mapped: null };
  }
  const receipt = { ...base, ...outcome, report_sha256: reportHash };
  return { receipt, sha256: await sha256Hex(canonicalBytes(receipt)) };
}
