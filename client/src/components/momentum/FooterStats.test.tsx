import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import FooterStats from "./FooterStats";
import type { MomentumPayload, MomentumFigure } from "./momentum";

const figure = (id: string, label: string, display: string): MomentumFigure => ({
  id, label, display, display_sr: display, group: "reach", value: 1,
  unit: "fixture", as_of: "2026-11-29T16:00:00Z", as_of_basis: "source",
  source_url: "/interop/distribution-latest.json", source_label: "fixture census",
});
const payload = (figures: MomentumFigure[]): MomentumPayload => ({
  schema: "csoai.momentum/0.1", generated_at: "2026-11-30T04:00:00Z", ttl_seconds: 3600,
  rules: [], methodology_url: "/methodology/", listing_line: "", figures, listings: [], anchors: [], recent: [], omitted: [],
});

describe("compact footer evidence", () => {
  it("shows each publishing label with source, date and the short event qualification", () => {
    const html = renderToStaticMarkup(<FooterStats injected={{ kind: "ready", origin: "live", payload: payload([
      figure("registry_csoai_all_time", "CSOAI-labelled registry download events, cumulative", "1M+"),
      figure("registry_meok_all_time", "MEOK-labelled registry download events, cumulative", "≥ 2.9M+"),
      figure("hf_downloads_30d_other", "Other dataset downloads, 30 days", "230K+"),
    ]) }} />);
    expect(html).toContain("CSOAI registry downloads");
    expect(html).toContain("MEOK registry downloads");
    expect(html).toContain("2026-11-29");
    expect(html).toContain("automated and service reads");
    expect(html).toContain("CSOAI and MEOK labels stay separate");
    expect(html).toContain('href="/traction/#external-use"');
    expect(html).not.toContain("230K+");
    expect(html).not.toContain("<img");
  });
  it("does not invent counts or badge placeholders when no selected source answers", () => {
    expect(renderToStaticMarkup(<FooterStats injected={{ kind: "failed" }} />)).toBe("");
    expect(renderToStaticMarkup(<FooterStats injected={{ kind: "ready", origin: "live", payload: payload([]) }} />)).toBe("");
  });
  it("names the newest item beside the signing date when the source says it is older", () => {
    const f = { ...figure("capsules", "Measurement capsules in the signed index", "10.6K"), newest_item_date: "2026-11-04" };
    const html = renderToStaticMarkup(<FooterStats injected={{ kind: "ready", origin: "live", payload: payload([f]) }} />);
    expect(html).toContain("newest batch 2026-11-04");
    expect(html).toContain("index signed 2026-11-29, newest item 2026-11-04");
    expect(html).toContain("newest item dated 2026-11-04");
  });
});

it("exposes pending coverage alongside a current capsule batch", () => {
  const f = { ...figure("capsules", "Measurement capsules", "10.6K"), newest_item_date: "2026-11-29", pending_source_count: 9 };
  const html = renderToStaticMarkup(<FooterStats injected={{ kind: "ready", origin: "live", payload: payload([f]) }} />);
  expect(html).toContain("9 pending sources");
});
