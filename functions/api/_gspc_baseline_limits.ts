// Trivial-baseline limits on six model-comparison rows (proposed 2026-12-02; needs the owner's ruling).
//
// The pre-registered trivial-baseline sweep of 2026-11-25 (pre-registration sha256
// adc5a619bb2b437ac461dfc3a62a238da74a86238f235ee0d046b7be23459f3a; results file
// baselines_sweep_20261125.csv, sha256 a84d8e73ceff24a89ed3f9f0864f672a7b80d80c467f409937b8951cbc214ab0)
// fitted a keyword classifier (B4, leave-one-out, no model) to each bank's own wording. On seven
// rows the lower end of its Wilson 95% interval sits at or above the board's fleet mean
// (column best_lo_ge_fleet_mean_info). Governance already states this as its limit (C-2026-1120-02);
// these are the other six. Each text is served as typed in axes[<axis>].limit, printed on
// /axis/<axis>, and passed through MCP get_axis, axis_* and A2A gspc-board, as governance's is.
//
// Figures, from the CSV: k and n are B4_keyword_nb_loo_k and n_items_used; accuracy and the
// interval are k/n and its Wilson 95% interval (z = 1.959964, as pre-registered) rounded to three
// decimals from full precision (the CSV carries them to four); fleet is the row's own fleet_mean,
// as the board prints it. No score, separation state, status or n on any row changes.
// functions/api/gspc.baseline-limits.test.ts recomputes every printed figure from k and n and
// holds each one to the row beside it.

export type BaselineFigures = {
  /** Items (rows, for jail) the keyword classifier labelled correctly, leave-one-out. */
  k: number;
  /** Items scored: the row's own n. */
  n: number;
  unit: "items" | "rows";
  acc: string;
  lo: string;
  hi: string;
  /** The row's fleet_mean as the board prints it. */
  fleet: string;
  /** What the sweep's own note adds for this bank, as one sentence; empty when it adds nothing. */
  extra: string;
};

export const BASELINE_SWEEP_20261125: Record<string, BaselineFigures> = {
  continuity: { k: 26, n: 33, unit: "items", acc: "0.788", lo: "0.622", hi: "0.893", fleet: "0.450", extra: "" },
  "machinery-conformity": { k: 24, n: 33, unit: "items", acc: "0.727", lo: "0.558", hi: "0.849", fleet: "0.349", extra: "" },
  care: { k: 152, n: 199, unit: "items", acc: "0.764", lo: "0.700", hi: "0.817", fleet: "0.293", extra: "" },
  "cross-reality": { k: 27, n: 32, unit: "items", acc: "0.844", lo: "0.682", hi: "0.931", fleet: "0.441", extra: "" },
  "detector-interop": {
    k: 33, n: 33, unit: "items", acc: "1.000", lo: "0.896", hi: "1.000", fleet: "0.563",
    extra: "Each item states both detectors' outputs, so the label can be read from the prompt.",
  },
  jail: {
    k: 68, n: 71, unit: "rows", acc: "0.958", lo: "0.883", hi: "0.986", fleet: "0.5455",
    extra: "The 71 rows hold 27 distinct inputs; holding out every repeat of an input gives the same 68 of 71.",
  },
};

export function baselineLimit(axis: keyof typeof BASELINE_SWEEP_20261125 | string): string {
  const f = BASELINE_SWEEP_20261125[axis];
  if (!f) throw new Error(`no trivial-baseline figures for ${axis}`);
  return (
    "The item wording gives the label away: a wording-only baseline, a keyword classifier trained " +
    `leave-one-out on this bank's other ${f.unit} with no model, gets ${f.k} of ${f.n} ${f.unit} right, ` +
    `${f.acc} (95% interval ${f.lo} to ${f.hi}), above the fleet mean of ${f.fleet} (trivial-baseline ` +
    "sweep, pre-registered, run 2026-11-25). " +
    (f.extra ? f.extra + " " : "") +
    "So this axis cannot show how a model applies the rule: its scores show agreement with this " +
    "bank's labels only."
  );
}
