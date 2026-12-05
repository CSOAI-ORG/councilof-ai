import { describe, expect, it } from "vitest";
import { checkPublisherValidators } from "./publisherValidators";

const resource = "https://publications.europa.eu/resource/cellar/unit";
const baseline = { source_url: resource, etag: '"edition-a"' };
const doc = { notice: baseline, selected: baseline };

describe("official publisher revalidation at issuance", () => {
  it("checks the exact captured URLs without redirects or local cache and records a timestamp per representation", async () => {
    const requests: Request[] = [];
    const seen = await checkPublisherValidators({ EU: doc }, ["EU"], async (input, init) => {
      requests.push(new Request(input, init));
      return new Response(null, { headers: { etag: baseline.etag } });
    });
    expect(requests).toHaveLength(2);
    for (const req of requests) {
      expect(req.url).toBe(resource);
      expect(req.method).toBe("HEAD");
      expect(req.headers.get("cache-control")).toBe("no-cache");
      expect(req.redirect).toBe("manual");
      expect(req.cache).toBe("no-store");
    }
    expect(seen).toMatchObject({ expected: 2, matched: 2, changed: 0, unknown: 0, current_source_claim: "NAMED_VALIDATORS_MATCH" });
    expect(Date.parse(seen.by_instrument.EU.notice!.at)).toBeGreaterThan(0);
  });
  it("holds a redirect even if the response advertises the original strong validator", async () => {
    const seen = await checkPublisherValidators({ EU: doc }, ["EU"], async (_url, init) => {
      expect(init?.redirect).toBe("manual");
      return new Response(null, { status: 302, headers: { location: "https://example.test/", etag: baseline.etag } });
    });
    expect(seen).toMatchObject({ expected: 2, matched: 0, unknown: 2, current_source_claim: "HOLD_UNCONFIRMED" });
  });
  it("holds source claims when a representation validator changed; gaps and weak baseline evidence never count as matches", async () => {
    const invalidHost = { ...baseline, source_url: "https://example.test/resource/cellar/doc" };
    const docs = { a: doc, b: { notice: null, selected: { ...baseline, etag: 'W/"a"' } },
      c: { notice: baseline, selected: invalidHost }, d: { notice: baseline, selected: baseline } };
    const replies = ['"edition-b"', 'W/"edition-a"', null, "503", "throw"];
    const seen = await checkPublisherValidators(docs, Object.keys(docs), async () => {
      const reply = replies.shift();
      if (reply === "throw") throw Error("offline");
      if (reply === "503") return new Response(null, { status: 503 });
      return new Response(null, { headers: reply ? { etag: reply } : {} });
    });
    expect(seen).toMatchObject({ expected: 8, changed: 1, matched: 0, unknown: 7, current_source_claim: "HOLD_RECAPTURE" });
    expect(seen.by_instrument.b).toMatchObject({ notice: { state: "BASELINE_UNAVAILABLE" }, selected: { state: "BASELINE_VALIDATOR_WEAK_OR_INVALID" } });
    expect(seen.by_instrument.c.selected?.state).toBe("BASELINE_SOURCE_INVALID");
  });
  it("closes all outstanding checks under one deadline even when a transport ignores abort", async () => {
    const seen = await checkPublisherValidators({ a: doc, b: doc, c: doc }, ["a", "b", "c"], () => new Promise<Response>(() => {}), 15);
    expect(seen).toMatchObject({ expected: 6, matched: 0, unknown: 6, deadline_ms: 15, current_source_claim: "HOLD_UNCONFIRMED" });
    expect(Object.values(seen.by_instrument).flatMap(v => Object.values(v)).every(v => v.state === "DEADLINE")).toBe(true);
  });
  it("does not probe arbitrary instruments in a report", async () => {
    let called = 0;
    const result = await checkPublisherValidators({ extra: doc }, ["missing"], async () => { called++; return new Response(); });
    expect(called).toBe(0);
    expect(result.current_source_claim).toBe("HOLD_UNCONFIRMED");
    expect(Object.keys(result.by_instrument)).toEqual(["missing"]);
  });
});
