import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import {
  GOVERNANCE_SHADOW,
  pleccativeShadowFromDiscordant,
  pleccativeShadowFromRows,
  type PairedItemRow,
} from "./_pleccative_shadow";
import { AXES_A } from "./_gspc_axes_a";

const rows = (spec: Array<[number, boolean | null, boolean | null]>): PairedItemRow[] =>
  spec.flatMap(([count, leaderCorrect, challengerCorrect]) =>
    Array.from({ length: count }, () => ({ leaderCorrect, challengerCorrect })));

describe("pleccative shadow channels (experimental, data-only)", () => {
  it("derives support/opposition/uncertainty from per-item paired rows", () => {
    const s = pleccativeShadowFromRows(rows([
      [3, true, false],   // support
      [2, false, true],   // opposition
      [4, true, true],    // concordant
      [1, false, false],  // concordant
      [2, null, true],    // unknown — never support, never a pass
      [1, false, null],   // unknown
    ]));
    expect(s).toEqual({
      experimental: true,
      support: 3,
      opposition: 2,
      uncertainty: 8,
      concordant: 5,
      unknown: 3,
      total: 13,
      net: 1,
      hydra: [-5, -6, 13],
    });
  });

  it("distinguishes no evidence from balanced conflict, where net cannot", () => {
    const none = pleccativeShadowFromRows(rows([[10, true, true]]));
    const conflict = pleccativeShadowFromRows(rows([[5, true, false], [5, false, true]]));
    expect(none.net).toBe(conflict.net);
    expect([none.support, none.opposition, none.uncertainty]).toEqual([0, 0, 10]);
    expect([conflict.support, conflict.opposition, conflict.uncertainty]).toEqual([5, 5, 0]);
  });

  it("governance worked values: (70, 59, 108), n=237, restating the TIE", () => {
    expect(GOVERNANCE_SHADOW.support).toBe(70);
    expect(GOVERNANCE_SHADOW.opposition).toBe(59);
    expect(GOVERNANCE_SHADOW.uncertainty).toBe(108);
    expect(GOVERNANCE_SHADOW.total).toBe(237);
    expect(GOVERNANCE_SHADOW.net).toBe(11);
    expect(GOVERNANCE_SHADOW.hydra).toEqual([-38, -49, 237]);
    // Same counts derived the other way, from synthetic rows with those margins.
    const fromRows = pleccativeShadowFromRows(rows([
      [70, true, false],
      [59, false, true],
      [108, true, true],
    ]));
    expect(fromRows).toEqual(GOVERNANCE_SHADOW);
  });

  it("refuses counts that do not fit inside n instead of inventing a remainder", () => {
    expect(() => pleccativeShadowFromDiscordant(70, 59, 100)).toThrow(/exceeds n/);
    expect(() => pleccativeShadowFromDiscordant(-1, 0, 10)).toThrow(/non-negative/);
  });

  it("canonical governance row is unchanged and carries no shadow field", () => {
    const gov = AXES_A.find((a) => a.axis === "governance");
    expect(gov).toBeDefined();
    expect(gov!.n).toBe(237);
    expect(gov!.accuracy).toBe(0.7);
    expect(gov!.separation).toBe("SEPARATED");
    expect(gov!.separation_p).toBe(0.0086);
    expect(gov!.separation_basis).toContain("70/59 discordant");
    expect(gov!.separation_basis).toContain("p=0.3787");
    expect(Object.keys(gov!)).not.toContain("pleccative_shadow");
    expect(JSON.stringify(gov)).not.toContain("pleccative");
  });

  it("serving path does not import the shadow module (canonical bytes unchanged)", () => {
    const gspc = readFileSync(join(__dirname, "gspc.ts"), "utf8");
    expect(gspc).not.toContain("pleccative");
    const board = readFileSync(join(__dirname, "../mcp/_board.ts"), "utf8");
    expect(board).not.toContain("pleccative");
  });
});
