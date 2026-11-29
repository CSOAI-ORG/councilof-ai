import { beforeEach, describe, expect, it } from "vitest";
import { buildCite, sha256Hex } from "./_gspc_cite";
import { onRequestGet } from "./gspc";

type Ctx = Parameters<typeof onRequestGet>[0];
const ctx = (query: string): Ctx => ({
  request: new Request("https://councilof.ai/api/gspc" + query),
  env: {},
  params: {},
  waitUntil: () => {},
}) as unknown as Ctx;

beforeEach(() => {
  (globalThis as unknown as { caches: unknown }).caches = {
    default: { match: async () => undefined, put: async () => undefined },
  };
});

describe("copied GSPC citation preserves the source's quotation boundary", () => {
  it("carries the governance hold, exact limitation and separation with the citation", async () => {
    const served = await onRequestGet(ctx("?axis=governance"));
    const bytes = new Uint8Array(await served.arrayBuffer());
    const board = JSON.parse(new TextDecoder().decode(bytes));
    const cite = await (await onRequestGet(ctx("?axis=governance&format=cite"))).json();
    const row = board.axes.find((value: { axis: string }) => value.axis === "governance");
    expect(cite.sha256).toBe(await sha256Hex(bytes));
    expect(cite.bytes).toBe(bytes.byteLength);
    expect(cite.quotation_context).toMatchObject({
      state: "HELD",
      policy_as_of: board.daily_report_quotation.policy_as_of,
      held_axes: board.daily_report_quotation.held_axes,
      axis_limits: [{ axis: "governance", limit: row.limit }],
      corrections_url: "https://councilof.ai/corrections/",
    });
    expect(cite.text).toContain("HELD");
    expect(cite.text).toContain(board.daily_report_quotation.held_axes.governance);
    expect(cite.text).toContain(row.limit);
    expect(cite.text).toContain(board.totals.separation_public_count);
    expect(cite.text).toContain(board.daily_report_quotation.policy_as_of);
    expect(cite.text).toContain("https://councilof.ai/corrections/");
  });

  it("retains every listed hold when citing the whole board", async () => {
    const board = await (await onRequestGet(ctx(""))).json();
    const cite = await (await onRequestGet(ctx("?format=cite"))).json();
    expect(cite.quotation_context.state).toBe("HELD");
    expect(cite.quotation_context.held_axes).toEqual(board.daily_report_quotation.held_axes);
    for (const [axis, correction] of Object.entries(board.daily_report_quotation.held_axes)) {
      expect(cite.text).toContain(axis + " (" + correction + ")");
    }
  });

  it("does not promote an unheld axis to scientific or quotation clearance", async () => {
    const cite = await (await onRequestGet(ctx("?axis=safety&format=cite"))).json();
    expect(cite.quotation_context.state).toBe("NO_HOLD_LISTED");
    expect(cite.quotation_context.held_axes).toEqual({});
    expect(cite.text).toContain("does not establish scientific or quotation clearance");
    expect(cite.text).not.toContain("C-2026-1120-02");
  });

  it.each([
    {},
    { daily_report_quotation: { policy_as_of: "2026-11-22", held_axes: [] } },
    { daily_report_quotation: { policy_as_of: "2026-11-22", held_axes: { governance: null } } },
    { daily_report_quotation: { held_axes: {} } },
  ])("reports missing or malformed quotation policy as uncheckable", (payload) => {
    const bytes = new TextEncoder().encode(JSON.stringify(payload));
    const cite = buildCite({ bytes, sha256: "fixture-digest", url: "https://councilof.ai/api/gspc", axis: null });
    expect(cite.quotation_context).toMatchObject({ state: "UNCHECKABLE" });
    expect(cite.text).toContain("Quotation clearance is not established");
    expect(cite.text).not.toContain("NO_HOLD_LISTED");
  });
});
