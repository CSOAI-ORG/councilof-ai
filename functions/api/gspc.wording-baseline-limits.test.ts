/**
 * The wording-only baseline limit on seven model-comparison rows (2 Dec 2026).
 *
 * A pre-registered trivial-baseline sweep (docs/research/trivial-baseline-sweep-20261125) found
 * that a keyword classifier trained leave-one-out on the item text alone, with no model, scores
 * above the board's fleet mean on seven axes, and so does the lower bound of its 95% Wilson
 * interval. Governance already stated that limit (C-2026-1120-02, held by
 * gspc.governance-limit.test.ts). The owner approved the same limit on the other six on
 * 2026-12-02. These cases hold every one of the seven to a stated wording-only baseline limit, and
 * hold each new text to its source: every figure is recomputed here from the committed sweep CSV
 * (the 95% Wilson interval from k of n) and the served row's own fleet_mean, so a figure that drifts
 * from either goes red.
 */
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { AXES_A } from "./_gspc_axes_a";
import { AXES_B } from "./_gspc_axes_b";
import { WORDING_BASELINE_LIMITS } from "./_gspc_wording_baseline_limits";
import { onRequestGet } from "./gspc";

const SWEEP_DIR = "docs/research/trivial-baseline-sweep-20261125";
const SWEEP_CSV_SHA256 = "a84d8e73ceff24a89ed3f9f0864f672a7b80d80c467f409937b8951cbc214ab0";
const PREREG_SHA256 = "adc5a619bb2b437ac461dfc3a62a238da74a86238f235ee0d046b7be23459f3a";
const CITE = `pre-registered trivial-baseline sweep of 2026-11-25, ${SWEEP_DIR}`;
const WORDING = /\bwording-only baseline\b/i;

/** Board order. Governance's text predates the sweep and is held by its own test. */
const SEVEN = ["governance", "continuity", "machinery-conformity", "care", "cross-reality", "detector-interop", "jail"] as const;
const SIX = SEVEN.slice(1) as readonly (keyof typeof WORDING_BASELINE_LIMITS)[];

type Row = { axis: string; kind?: string; n?: number; fleet_mean?: number; limit?: unknown };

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

/** RFC 4180: quoted fields may hold commas, quotes ("") and newlines. */
function parseCsv(text: string): Record<string, string>[] {
  const out: string[][] = [];
  let row: string[] = [];
  let field = "";
  let quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') { field += '"'; i++; }
      else if (c === '"') quoted = false;
      else field += c;
    } else if (c === '"') quoted = true;
    else if (c === ",") { row.push(field); field = ""; }
    else if (c === "\n" || c === "\r") {
      if (c === "\r" && text[i + 1] === "\n") i++;
      row.push(field); field = "";
      if (row.some((f) => f !== "")) out.push(row);
      row = [];
    } else field += c;
  }
  if (field !== "" || row.length) { row.push(field); out.push(row); }
  const head = out[0] ?? [];
  return out.slice(1).map((r) => Object.fromEntries(head.map((h, j) => [h, r[j] ?? ""])));
}

const Z95 = 1.959963984540054;
function wilson(k: number, n: number): [number, number] {
  const p = k / n;
  const d = 1 + (Z95 * Z95) / n;
  const c = p + (Z95 * Z95) / (2 * n);
  const h = Z95 * Math.sqrt((p * (1 - p)) / n + (Z95 * Z95) / (4 * n * n));
  return [(c - h) / d, (c + h) / d];
}
/** The fleet mean as the row serves it, never shorter than three decimals (0.45 -> 0.450, 0.5455 stays). */
const fleet = (x: number) => ((String(x).split(".")[1] ?? "").length >= 3 ? String(x) : x.toFixed(3));

const csvBytes = readFileSync(`${SWEEP_DIR}/sweep.csv`);
const sweep = new Map(parseCsv(csvBytes.toString("utf8")).map((r) => [r.axis, r]));

function expected(axis: string, fleetMean: number): { text: string; acc: number; lo: number; n: number } {
  const r = sweep.get(axis);
  expect(r, `${axis} is a row of the sweep`).toBeDefined();
  const k = Number(r!.B4_keyword_nb_loo_k);
  const n = Number(r!.n_items_used);
  const [lo, hi] = wilson(k, n);
  const text =
    "A wording-only baseline (a keyword classifier trained leave-one-out on these items, with no model) " +
    `scores ${(k / n).toFixed(3)} [${lo.toFixed(3)}, ${hi.toFixed(3)}], above the fleet mean of ${fleet(fleetMean)} (${CITE}). ` +
    "This axis therefore cannot show how a model applies the rule; read its fleet figures with that limit.";
  return { text, acc: k / n, lo, n };
}

describe("the wording-only baseline limit on seven model-comparison rows", () => {
  it("the cited source is committed byte for byte: the sweep CSV and its pre-registration hash to the pinned digests, and the README names both", () => {
    expect(createHash("sha256").update(csvBytes).digest("hex")).toBe(SWEEP_CSV_SHA256);
    expect(createHash("sha256").update(readFileSync(`${SWEEP_DIR}/prereg.md`)).digest("hex")).toBe(PREREG_SHA256);
    const readme = readFileSync(`${SWEEP_DIR}/README.md`, "utf8");
    expect(readme).toContain(SWEEP_CSV_SHA256);
    expect(readme).toContain(PREREG_SHA256);
  });

  it("each of the seven rows serves a limit naming a wording-only baseline, on the whole board and on ?axis=", async () => {
    for (const search of ["", ...SEVEN.map((a) => `?axis=${a}`)]) {
      const { axes } = await served(search);
      for (const axis of SEVEN) {
        if (search && search !== `?axis=${axis}`) continue;
        const row = axes.find((a) => a.axis === axis);
        expect(row, `${axis} ${search || "whole board"}`).toBeDefined();
        expect(row?.kind, axis).toBe("model-comparison");
        expect(typeof row?.limit, `${axis} ${search || "whole board"}`).toBe("string");
        expect(String(row?.limit), axis).toMatch(WORDING);
      }
    }
  });

  it("each of the six new texts is recomputed from the sweep CSV and the served fleet_mean, and its baseline clears the fleet mean at the Wilson lower bound", async () => {
    const { axes } = await served();
    const source = [...AXES_A, ...AXES_B];
    for (const axis of SIX) {
      const row = axes.find((a) => a.axis === axis)!;
      expect(typeof row.fleet_mean, axis).toBe("number");
      // The sweep read the board's fleet mean; it must still be the one served.
      expect(Number(sweep.get(axis)?.board_fleet_mean), axis).toBeCloseTo(row.fleet_mean!, 4);
      const e = expected(axis, row.fleet_mean!);
      expect(e.n, `${axis}: the sweep scored the board's n`).toBe(row.n);
      expect(e.acc, axis).toBeGreaterThan(row.fleet_mean!);
      expect(e.lo, axis).toBeGreaterThan(row.fleet_mean!);
      expect(WORDING_BASELINE_LIMITS[axis], axis).toBe(e.text);
      expect(source.find((a) => a.axis === axis)?.limit, axis).toBe(e.text);
      expect(row.limit, axis).toBe(e.text);
    }
  });

  it("governance keeps its own wording-only limit (C-2026-1120-02), and no row outside the seven claims one", async () => {
    const { axes } = await served();
    const gov = axes.find((a) => a.axis === "governance");
    expect(String(gov?.limit)).toContain("C-2026-1120-02");
    const claiming = axes.filter((a) => typeof a.limit === "string" && WORDING.test(a.limit)).map((a) => a.axis);
    expect(claiming).toEqual([...SEVEN]);
  });

  it("the committed /axis/<axis> page prints each new limit in its Limit block, and /axes prints it on the row", () => {
    const index = readFileSync("public/axes.html", "utf8");
    for (const axis of SIX) {
      const text = WORDING_BASELINE_LIMITS[axis];
      const page = readFileSync(`public/axis/${axis}.html`, "utf8");
      expect(page, axis).toContain(`\n  <h2>Limit</h2>\n  <div class="note" data-limit="${axis}">${text}</div>`);
      expect(index, axis).toMatch(new RegExp(`<tr data-limit="${axis}"><td colspan="\\d" class="note">Held: `));
      expect(index, axis).toContain(`${text}</td></tr>`);
    }
  });
});
