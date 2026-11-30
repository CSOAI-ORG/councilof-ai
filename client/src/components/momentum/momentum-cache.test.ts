import { afterEach, describe, expect, it, vi } from "vitest";
import { loadMomentum, MOMENTUM_SCHEMA, MOMENTUM_SNAPSHOT_URL, MOMENTUM_URL, resetMomentum } from "./momentum";

const payload = { schema: MOMENTUM_SCHEMA, figures: [], listings: [], anchors: [], recent: [] };

afterEach(() => { vi.unstubAllGlobals(); resetMomentum(); });

describe("the shared momentum read revalidates corrected representations", () => {
  it("revalidates the canonical URL and still makes one shared read per page", async () => {
    const fetcher = vi.fn(async () => new Response(JSON.stringify(payload)));
    vi.stubGlobal("fetch", fetcher);
    resetMomentum();
    const first = loadMomentum();
    const second = loadMomentum();
    expect(second).toBe(first);
    expect(await first).toEqual({ kind: "ready", payload, origin: "live" });
    expect(fetcher).toHaveBeenCalledOnce();
    expect(fetcher).toHaveBeenCalledWith(MOMENTUM_URL, { cache: "no-cache", headers: { accept: "application/json" } });
    expect(MOMENTUM_URL).toBe("/api/momentum");
  });

  it("also revalidates the build snapshot when the live endpoint fails", async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(new Response("Unavailable", { status: 503 })).mockResolvedValueOnce(new Response(JSON.stringify(payload)));
    vi.stubGlobal("fetch", fetcher);
    resetMomentum();
    expect(await loadMomentum()).toEqual({ kind: "ready", payload, origin: "snapshot" });
    expect(fetcher.mock.calls.map(call => call[0])).toEqual([MOMENTUM_URL, MOMENTUM_SNAPSHOT_URL]);
    for (const [, init] of fetcher.mock.calls) expect(init).toEqual({ cache: "no-cache", headers: { accept: "application/json" } });
  });
});

describe("prerender uses the matching dated build snapshot", () => {
  it("keeps this build's figures when the public origin still serves the prior release", async () => {
    const snapshot = { ...payload, generated_at: "2026-11-30T05:05:14Z", figures: [{
      id: "registry_csoai_all_time", display: "1M+", label: "CSOAI cumulative registry events",
      value: 1013377, as_of: "2026-11-29T16:16:50Z",
      source_url: "https://councilof.ai/interop/distribution-latest.json",
    }] };
    const fetcher = vi.fn(async (url: string) => new Response(JSON.stringify(url === MOMENTUM_SNAPSHOT_URL ? snapshot : payload)));
    vi.stubGlobal("window", { __CSOAI_PRERENDER__: true });
    vi.stubGlobal("fetch", fetcher);
    const first = loadMomentum();
    expect(loadMomentum()).toBe(first);
    expect(await first).toEqual({ kind: "ready", payload: snapshot, origin: "snapshot" });
    expect(fetcher.mock.calls.map(call => call[0])).toEqual([MOMENTUM_SNAPSHOT_URL]);
  });

  it("leaves figures absent when the build snapshot fails instead of baking the previous live release", async () => {
    const fetcher = vi.fn(async (url: string) => url === MOMENTUM_SNAPSHOT_URL
      ? new Response("Unavailable", { status: 503 })
      : new Response(JSON.stringify(payload)));
    vi.stubGlobal("window", { __CSOAI_PRERENDER__: true });
    vi.stubGlobal("fetch", fetcher);
    expect(await loadMomentum()).toEqual({ kind: "failed" });
    expect(fetcher.mock.calls.map(call => call[0])).toEqual([MOMENTUM_SNAPSHOT_URL]);
  });
});
