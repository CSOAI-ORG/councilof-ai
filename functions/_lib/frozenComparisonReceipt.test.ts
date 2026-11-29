import { describe, expect, it } from "vitest";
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
  it("keeps the full expected denominator on upstream failure", async () => {
    const data = await frozenComparisonReceipt(undefined, checked, binding);
    expect(data.receipt).toMatchObject({ state: "REPORT_UNAVAILABLE", scoped_provisions: 417, report_sha256: null, counts: null });
  });
});
