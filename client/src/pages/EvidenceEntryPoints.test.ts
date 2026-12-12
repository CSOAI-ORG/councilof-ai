import { readFileSync } from "node:fs";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { Router } from "wouter";
import { enquiryPreset, PILOT_MESSAGE } from "../lib/pilotEnquiry";
import Standards from "./Standards";

describe("evidence entry points", () => {
  it("links Standards readers to a reproducible example and the existing scoped pilot", () => {
    const html = renderToStaticMarkup(createElement(Router, {
      ssrPath: "/standards/",
      children: createElement(Standards),
    }));
    expect(html).toContain('href="/blog/measurement-capsules-checking-a-corrected-source/"');
    expect(html).toContain('href="/contact/?arm=pilot&amp;source=standards"');
    expect(enquiryPreset("?arm=pilot&source=standards")?.message).toContain("Entry page: Council of AI standards and references.");
    expect(enquiryPreset("?arm=pilot&source=unknown")?.message).toBe(PILOT_MESSAGE);
  });

  it("gives Forecast Replay a single canonical at the sitemap URL", () => {
    const html = readFileSync(new URL("../../../public/benchmarks/forecast-replay/index.html", import.meta.url), "utf8");
    const canonical = html.match(/<link rel="canonical" href="[^"]+">/g);
    expect(canonical).toEqual(['<link rel="canonical" href="https://councilof.ai/benchmarks/forecast-replay/">']);
  });

  it("carries the replay entry page through both links into the local pilot draft", () => {
    const html = readFileSync(new URL("../../../public/research/evidence-replay/index.html", import.meta.url), "utf8");
    const links = [...html.matchAll(/href="(\/contact\/\?[^"]+)">Request a scoped pilot/g)];
    expect(links).toHaveLength(2);
    for (const [, href] of links) {
      const url = new URL(href.replaceAll("&amp;", "&"), "https://councilof.ai");
      expect(enquiryPreset(url.search)?.message).toContain("Entry page: Evidence Replay.");
    }
    expect(enquiryPreset("?arm=pilot")?.message).toBe(PILOT_MESSAGE);
  });
});
