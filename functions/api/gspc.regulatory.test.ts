import { afterEach, expect, it, vi } from "vitest";
import { onRequestGet } from "./gspc";

afterEach(() => vi.unstubAllGlobals());

it("binds the dated public board and an uncached publisher screen without re-dating axes", async () => {
  const put = vi.fn().mockResolvedValue(undefined);
  vi.stubGlobal("caches", { default: { match: async () => undefined, put } });
  vi.stubGlobal("fetch", vi.fn(async () => new Response(null, { status: 503 })));
  const read = (suffix: string) => onRequestGet({
    request: new Request("https://councilof.ai/api/gspc?axis=governance" + suffix),
    env: {}, waitUntil: () => undefined,
  } as unknown as Parameters<typeof onRequestGet>[0]);
  const published = await (await read("")).json();
  expect(published.regulatory_context.scoped_provisions).toBe(417);
  expect(published.regulatory_context.state).toBe("REPORT_CHECKED");
  expect(published.regulatory_screen.mode).toBe("DATED_RELEASE_CAPTURE");
  expect(published.regulatory_screen.live_url).toContain("axis=governance&regulatory_check=live");
  expect(put).toHaveBeenCalledTimes(1);
  const reply = await read("&regulatory_check=live");
  const fresh = await reply.json();
  expect(reply.headers.get("cache-control")).toBe("no-store");
  expect(put).toHaveBeenCalledTimes(1);
  expect(fresh.regulatory_screen.original_axis_measurements_rerun).toBe(false);
  expect(fresh.regulatory_context.official_at_use.unknown).toBe(fresh.regulatory_context.official_at_use.expected);
  expect(fresh.regulatory_context.report_sha256).toBe(published.regulatory_context.report_sha256);
  expect(fresh.axes.map((a: {measurement_time: unknown}) => a.measurement_time)).toEqual(
    published.axes.map((a: {measurement_time: unknown}) => a.measurement_time));
});
