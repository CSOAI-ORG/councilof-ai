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
