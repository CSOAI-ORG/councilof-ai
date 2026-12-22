import { beforeAll, describe, expect, it } from "vitest";
import { RULE_V2_AXES, applyRuleV2, onRequestGet } from "./gspc";
import { ROWS_SEPARATION } from "./_gspc_rows_separation";
import { RULE_V2 } from "./_gspc_rows_rule_v2";

// Separation rule v2 (owner ruling 2026-12-02). The generated module is checked against an
// independent recomputation of every decision it states: the exact McNemar p from the held-out
// discordant counts, Holm across the tested axes, and the Newcombe (1998, method 10) lower bound of
// leader minus best baseline. The served board must never show a SEPARATED leader that rule v2 does
// not support, and the canonical count line must agree with the rows.

type V2 = Record<string, any>;
type Payload = { axes: Array<Record<string, any>>; totals: Record<string, any>; peritem_rows: Record<string, any> };

async function served(): Promise<Payload> {
  (globalThis as unknown as { caches: unknown }).caches = {
    default: { match: async () => undefined, put: async () => undefined },
  };
  const res = await onRequestGet({
    request: new Request("https://councilof.ai/api/gspc"),
    env: {},
    waitUntil: () => undefined,
  } as unknown as Parameters<typeof onRequestGet>[0]);
  return (await res.json()) as Payload;
}

function mcnemar(b: number, c: number): number | null {
  const n = b + c;
  if (n === 0) return null;
  const k = Math.min(b, c);
  let comb = 1n;
  let sum = 0n;
  for (let i = 0; i <= k; i++) {
    if (i > 0) comb = (comb * BigInt(n - i + 1)) / BigInt(i);
    sum += comb;
  }
  const p = Number((2n * sum * 10n ** 15n) / 2n ** BigInt(n)) / 1e15;
  return Math.min(1, p);
}

function wilson(k: number, n: number, z: number): [number, number] {
  const p = k / n;
  const d = 1 + (z * z) / n;
  const c = p + (z * z) / (2 * n);
  const m = z * Math.sqrt((p * (1 - p)) / n + (z * z) / (4 * n * n));
  return [Math.max(0, (c - m) / d), Math.min(1, (c + m) / d)];
}

function newcombeLower(a: number, b: number, c: number, d: number): number {
  const z = 1.6448536269514722;
  const n = a + b + c + d;
  const p1 = (a + b) / n;
  const p2 = (a + c) / n;
  const [l1] = wilson(a + b, n, z);
  const [, u2] = wilson(a + c, n, z);
  const den = (a + b) * (c + d) * (a + c) * (b + d);
  const phi = den === 0 ? 0 : (a * d - b * c) / Math.sqrt(den);
  const lo = p1 - p2 - Math.sqrt(Math.max(0, (p1 - l1) ** 2 - 2 * phi * (p1 - l1) * (u2 - p2) + (u2 - p2) ** 2));
  return Math.max(-1, lo);
}

const tested = Object.entries(RULE_V2.axes as unknown as Record<string, V2>).filter(([, v]) => v.verdict !== "UNTESTED");

describe("separation rule v2: the generated module recomputes", () => {
  it("binds the same per-item rows as the 2026-08-13 record", () => {
    expect(RULE_V2.peritem_sha256).toBe(ROWS_SEPARATION.peritem_sha256);
    expect(RULE_V2.delta).toBe(0.05);
    expect(RULE_V2.alpha).toBe(0.05);
  });

  it("tests 12 axes and leaves jail and swarm UNTESTED with a reason", () => {
    expect(tested.length).toBe(12);
    expect(RULE_V2.axes_tested).toBe(12);
    for (const ax of ["jail", "swarm"]) {
      const v = (RULE_V2.axes as unknown as Record<string, V2>)[ax];
      expect(v.verdict, ax).toBe("UNTESTED");
      expect(String(v.reason).length, ax).toBeGreaterThan(20);
    }
  });

  it("each held-out McNemar p recomputes from its discordant counts", () => {
    for (const [ax, v] of tested) {
      const t = v.held_table_leader_runner;
      const p = mcnemar(t.leader_only, t.runner_only);
      expect(p, ax).not.toBeNull();
      expect(Math.abs((p as number) - v.mcnemar_p), ax).toBeLessThan(1e-6);
      expect(t.both + t.leader_only + t.runner_only + t.neither, ax).toBe(v.held_items);
      expect(v.dev_items + v.held_items, ax).toBe(v.items);
    }
  });

  it("Holm decisions recompute across the tested axes", () => {
    const order = [...tested].sort((x, y) => x[1].mcnemar_p - y[1].mcnemar_p || (x[0] < y[0] ? -1 : 1));
    let stopped = false;
    order.forEach(([ax, v], i) => {
      const thr = 0.05 / (order.length - i);
      const rej = !stopped && v.mcnemar_p < thr;
      if (!rej) stopped = true;
      expect(v.holm_pass, ax).toBe(rej);
      expect(Math.abs(v.holm_threshold - thr), ax).toBeLessThan(1e-6);
    });
  });

  it("the baseline margin recomputes, and SEPARATED needs Holm AND the margin", () => {
    let separated = 0;
    for (const [ax, v] of tested) {
      const t = v.held_table_leader_baseline;
      const lo = newcombeLower(t.both, t.leader_only, t.baseline_only, t.neither);
      expect(Math.abs(lo - v.leader_minus_baseline_lower95_one_sided), ax).toBeLessThan(1e-4);
      const best = Math.max(...Object.values(v.baselines_held as Record<string, { k: number }>).map((b) => b.k));
      expect(t.both + t.baseline_only, ax).toBe(best);
      expect(v.margin_pass, ax).toBe(lo > 0.05);
      expect(v.separated, ax).toBe(v.holm_pass && v.margin_pass);
      expect(v.verdict, ax).toBe(v.separated ? "SEPARATED" : "TIE");
      if (v.separated) separated++;
    }
    expect(RULE_V2.axes_separated).toBe(separated);
  });
});

describe("separation rule v2 on the served board", () => {
  let board: Payload;
  beforeAll(async () => {
    board = await served();
  });

  it("publishes the rule and its result under peritem_rows", () => {
    const r = board.peritem_rows.separation_rule_v2;
    expect(r.rule_id).toBe("gspc-separation-rule-v2");
    expect(r.adopted).toBe("2026-12-02");
    expect(r.axes_tested).toBe(RULE_V2.axes_tested);
    expect(r.axes_separated).toBe(RULE_V2.axes_separated);
    expect(r.per_axis.length).toBe(Object.keys(RULE_V2.axes).length);
  });

  it("no model-comparison row reads SEPARATED unless rule v2 separates it", () => {
    const cmp = board.axes.filter((a) => a.kind === "model-comparison");
    expect(cmp.length).toBe(14);
    for (const a of cmp) {
      if (a.separation === "SEPARATED") expect(RULE_V2_AXES[a.axis]?.separated, a.axis).toBe(true);
    }
  });

  it("the canonical count line agrees with the rows", () => {
    const cmp = board.axes.filter((a) => a.kind === "model-comparison");
    const sep = cmp.filter((a) => a.separation === "SEPARATED").length;
    const tie = cmp.filter((a) => a.separation === "TIE").length;
    const unt = cmp.filter((a) => a.separation === "UNTESTED").length;
    expect(board.totals.separation_public_count).toContain(`${sep} of 14 model-comparison axes separated a leader`);
    expect(board.totals.separation_public_count).toContain(`${tie} TIE`);
    expect(board.totals.separation_public_count).toContain(`${unt} UNTESTED`);
    expect(sep).toBeLessThanOrEqual(RULE_V2.axes_separated);
  });
});

describe("applyRuleV2", () => {
  it("downgrades a SEPARATED row that rule v2 does not support, and says why", () => {
    const tie = applyRuleV2({ axis: "governance", kind: "model-comparison", separation: "SEPARATED" }) as Record<string, any>;
    expect(tie.separation).toBe("TIE");
    expect(tie.separation_rule_v2_note).toContain("rule v2");
    const unt = applyRuleV2({ axis: "jail", kind: "model-comparison", separation: "SEPARATED" }) as Record<string, any>;
    expect(unt.separation).toBe("UNTESTED");
    const none = applyRuleV2({ axis: "no-such-axis", kind: "model-comparison", separation: "SEPARATED" }) as Record<string, any>;
    expect(none.separation).toBe("UNTESTED");
  });

  it("leaves TIE, UNTESTED and non-comparison rows untouched", () => {
    const a = { axis: "governance", kind: "model-comparison", separation: "TIE" };
    expect(applyRuleV2(a)).toBe(a);
    const f = { axis: "x", kind: "deterministic-facts", separation: "SEPARATED" };
    expect(applyRuleV2(f)).toBe(f);
  });
});
