import { japanArticleReceipt } from "./japanArticleReceipt";
import japanObservation from "../../public/mechanism/japan-egov-article-observation.json";
import { oecdPolicyReceipt } from "./oecdPolicyReceipt";
import policyObservation from "../../public/mechanism/oecd-ai-policy-observation.json";
import { corpus_root as frozenV3Root, counts as frozenV3Counts, built_at as frozenV3BuiltAt } from "../../public/interop/corpus-v3/manifest.json";
import releaseSnapshot from "../../public/mechanism/frozen-live-comparison.json";
import charter from "../../packages/venturi-capsule/charter_profiles/2026-11-29.json";
import frozen from "../../public/interop/frozen-provision-hashes.json";
import { canadaSectionReceipt } from "./canadaSectionReceipt";
import { checkPublisherValidators } from "./publisherValidators";
import { canonicalBytes, sha256Hex } from "./cardSign";
import type { ProvisionBinding } from "./provisionBinding";

export const REPORT_PATH = "/mechanism/frozen-live-comparison.json";
const CHARTER_CONTEXT = {
  schema: "csoai.measurement-charter-context/1",
  profile_id: charter.release_id,
  profile_sha256: "35476d9a771abb3f4ddf4fa6dd63b10afe5153f119557c2ec9e97c86106b0daf",
  foundational_principle: charter.care.principle,
  foundational_article: charter.care.foundational_article,
  partnership_pdf_sha256: charter.sources.partnership_pdf.sha256,
  operational_charter_sha256: charter.sources.operational_charter.sha256,
  wg_charter_state_at_capture: charter.working_group.charter,
  scope: "SOURCE_LINEAGE_ONLY",
};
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

const V3_BYTES_SHA256 = "c2752667cd5e1bf495768a62da3dd77bf6c49527fffdfc625ed4693af3be959b";

function inventoryAtCapture(value: unknown) {
  if (!record(value) || !record(value.counts) || value.sha256 !== V3_BYTES_SHA256 ||
      value.corpus_root !== frozenV3Root || value.built_at !== frozenV3BuiltAt ||
      Object.entries(frozenV3Counts).some(([key, n]) => (value.counts as Record<string, unknown>)[key] !== n))
    return { state: "INVENTORY_UNAVAILABLE_OR_INVALID" };
  return { state: "FROZEN_INVENTORY", sha256: V3_BYTES_SHA256, corpus_root: frozenV3Root, built_at: frozenV3BuiltAt,
    manifest_path: "/interop/corpus-v3/manifest.json", counts: frozenV3Counts };
}

/** The publisher re-hashes the global row file and checks its class totals. Issuance verifies the
 * immutable references and the totals in that published result, without reclassifying upstream law. */
function upstreamAtCapture(value: unknown, observedAt: number) {
  const gap = { state: "UPSTREAM_UNAVAILABLE_OR_INVALID", worldwide_completeness: "UNKNOWN" };
  if (!record(value) || value.state !== "UPSTREAM_OBSERVATION_VERIFIED" || value.authority !== "REVIEW_BRANCH_DATA" ||
      value.ref_at_capture !== "spine/daily" || value.worldwide_completeness !== "UNKNOWN" ||
      typeof value.commit !== "string" || !/^[0-9a-f]{40}$/.test(value.commit) ||
      typeof value.report_sha256 !== "string" || !HEX.test(value.report_sha256) ||
      typeof value.rows_sha256 !== "string" || !HEX.test(value.rows_sha256) || !record(value.upstream_classes)) return gap;
  const prefix = "https://raw.githubusercontent.com/CSOAI-ORG/corpus-watch/" + value.commit + "/data/spine/";
  const counts = Object.values(value.upstream_classes);
  if (value.report_url !== prefix + "report.json" || value.rows_url !== prefix + "provision_state.jsonl" ||
      !counts.length || !counts.every(n => typeof n === "number" && Number.isSafeInteger(n) && n >= 0) ||
      ![value.provisions, value.instrument_ids, value.jurisdiction_codes].every(n => typeof n === "number" && Number.isSafeInteger(n) && n > 0) ||
      (counts as number[]).reduce((a, b) => a + b, 0) !== value.provisions ||
      Date.parse(String(value.generated_at)) > observedAt || !Number.isFinite(Date.parse(String(value.generated_at)))) return gap;
  return { state: "PUBLISHER_VERIFIED_UPSTREAM_SNAPSHOT", authority: value.authority, commit: value.commit,
    generated_at: value.generated_at, report_url: value.report_url, report_sha256: value.report_sha256,
    rows_url: value.rows_url, rows_sha256: value.rows_sha256, upstream_classes: value.upstream_classes,
    provisions: value.provisions, instrument_ids: value.instrument_ids, jurisdiction_codes: value.jurisdiction_codes,
    worldwide_completeness: "UNKNOWN" };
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
  return { observed_at: report.observed_at, counts, mapped,
    frozen_v3_inventory: inventoryAtCapture(report.frozen_v3_inventory),
    global_spine: upstreamAtCapture(report.global_spine, observedAt),
  };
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

async function comparisonSource(assets: AssetBinding | undefined) {
  if (assets) {
    let response: Response | undefined;
    try {
      response = await assets.fetch(new Request("https://councilof.ai" + REPORT_PATH,
        { redirect: "manual", signal: AbortSignal.timeout(3000) }));
    } catch {
      // Pages may expose the release asset over HTTP while its worker binding is unavailable.
    }
    if (response?.ok) return { response, transport: "RELEASE_ASSET" };
    await response?.body?.cancel();
  }
  // The publisher emits compact sorted UTF-8 JSON plus LF. Verify byte parity in CI.
  const body = new TextDecoder().decode(canonicalBytes(releaseSnapshot)) + "\n";
  return { response: new Response(body), transport: "BUNDLED_RELEASE_SNAPSHOT" };
}

/** Evaluate the complete pinned EU manifest before issuance. Source observations can be missing,
 * stale or different. None of these states establishes worldwide coverage or legal applicability. */
export async function frozenComparisonReceipt(
  assets: AssetBinding | undefined, checkedAt: string, bindings: ProvisionBinding[], checkOfficialAtUse = false,
) {
  const base = {
    schema: "csoai.measurement-regulatory-receipt/1", checked_at: checkedAt, corpus_root: frozen.corpus_root,
    scoped_provisions: Object.keys(ANCHORS).length, scope: "EU_FROZEN_V1", report_path: REPORT_PATH,
    comparison_unit: "English extraction spans, normaliser " + frozen.normaliser_version,
    freshness_objective_seconds: MAX_CAPTURE_AGE_MS / 1000,
    global_coverage: "UNESTABLISHED", current_law_claim_state: "REVIEW_REQUIRED",
    bindings, charter_context: CHARTER_CONTEXT,
  };
  let outcome;
  let reportHash: string | null = null;
  try {
    const { response, transport } = await comparisonSource(assets);
    const bytes = await readReport(response);
    reportHash = await sha256Hex(bytes);
    const report = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes));
    const comparison = inspectReport(report, utcTime(checkedAt), bindings);
    const ids = [...new Set(Object.keys(ANCHORS).map(id => id.split(":")[0]))].sort();
    const [official_at_use, canada, oecd, japan] = await Promise.all([
      checkOfficialAtUse ? checkPublisherValidators(report.documents, ids) : undefined,
      canadaSectionReceipt(report.publisher_collections?.ca_federal, checkOfficialAtUse, utcTime(checkedAt)),
      oecdPolicyReceipt(report.policy_catalogues?.oecd_ai ?? policyObservation, checkOfficialAtUse, utcTime(checkedAt)),
      japanArticleReceipt(report.publisher_collections?.jp_egov ?? japanObservation, checkOfficialAtUse, utcTime(checkedAt)),
    ]);
    outcome = { state: "REPORT_CHECKED", report_transport: transport, ...comparison, publisher_collections: { ca_federal: canada, jp_egov: japan }, policy_catalogues: { oecd_ai: oecd }, ...(official_at_use ? { official_at_use } : {}) };
  } catch {
    outcome = { state: reportHash ? "REPORT_INVALID" : "REPORT_UNAVAILABLE", observed_at: null, counts: null, mapped: null, frozen_v3_inventory: null, global_spine: null,
      ...(checkOfficialAtUse ? { official_at_use: { current_source_claim: "HOLD_NO_VALIDATED_REPORT" } } : {}) };
  }
  const receipt = { ...base, ...outcome, report_sha256: reportHash };
  return { receipt, sha256: await sha256Hex(canonicalBytes(receipt)) };
}
