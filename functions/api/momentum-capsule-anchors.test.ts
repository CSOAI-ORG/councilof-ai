import { describe, expect, it, vi } from "vitest";
import { capsulesFigure, EVIDENCE_INDEX, HF, SCHEMA, type Deps } from "./_momentum";
import { _resetMomentumCache, onRequestGet } from "./momentum";

const DAY = "2026-11-29";
const AS_OF = `${DAY}T02:10:09Z`;
const DIR = `measurement-index/${DAY}`;
const INDEX = `${DIR}/measurement-index-v0.2-${DAY}.json`;
const HEAD = `${DIR}/measurement-index-chain-head-${DAY}.json`;
const BASE = `${HF}/datasets/${EVIDENCE_INDEX}/resolve/main/`;
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });

function fixture(head: unknown, headStatus = 200, includeHead = true): Deps {
  const files = [INDEX, INDEX.replace(/\.json$/, ".signed.json"), `${INDEX}.ots`, ...(includeHead ? [HEAD] : [])];
  const routes: Record<string, () => Response> = {
    [`${HF}/api/datasets/${EVIDENCE_INDEX}/tree/main/measurement-index`]: () => json([{ type: "directory", path: DIR }]),
    [`${HF}/api/datasets/${EVIDENCE_INDEX}/tree/main/${DIR}`]: () => json(files.map(path => ({ type: "file", path }))),
    [`${BASE}${INDEX}`]: () => json({ as_of: AS_OF, n_capsules_total: 10629 }),
    [`${BASE}${HEAD}`]: () => json(head, headStatus),
  };
  return {
    origin: "https://councilof.ai",
    now: () => new Date("2026-11-29T03:26:30Z"),
    fetch: (async input => routes[String(input)]?.() ?? json({ error: "unexpected fixture URL" }, 404)) as typeof fetch,
  };
}

async function read(head: unknown, status = 200, includeHead = true) {
  const result = await capsulesFigure(fixture(head, status, includeHead));
  expect(result.ok).toBe(true);
  if (!result.ok) throw new Error(result.reason);
  expect(result.value.fig.value).toBe(10629);
  expect(result.value.fig.as_of).toBe(AS_OF);
  expect(result.value.fig.source_url).toContain(INDEX);
  return result.value;
}

describe("capsule timestamps retain the dated scope of the reported anchors", () => {
  it("keeps old date/block pairs without assigning the largest historical block to the current index", async () => {
    const result = await read({ head_date: DAY, as_of: AS_OF, verification: { result: "CHAIN_INTACT" }, bitcoin_attested_days: [
      { date: "2026-09-26", heights: [968674] },
      { date: "2026-10-06", heights: [970162] },
    ] });
    expect(result.fig.detail).toContain(`index of ${DAY}`);
    expect(result.fig.detail).toContain("timestamp binding to these index bytes not established");
    expect(result.fig.detail).toContain("publisher reports index 2026-10-06 in Bitcoin block 970162");
    expect(result.fig.detail).not.toContain(`index of ${DAY} · in Bitcoin block`);
    expect(result.fig.detail_url).toBe("/measurement-capsules/");
    const anchor = result.anchors.find(a => a.id === "bitcoin_block");
    expect(anchor?.label).toContain("Publisher-reported");
    expect(anchor?.links).toEqual([
      { text: "index 2026-10-06 · block 970162", url: "https://mempool.space/block/970162" },
      { text: "index 2026-09-26 · block 968674", url: "https://mempool.space/block/968674" },
    ]);
    expect(anchor?.detail).toContain("not established by this read");
    expect(anchor?.detail).not.toContain("chain head");
  });

  it("does not upgrade even a matching day and manifest digest to proof of the current index bytes", async () => {
    const result = await read({ head_date: DAY, head_index_sha256: "a".repeat(64), verification: { result: "CHAIN_INTACT" }, bitcoin_attested_days: [{ date: DAY, heights: [975000] }] });
    expect(result.fig.detail).toContain(`publisher reports index ${DAY} in Bitcoin block 975000`);
    expect(result.fig.detail).toContain("binding to these index bytes not established");
    expect(result.anchors.find(a => a.id === "bitcoin_block")?.links?.[0].text).toBe(`index ${DAY} · block 975000`);
    expect(JSON.stringify(result.anchors)).not.toContain("is stamped in this block");
  });

  it.each([
    ["empty", { bitcoin_attested_days: [] }, 200, true],
    ["unavailable", {}, 503, true],
    ["unlisted", {}, 200, false],
    ["unreadable", { bitcoin_attested_days: "unknown" }, 200, true],
    ["unscoped or invalid", { bitcoin_attested_days: [{ heights: [970162] }, { date: DAY, heights: [null, -1, 0, 1.5, "970162"] }] }, 200, true],
  ])("preserves the current count and an unknown timestamp when anchor evidence is %s", async (_label, head, status, includeHead) => {
    const result = await read(head, status as number, includeHead as boolean);
    expect(result.fig.detail).toBe(`index of ${DAY} · Bitcoin timestamp binding to these index bytes not established`);
    expect(result.anchors.some(a => a.id === "bitcoin_block")).toBe(false);
  });
});

it.each(["", "&representation=capsule-anchor-scope-2026-11-29"])(
  "does not serve an older edge representation on the canonical URL (%s)", async (oldRepresentation) => {
  const oldKey = `https://councilof.ai/api/momentum?schema=${encodeURIComponent(SCHEMA)}${oldRepresentation}`;
  const oldText = `index of ${DAY} · in Bitcoin block 970162`;
  const cached = new Map<string, Response>([[oldKey, json({ schema: SCHEMA, figures: [{ id: "capsules", detail: oldText }] })]]);
  const matched: string[] = [];
  const upstream = vi.fn(fixture({ bitcoin_attested_days: [{ date: "2026-10-06", heights: [970162] }] }).fetch);
  const pending: Promise<unknown>[] = [];
  _resetMomentumCache();
  vi.stubGlobal("fetch", upstream);
  vi.stubGlobal("caches", { default: {
    match: async (key: Request) => { matched.push(key.url); return cached.get(key.url)?.clone(); },
    put: async (key: Request, response: Response) => { cached.set(key.url, response.clone()); },
  } });
  const ctx = { request: new Request("https://councilof.ai/api/momentum"), waitUntil: (p: Promise<unknown>) => pending.push(p) };
  try {
    const fresh = await onRequestGet(ctx as any);
    const payload = await fresh.json();
    await Promise.all(pending);
    expect(fresh.status).toBe(200);
    expect(fresh.headers.get("x-momentum-cache")).toBe("MISS");
    expect(fresh.headers.get("cache-control")).toBe("public, max-age=3600");
    expect(payload.schema).toBe(SCHEMA);
    expect(payload.figures.find((f: { id: string }) => f.id === "capsules").detail).toContain("binding to these index bytes not established");
    expect(JSON.stringify(payload)).not.toContain(oldText);
    expect(matched[0]).not.toBe(oldKey);
    expect(new URL(matched[0]).searchParams.get("representation")).toBe("registry-cumulative-footer-2026-11-30");
    const calls = upstream.mock.calls.length;
    const reused = await onRequestGet(ctx as any);
    expect(reused.headers.get("x-momentum-cache")).toBe("HIT");
    expect(await reused.json()).toEqual(payload);
    expect(upstream.mock.calls.length).toBe(calls);
  } finally {
    vi.unstubAllGlobals();
    _resetMomentumCache();
  }
});
