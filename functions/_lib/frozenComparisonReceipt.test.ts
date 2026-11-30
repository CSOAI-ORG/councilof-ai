import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { describe, expect, it, vi } from "vitest";
import frozen from "../../public/interop/frozen-provision-hashes.json";
import { canonicalBytes, sha256Hex } from "./cardSign";
import { bindingFor } from "./provisionBinding";
import { frozenComparisonReceipt, REPORT_PATH } from "./frozenComparisonReceipt";

const checked = "2026-11-29T03:00:00.000Z";
const article = "32024R1689:50";
const older = "32016R0679:1";
const source = "https://publications.europa.eu/resource/cellar/example/DOC_1";
const missing = { comparison: "COMPARABLE_CAPTURE_UNAVAILABLE", capture: null };
const binding = [bindingFor(article, "PREDICATE")];
type Row = { bounded_extract?: boolean; frozen_sha256: string; comparison: string; capture: null | Record<string, string> };

function fixture() {
  const rows: Record<string, Row> = {};
  for (const [id, hash] of Object.entries(frozen.anchors)) rows[id] = { frozen_sha256: hash, ...missing };
  const capture = {
    source_url: source, source_sha256: "c".repeat(64), normaliser_version: frozen.normaliser_version,
    source_version: "02024R1689-20260727", fetched_at: "2026-11-29T02:59:00Z", normalised_sha256: "e".repeat(64),
  };
  rows[article] = { ...rows[article], bounded_extract: false, comparison: "DIFFERS_FROM_FROZEN_DIGEST_AT_CAPTURE", capture };
  rows[older] = { ...rows[older], bounded_extract: true, comparison: "MATCHED_FROZEN_DIGEST_AT_CAPTURE",
    capture: { ...capture, source_version: "32016R0679", fetched_at: "2026-11-29T02:58:59Z", normalised_sha256: rows[older].frozen_sha256 } };
  return { schema: "csoai.frozen-live-comparison/1", normaliser_version: frozen.normaliser_version,
    corpus_root: frozen.corpus_root, observed_at: checked, by_provision: rows,
    documents: {
      "32024R1689": { state: "EDITION_OBSERVED", selected_version: capture.source_version, selected: capture },
      "32016R0679": { state: "EDITION_OBSERVED", selected_version: "32016R0679", selected: rows[older].capture },
    },
  };
}

async function evaluate(report: ReturnType<typeof fixture>) {
  const raw = JSON.stringify(report);
  const assets = { fetch: async (req: Request) => {
    expect(req.url).toBe("https://councilof.ai" + REPORT_PATH);
    return new Response(raw);
  } };
  const data = await frozenComparisonReceipt(assets, checked, binding);
  expect(data.receipt.report_sha256).toBe(await sha256Hex(new TextEncoder().encode(raw)));
  expect(data.sha256).toBe(await sha256Hex(canonicalBytes(data.receipt)));
  return data.receipt;
}

describe("a measurement's comparison receipt", () => {
  it("accounts for every scoped anchor and distinguishes capture age, text change and applicability", async () => {
    const r = await evaluate(fixture());
    expect(r.state).toBe("REPORT_CHECKED");
    expect(r.counts).toEqual({ matched_at_capture: 1, changed_at_capture: 1, unavailable: 415, bounded_extracts: 1, fresh_at_use: 1, older_than_60s: 1 });
    expect(r.mapped).toMatchObject({ [article]: { comparison: "DIFFERS_FROM_FROZEN_DIGEST_AT_CAPTURE", freshness: "WITHIN_60S_AT_USE" } });
    expect(Object.keys(r.mapped!)).toEqual([article]);
    expect(r.current_law_claim_state).toBe("REVIEW_REQUIRED");
    expect(r.global_coverage).toBe("UNESTABLISHED");
  });
  it.each([
    ["missing row", (s: ReturnType<typeof fixture>) => { delete s.by_provision[older]; }],
    ["unmapped row relabelled", (s: ReturnType<typeof fixture>) => { s.by_provision[older].comparison = "DIFFERS_FROM_FROZEN_DIGEST_AT_CAPTURE"; }],
    ["different corpus", (s: ReturnType<typeof fixture>) => { s.corpus_root = "0".repeat(64); }],
    ["capture after report", (s: ReturnType<typeof fixture>) => { s.by_provision[older].capture!.fetched_at = "2026-12-01T01:00:00Z"; }],
    ["wrong instrument edition", (s: ReturnType<typeof fixture>) => { s.by_provision[older].capture!.source_version = "32024R1689"; }],
    ["non-official source", (s: ReturnType<typeof fixture>) => { s.by_provision[article].capture!.source_url = "https://example.org/resource/cellar/test"; }],
    ["uncomparable normaliser", (s: ReturnType<typeof fixture>) => { s.by_provision[article].capture!.normaliser_version = "2"; }],
  ] as const)("withholds comparison counts for %s", async (_, change) => {
    const s = fixture();
    change(s);
    expect(await evaluate(s)).toMatchObject({ state: "REPORT_INVALID", counts: null, current_law_claim_state: "REVIEW_REQUIRED" });
  });
  it("binds the separate frozen v3 inventory and digest-pinned upstream counts, rejecting a relabelled denominator", async () => {
    const s = fixture();
    const manifestBytes = readFileSync(new URL("../../public/interop/corpus-v3/manifest.json", import.meta.url));
    const { counts, corpus_root, built_at } = JSON.parse(manifestBytes.toString());
    const inv = { counts, corpus_root, built_at, sha256: createHash("sha256").update(manifestBytes).digest("hex") };
    const commit = "a".repeat(40), prefix = "https://raw.githubusercontent.com/CSOAI-ORG/corpus-watch/" + commit + "/data/spine/";
    const spine = { state: "UPSTREAM_OBSERVATION_VERIFIED", authority: "REVIEW_BRANCH_DATA", ref_at_capture: "spine/daily",
      commit, generated_at: checked, worldwide_completeness: "UNKNOWN", report_url: prefix + "report.json",
      rows_url: prefix + "provision_state.jsonl", rows_sha256: "b".repeat(64), report_sha256: "d".repeat(64),
      provisions: 5, instrument_ids: 2, jurisdiction_codes: 1, upstream_classes: { UNCHANGED: 2, PINNED_NOT_CHECKED: 3 } };
    const data = Object.assign(s, { frozen_v3_inventory: inv, global_spine: spine });
    const r = await evaluate(data);
    expect(r.frozen_v3_inventory).toMatchObject({ state: "FROZEN_INVENTORY", counts });
    expect(r.global_spine).toMatchObject({ state: "PUBLISHER_VERIFIED_UPSTREAM_SNAPSHOT", upstream_classes: spine.upstream_classes });
    spine.provisions = 6;
    inv.sha256 = "e".repeat(64);
    const altered = await evaluate(data);
    expect(altered.counts).toEqual(r.counts);
    expect(altered.global_spine?.state).toBe("UPSTREAM_UNAVAILABLE_OR_INVALID");
    expect(altered.frozen_v3_inventory?.state).toBe("INVENTORY_UNAVAILABLE_OR_INVALID");
  });
  it("uses official validation on requested issuance, and preserves measured data when official access fails", async () => {
    const s = fixture(), raw = JSON.stringify(s);
    const assets = { fetch: async () => new Response(raw) };
    const get = vi.fn(async () => new Response(null, { headers: { etag: '"changed"' } }));
    vi.stubGlobal("fetch", get);
    try {
      const preview = await frozenComparisonReceipt(assets, checked, binding);
      expect(preview.receipt).not.toHaveProperty("official_at_use");
      expect(get).not.toHaveBeenCalled();
      const metadata = { ...s.documents["32024R1689"].selected, etag: '"before"' };
      const report = { ...s, documents: { ...s.documents, "32024R1689": { ...s.documents["32024R1689"], selected: metadata } } };
      const upstream = { fetch: async () => new Response(JSON.stringify(report)) };
      const issued = await frozenComparisonReceipt(upstream, checked, binding, true);
      expect(issued.receipt).toMatchObject({ state: "REPORT_CHECKED", current_law_claim_state: "REVIEW_REQUIRED",
        official_at_use: { expected: 12, matched: 0, changed: 1, unknown: 11, current_source_claim: "HOLD_RECAPTURE" } });
      expect(get).toHaveBeenCalledTimes(1);
      expect(issued.sha256).toBe(await sha256Hex(canonicalBytes(issued.receipt)));
    } finally { vi.unstubAllGlobals(); }
  });

  it("binds the same dated January lineage as the portable capsule", async () => {
    const r = await evaluate(fixture());
    const bytes = readFileSync("packages/venturi-capsule/charter_profiles/2026-11-29.json");
    expect(r.charter_context).toMatchObject({
      profile_sha256: createHash("sha256").update(bytes).digest("hex"),
      foundational_article: 1, foundational_principle: "The Maternal Covenant",
      scope: "SOURCE_LINEAGE_ONLY",
    });
  });

  it("recovers an absent or failed static binding using only the fixed public Council file", async () => {
    const raw = JSON.stringify(fixture());
    const publicRead = vi.fn(async (req: Request) => {
      expect(req.url).toBe("https://councilof-ai.pages.dev" + REPORT_PATH);
      expect(req.redirect).toBe("error");
      return new Response(raw);
    });
    vi.stubGlobal("fetch", publicRead);
    try {
      for (const assets of [undefined, { fetch: async () => new Response(null, { status: 404 }) },
        { fetch: async () => { throw new Error("binding unavailable"); } }]) {
        const r = await frozenComparisonReceipt(assets, checked, binding);
        expect(r.receipt).toMatchObject({ state: "REPORT_CHECKED", report_transport: "PUBLIC_PAGES_ASSET",
          report_sha256: await sha256Hex(new TextEncoder().encode(raw)) });
      }
      const invalid = await frozenComparisonReceipt({ fetch: async () => new Response("{}") }, checked, binding);
      expect(invalid.receipt.state).toBe("REPORT_INVALID");
      expect(publicRead).toHaveBeenCalledTimes(3);
    } finally { vi.unstubAllGlobals(); }
  });

  it("keeps the full expected denominator on upstream failure", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(null, { status: 503 })));
    try {
      const data = await frozenComparisonReceipt(undefined, checked, binding);
      expect(data.receipt).toMatchObject({ state: "REPORT_UNAVAILABLE", scoped_provisions: 417, report_sha256: null, counts: null });
      expect(data.receipt.charter_context.foundational_article).toBe(1);
    } finally { vi.unstubAllGlobals(); }
  });
});
