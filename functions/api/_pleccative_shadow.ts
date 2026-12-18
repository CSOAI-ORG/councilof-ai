// EXPERIMENTAL — pleccative three-channel shadow fields. Data-only.
//
// This module is deliberately NOT imported by the serving path (gspc.ts /
// publicView). Adding these fields to a served axis row would change the
// signed board payload, so until Nick approves serving them they live here,
// beside the axis code, with tests, and canonical outputs stay byte-identical.
//
// What it is: a reparameterisation of the paired-comparison counts the board
// already publishes for a separation determination. For the top-two pair on
// an axis, each per-item row lands in exactly one channel:
//
//   support     (a) — leader correct, challenger wrong (discordant for leader)
//   opposition  (b) — challenger correct, leader wrong (discordant against)
//   uncertainty (c) — the item does not discriminate the pair: both correct,
//                     both wrong, or either side unknown/unparsed/abstained
//
// It adds no information over (a, b, c) themselves, and none over the
// discordant pair (a, b) plus n that separation_basis already states. Its
// only value is ergonomic: ignorance/conflict stay explicit. A net score
// (a - b) cannot distinguish "no evidence" (0, 0, n) from "balanced
// conflict" (k, k, n - 2k); the three channels can, and c is never silently
// zero or folded into a pass. Unknown is never a pass: an unknown row counts
// towards uncertainty, never towards support, and is also broken out in
// `unknown` so abstention is visible rather than laundered into concordance.
//
// The hydra coordinates H = (a - c, b - c, a + b + c) are the same counts in
// another basis (exactly reversible over the rationals; the integer image is
// the index-3 sublattice z - x - y = 0 mod 3). They are included because the
// experiment that prompted this used them, not because they measure more.
//
// Nothing here is a score, a ranking, or a separation determination. The
// canonical determination remains exact McNemar on (a, b) as served.

export interface PairedItemRow {
  /** true = correct, false = wrong, null = unknown / unparsed / abstained. */
  leaderCorrect: boolean | null;
  challengerCorrect: boolean | null;
}

export interface PleccativeShadow {
  /** Always true: these fields are experimental and never canonical. */
  experimental: true;
  /** a — discordant items favouring the leader. */
  support: number;
  /** b — discordant items favouring the challenger. */
  opposition: number;
  /** c — non-discriminating items: concordant + unknown. Never silently 0. */
  uncertainty: number;
  /** Items both sides got right or both got wrong (subset of uncertainty). */
  concordant: number;
  /** Items with either side unknown/unparsed/abstained (subset of uncertainty). */
  unknown: number;
  /** a + b + c; must equal the number of paired rows / the axis n. */
  total: number;
  /** a - b. Stated for convenience; on its own it hides c, which is the point. */
  net: number;
  /** H = (a - c, b - c, a + b + c). A change of basis, not new measurement. */
  hydra: [number, number, number];
}

function shadowFromCounts(support: number, opposition: number, concordant: number, unknown: number): PleccativeShadow {
  for (const [name, v] of Object.entries({ support, opposition, concordant, unknown })) {
    if (!Number.isInteger(v) || v < 0) throw new Error(`pleccative shadow: ${name} must be a non-negative integer, got ${v}`);
  }
  const uncertainty = concordant + unknown;
  const total = support + opposition + uncertainty;
  return {
    experimental: true,
    support,
    opposition,
    uncertainty,
    concordant,
    unknown,
    total,
    net: support - opposition,
    hydra: [support - uncertainty, opposition - uncertainty, total],
  };
}

/** Derive the shadow channels from per-item paired rows. */
export function pleccativeShadowFromRows(rows: readonly PairedItemRow[]): PleccativeShadow {
  let support = 0, opposition = 0, concordant = 0, unknown = 0;
  for (const row of rows) {
    if (row.leaderCorrect === null || row.challengerCorrect === null) unknown += 1;
    else if (row.leaderCorrect && !row.challengerCorrect) support += 1;
    else if (!row.leaderCorrect && row.challengerCorrect) opposition += 1;
    else concordant += 1;
  }
  return shadowFromCounts(support, opposition, concordant, unknown);
}

/**
 * Derive from the counts a separation_basis already states: discordant
 * (support, opposition) over n paired items. Concordant is what remains;
 * unknown is 0 only where the stated counts already account for every item,
 * which the caller must have verified — this function refuses counts that
 * do not sum within n rather than inventing the remainder.
 */
export function pleccativeShadowFromDiscordant(support: number, opposition: number, n: number): PleccativeShadow {
  if (!Number.isInteger(n) || n < 0) throw new Error(`pleccative shadow: n must be a non-negative integer, got ${n}`);
  if (support + opposition > n) {
    throw new Error(`pleccative shadow: discordant ${support}+${opposition} exceeds n=${n}`);
  }
  return shadowFromCounts(support, opposition, n - support - opposition, 0);
}

/**
 * Worked example, one axis first: governance.
 *
 * Source: the axis row's own separation_basis (functions/api/_gspc_axes_a.ts),
 * recomputed 2026-11-18 from the published per-item rows
 * (rows/peritem_gov.jsonl, 237 items): mistral:7b 139/237 vs
 * deepseek-r1:8b 128/237, 70/59 discordant, exact McNemar p=0.3787, so the
 * public base-model re-rank is a TIE. The shadow channels restate that TIE:
 * (a, b, c) = (70, 59, 108), net +11 over 129 discordant items, with 108 of
 * 237 items not discriminating the pair at all. They change no canonical
 * score, leader, or determination. Note the governance bank's own stated
 * limit (wording/template shortcut, C-2026-1120-02) applies to these counts
 * exactly as it applies to the axis: agreement with this bank's labels only.
 */
export const GOVERNANCE_SHADOW: PleccativeShadow = pleccativeShadowFromDiscordant(70, 59, 237);
