import { beforeEach, describe, expect, it, vi } from "vitest";
import { onRequestGet, onRequestHead } from "./gspc";
import { onRequestGet as axisAlias } from "./gspc/axis/[axis]";

type Ctx = Parameters<typeof onRequestGet>[0];
const pending: Promise<unknown>[] = [];
const ctx = (query: string, params: Record<string, string> = {}): Ctx =>
  ({
    request: new Request("https://councilof.ai/api/gspc" + query),
    env: {},
    params,
    waitUntil: (p: Promise<unknown>) => void pending.push(p),
  }) as unknown as Ctx;

let match: ReturnType<typeof vi.fn>;
let put: ReturnType<typeof vi.fn>;
beforeEach(async () => {
  await Promise.all(pending.splice(0));
  match = vi.fn(async () => undefined);
  put = vi.fn(async () => undefined);
  (globalThis as unknown as { caches: unknown }).caches = { default: { match, put } };
});

describe("GSPC selector and browser-readable error semantics", () => {
  it.each([
    "?axis=",
    "?axis=%20",
    "?axis=governance&axis=safety",
    "?axis=governance&axis=governance",
    "?axis=&format=cite",
    "?axis=governance&axis=safety&format=cite",
  ])("rejects an empty or repeated selector instead of broadening or narrowing it: %s", async (query) => {
    // A stale full-board cache entry must never turn malformed input into a successful result.
    match.mockResolvedValue(new Response(JSON.stringify({ axes: [{ axis: "unexpected" }] })));
    const response = await onRequestGet(ctx(query));
    expect(response.status).toBe(400);
    expect(response.headers.get("access-control-allow-origin")).toBe("*");
    expect(response.headers.get("cache-control")).toBe("no-store");
    const body = await response.json();
    expect(body.error).toBe("invalid axis parameter");
    expect(body.message).toMatch(/omit axis/i);
    expect(body.known).toContain("governance");
    expect(body.axes).toBeUndefined();
    expect(body.axis).toBeUndefined();
    expect(match).not.toHaveBeenCalled();
    expect(put).not.toHaveBeenCalled();
  });

  it.each(["?axis=no-such-axis", "?axis=no-such-axis&format=cite"])(
    "makes the known-axis recovery list readable to browser clients: %s",
    async (query) => {
      const response = await onRequestGet(ctx(query));
      expect(response.status).toBe(404);
      expect(response.headers.get("access-control-allow-origin")).toBe("*");
      expect(response.headers.get("cache-control")).toBe("no-store");
      const body = await response.json();
      expect(body).toMatchObject({ error: "unknown axis", known: expect.arrayContaining(["governance"]) });
      expect(body.axis).toBeUndefined();
      expect(match).not.toHaveBeenCalled();
    },
  );

  it("retains the same error contract for the path alias and HEAD", async () => {
    const alias = await axisAlias(ctx("/axis/no-such-axis", { axis: "no-such-axis" }) as never);
    const head = await onRequestHead(ctx("?axis=no-such-axis"));
    for (const response of [alias, head]) {
      expect(response.status).toBe(404);
      expect(response.headers.get("access-control-allow-origin")).toBe("*");
      expect(response.headers.get("cache-control")).toBe("no-store");
    }
    expect(await head.text()).toBe("");
  });

  it("keeps omission as the full-board request and a valid selector as one axis", async () => {
    const full = await onRequestGet(ctx(""));
    const selected = await onRequestGet(ctx("?axis=governance"));
    expect([full.status, selected.status]).toEqual([200, 200]);
    const fullBody = await full.json();
    const selectedBody = await selected.json();
    expect(fullBody.axes.length).toBeGreaterThan(1);
    expect(fullBody.axis).toBeUndefined();
    expect(selectedBody.axes.map((row: { axis: string }) => row.axis)).toEqual(["governance"]);
    expect(selectedBody.axis).toEqual(selectedBody.axes[0]);
    expect(selectedBody.totals.axes).toBe(1);
    expect(selectedBody.daily_report_quotation.held_axes.governance).toEqual(fullBody.daily_report_quotation.held_axes.governance);
    expect(selectedBody.totals.quotable_axes).toBe(selectedBody.totals.measured_axes);
  });
});
