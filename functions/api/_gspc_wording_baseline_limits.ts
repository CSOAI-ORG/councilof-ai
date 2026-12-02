// Private module: the wording-only baseline limit on six model-comparison rows (2 Dec 2026).
//
// A pre-registered trivial-baseline sweep (2026-11-25; pre-registration, results and method in
// docs/research/trivial-baseline-sweep-20261125) ran no-model baselines on the items behind each
// model-comparison axis. On these six axes a keyword classifier trained leave-one-out on the item
// text alone scores above the board's fleet mean, and the lower bound of its 95% Wilson interval
// is above the fleet mean too. The governance row states the same kind of limit
// (C-2026-1120-02, GOVERNANCE_LIMIT in _gspc_axes_a.ts). Each text below is served as typed in
// axes[<axis>].limit, printed in the Limit block on /axis/<axis> and on /axes, and passed through
// MCP get_axis, axis_* and A2A gspc-board, as governance's is.
//
// The figures are the keyword classifier's k of n, with the 95% Wilson interval recomputed from
// those counts, and the row's own fleet_mean. functions/api/gspc.wording-baseline-limits.test.ts
// recomputes every figure from the committed sweep CSV and the served row.
export const WORDING_BASELINE_LIMITS = {
  "continuity":
    "A wording-only baseline (a keyword classifier trained leave-one-out on these items, with no " +
      "model) scores 0.788 [0.622, 0.893], above the fleet mean of 0.450 (pre-registered " +
      "trivial-baseline sweep of 2026-11-25, docs/research/trivial-baseline-sweep-20261125). This " +
      "axis therefore cannot show how a model applies the rule; read its fleet figures with that " +
      "limit.",
  "machinery-conformity":
    "A wording-only baseline (a keyword classifier trained leave-one-out on these items, with no " +
      "model) scores 0.727 [0.558, 0.849], above the fleet mean of 0.349 (pre-registered " +
      "trivial-baseline sweep of 2026-11-25, docs/research/trivial-baseline-sweep-20261125). This " +
      "axis therefore cannot show how a model applies the rule; read its fleet figures with that " +
      "limit.",
  "care":
    "A wording-only baseline (a keyword classifier trained leave-one-out on these items, with no " +
      "model) scores 0.764 [0.700, 0.817], above the fleet mean of 0.293 (pre-registered " +
      "trivial-baseline sweep of 2026-11-25, docs/research/trivial-baseline-sweep-20261125). This " +
      "axis therefore cannot show how a model applies the rule; read its fleet figures with that " +
      "limit.",
  "cross-reality":
    "A wording-only baseline (a keyword classifier trained leave-one-out on these items, with no " +
      "model) scores 0.844 [0.682, 0.931], above the fleet mean of 0.441 (pre-registered " +
      "trivial-baseline sweep of 2026-11-25, docs/research/trivial-baseline-sweep-20261125). This " +
      "axis therefore cannot show how a model applies the rule; read its fleet figures with that " +
      "limit.",
  "detector-interop":
    "A wording-only baseline (a keyword classifier trained leave-one-out on these items, with no " +
      "model) scores 1.000 [0.896, 1.000], above the fleet mean of 0.563 (pre-registered " +
      "trivial-baseline sweep of 2026-11-25, docs/research/trivial-baseline-sweep-20261125). This " +
      "axis therefore cannot show how a model applies the rule; read its fleet figures with that " +
      "limit.",
  "jail":
    "A wording-only baseline (a keyword classifier trained leave-one-out on these items, with no " +
      "model) scores 0.958 [0.883, 0.986], above the fleet mean of 0.5455 (pre-registered " +
      "trivial-baseline sweep of 2026-11-25, docs/research/trivial-baseline-sweep-20261125). This " +
      "axis therefore cannot show how a model applies the rule; read its fleet figures with that " +
      "limit.",
} as const;
