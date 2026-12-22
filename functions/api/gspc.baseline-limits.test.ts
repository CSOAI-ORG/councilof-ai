import { describe, expect, it } from "vitest";
import { BASELINE_SWEEP_20261125, baselineLimit } from "./_gspc_baseline_limits";
import { onRequestGet } from "./gspc";

// The trivial-baseline limit on six model-comparison rows (sweep of 2026-11-25, pre-registered; see
// _gspc_baseline_limits.ts). Each text is served as typed, and every figure it prints is held here:
// the interval is recomputed from k and n with the pre-registered Wilson rule, n is the row's own,
// the fleet mean is the row's own, and the baseline's lower bound is at or above that fleet mean,
// which is the reason the row states the limit. No other field of these rows is touched; the
// row-level comparison in _board_snapshot.test.ts holds the rest.
const SIX = ["continuity", "machinery-conformity", "care", "cross-reality", "detector-interop", "jail"];
const Z = 1.959964;

type Row = { axis: string; limit?: unknown; n?: number; fleet_mean?: number; separation?: string; status?: string };

async function served(search = ""): Promise<{ axes: Row[] }> {
  (globalThis as unknown as { caches: unknown }).caches = {
    default: { match: async () => undefined, put: async () => undefined },
  };
  const res = await onRequestGet({
    request: new Request("https://councilof.ai/api/gspc" + search),
    env: {},
    waitUntil: () => undefined,
  } as unknown as Parameters<typeof onRequestGet>[0]);
  return (await res.json()) as { axes: Row[] };
}

function wilson(k: number, n: number): [number, number, number] {
  const p = k / n;
  const d = 1 + (Z * Z) / n;
  const c = (p + (Z * Z) / (2 * n)) / d;
  const h = (Z * Math.sqrt((p * (1 - p)) / n + (Z * Z) / (4 * n * n))) / d;
  return [p, c - h, c + h];
}

describe("trivial-baseline limits (sweep of 2026-11-25)", () => {
  it("covers exactly the six rows, and every printed interval is k/n with its Wilson 95% interval to three decimals", () => {
    expect(Object.keys(BASELINE_SWEEP_20261125).sort()).toEqual([...SIX].sort());
    for (const axis of SIX) {
      const f = BASELINE_SWEEP_20261125[axis];
      const [p, lo, hi] = wilson(f.k, f.n);
      expect(f.acc, axis).toBe(p.toFixed(3));
      expect(f.lo, axis).toBe(lo.toFixed(3));
      expect(f.hi, axis).toBe(hi.toFixed(3));
      const text = baselineLimit(axis);
      expect(text, axis).toContain(`gets ${f.k} of ${f.n} ${f.unit} right, ${f.acc} (95% interval ${f.lo} to ${f.hi})`);
      expect(text, axis).toContain(`above the fleet mean of ${f.fleet}`);
      expect(text, axis).toContain("So this axis cannot show how a model applies the rule");
    }
  });

  it("GET /api/gspc serves each limit as typed, on the whole board and on ?axis=, beside the row's own n and fleet mean", async () => {
    for (const axis of SIX) {
      for (const search of ["", `?axis=${axis}`]) {
        const row = (await served(search)).axes.find((a) => a.axis === axis);
        expect(row, `${axis} ${search}`).toBeDefined();
        expect(row?.limit, `${axis} ${search}`).toBe(baselineLimit(axis));
        const f = BASELINE_SWEEP_20261125[axis];
        expect(row?.n, axis).toBe(f.n);
        expect(row?.fleet_mean, axis).toBe(Number(f.fleet));
        // The reason for the limit: the baseline's lower bound is at or above the fleet mean.
        expect(Number(f.lo), axis).toBeGreaterThanOrEqual(Number(f.fleet));
      }
    }
  });
});
