// functions/api/gspc.ts — living board. Slot counts are derived from the payload, never typed.
// Restored from signed board / pre-PR#425 blob b4b3ab1788ec044156da0d4962189fe5f4dd975f.
// Scores are verbatim — nothing invented. Split into private modules for deploy only.

import { frozenComparisonReceipt, type AssetBinding } from "../_lib/frozenComparisonReceipt";
import { observed_at as regulatoryCaptureAt } from "../../public/mechanism/frozen-live-comparison.json";
import { mapBindingsFor } from "../_lib/provisionBinding";
import type { AxisScore } from "./_gspc_types";
import { axisCountLine } from "./_boardCounts";
import { METHODOLOGY_LIVE_URL, zenodoDoiStatus } from "../_lib/zenodoStatus";
import { MEASURED_ON } from "./_gspc_types";
import { AXES_A } from "./_gspc_axes_a";
import { AXES_B } from "./_gspc_axes_b";
import { AXES_FIN } from "./_gspc_axes_fin";
import { AXES_C } from "./_gspc_axes_c";
import { AXES_D } from "./_gspc_axes_d";
import { MEASURED_IN_LANE } from "./_gspc_lane";
import { buildCite, citeUrl, sha256Hex } from "./_gspc_cite";
import { FINANCIAL_FACTS_AS_OF, financialFamilyBlock } from "./_gspc_fin_as_of";
import { ROWS_SEPARATION } from "./_gspc_rows_separation";
import { RULE_V2 } from "./_gspc_rows_rule_v2";
import { MDE_STATES, UNDERPOWERED_STATE, applyUnderpowered, measuredOnModel, withPower } from "./_gspc_power";
import { withMeasurementTime } from "./_gspc_measurement_time";
import { headFromGet } from "./_head";
import dailyReportHolds from "../../scripts/daily-report/holds.json";

// 22-axis canon (ADR-001): 14 GSPC behavioural axes + 8 financial/domain axes.
// Swept into the payload 2026-08-26. Before this, the 8 financial axes were ruled
// in but absent from the data, so the board reported 14 — the un-swept state.
// method_status (Measure ruling 2026-10-16): each live axis either meets the rule
// (frozen sha-pinned bank or method, n_valid >= 30) or names its exact gap. Fact-axis gaps read n off
// the row, never typed. Remediation is queued in bank-next-version. The measured count is unchanged.
// This ruling was cited as AXES-33-SPEC.md. That document was never committed to any branch, so
// the citation pointed at nothing a reader could open. The rule it states is enforced at
// pull-request time by scripts/board-production-anchor.mjs, which refuses a promotion without a
// frozen sha-pinned bank, method_status "meets-rule" and n >= 30.
const LEGACY_GAP: Record<string, string> = {
  jail: "27 distinct prompts, n<30",
  swarm: "bank sha points to retired bank",
  "effect-binding": "no method sha published",
};
const withMethodStatus = (a: AxisScore): AxisScore => {
  if (a.status !== "MEASURED") return a;
  if (LEGACY_GAP[a.axis]) return { ...a, method_status: `legacy: ${LEGACY_GAP[a.axis]}` };
  if (a.family === "financial") return { ...a, method_status: `legacy: n ${a.n}` };
  return { ...a, method_status: "meets-rule" };
};
const AXES: AxisScore[] = [...AXES_A, ...AXES_B, ...AXES_C, ...AXES_FIN, ...AXES_D].map(withMethodStatus);

const round = (x: number, p = 4) => Math.round(x * 10 ** p) / 10 ** p;

// ── neutral-body rule: our own models never lead the PUBLIC board ─────────────
// CSOAI measures; it must not self-preference. Eight of the fourteen model-comparison
// axes had our own tuned "council-*-v3-light (council specialist)" fine-tunes as the
// point-leader. A measurement body cannot publish its own model as the winner over the
// vendors it measures, so those models are pulled off the PUBLIC leaderboard here.
//
// This is a SERVING-LAYER exclusion, not a deletion: the axis modules and the signed
// measurement cards are untouched (the measurement happened and stays on the record —
// see /api/cards and /signed/). We simply do not name our own model as the public leader.
const isOwnCouncilModel = (name?: string | null): boolean =>
  typeof name === "string" && (/^council\b/i.test(name.trim()) || /\(council specialist\)/i.test(name));

const isOwnModelIdentifier = (value: string): boolean => {
  const s = value.trim();
  if (/^council-os$/i.test(s) || /^councilof\./i.test(s) || /^council of ai$/i.test(s)) return false;
  return (
    /^council-(?!os(?:$|[-_]))[A-Za-z0-9_.:+-]+(?:\s+\(council specialist\))?$/i.test(s) ||
    /^[A-Za-z0-9_.:+-]+\s+\(council specialist\)$/i.test(s)
  );
};

export const collectOwnModelIdentifiers = (value: unknown, found = new Set<string>()): Set<string> => {
  if (Array.isArray(value)) {
    for (const item of value) collectOwnModelIdentifiers(item, found);
  } else if (value && typeof value === "object") {
    for (const [key, item] of Object.entries(value)) {
      if (isOwnModelIdentifier(key)) found.add(key);
      collectOwnModelIdentifiers(item, found);
    }
  } else if (typeof value === "string" && isOwnModelIdentifier(value)) {
    found.add(value);
  }
  return found;
};

export const redactOwnModelIdentifiers = (value: unknown, identifiers: Set<string>): unknown => {
  const ordered = [...identifiers].sort((a, b) => a.localeCompare(b));
  const aliases = new Map(ordered.map((identifier, i) => [identifier, `CSOAI-owned specialist ${i + 1}`]));
  const replacementOrder = [...aliases.entries()].sort(([a], [b]) => b.length - a.length || a.localeCompare(b));
  const replace = (text: string): string => {
    let result = text;
    for (const [identifier, alias] of replacementOrder) {
      result = result.replace(new RegExp(identifier.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "gi"), alias);
    }
    return result;
  };
  const visit = (item: unknown): unknown => {
    if (Array.isArray(item)) return item.map(visit);
    if (item && typeof item === "object") {
      return Object.fromEntries(Object.entries(item).map(([key, child]) => [aliases.get(key) ?? replace(key), visit(child)]));
    }
    return typeof item === "string" ? replace(item) : item;
  };
  return visit(value);
};

// Remove our own model from an axis's PUBLIC leader slot. Only touches model-comparison
// axes our own model led; every external-led axis (and every fact axis) passes through
// unchanged. The leader-specific numbers (the leader's accuracy, its Wilson interval, its
// macro_f1 / unparsed_rate, and the council-vs-base separation determination) described OUR
// model, so with it excluded they cannot stand as a public ranking. The external runner-up's
// per-axis numbers are NOT carried in this payload (they lived on the measurement pod), so
// they are dropped rather than reattributed — never fabricated. The axis stays MEASURED:
// external models answered the same frozen bank (fleet_mean is over the whole fleet), so the
// measurement is real; it simply carries no public leader until an external-only re-rank is
// published. Fleet-level aggregates (fleet_mean, mean_harm, cvar05_harm) are NOT a
// self-preference claim and are kept.
type PublicAxis = AxisScore & {
  excluded_leader?: string;
  public_leader_state?: string;
  excluded_note?: string;
  historical_measurement_record?: {
    state: "SUPERSEDED_FOR_PUBLIC_RANKING";
    scope: "ORIGINAL_RUN_INCLUDED_EXCLUDED_OWN_MODEL" | "ORIGINAL_RUN_NAMED_UNCARDED_LEADER";
    note?: string;
    does_not_assert_current_public_fields: true;
  };
};
const excludeOwnLeader = (a: AxisScore): PublicAxis => {
  if (a.kind !== "model-comparison" || !isOwnCouncilModel(a.leader)) return a;
  // separation_basis is NOT leader-specific and is kept on every axis that types it: it states
  // the rows recompute (or the reason no public determination is published) that the separation
  // field rests on, so the served axis keeps its basis even when the leader's own numbers are
  // dropped here. The leader's accuracy/interval/p/note still describe the excluded model and go.
  // `limit` is deliberately absent from this destructure and from the two in dropUncardedLeader
  // and applyRowsSeparation: a row's stated limit says what its score does not show, which no
  // leader change alters, so every public view serves it as typed (axes[].limit, C-2026-1120-02).
  const {
    accuracy: _acc,
    accuracy_is: _accIs,
    interval: _int,
    macro_f1: _mf1,
    unparsed_rate: _upr,
    separation_p: _sp,
    leader: _ld,
    note: _note,
    ...rest
  } = a;
  return {
    ...rest,
    // Keep the excluded leader absent from the public representation (RECON-2026-0920-01).
    // No separation determination stands on the public board once the tested leader is
    // removed. UNTESTED (not SEPARATED/TIE) keeps this axis out of the separated/tie/mean
    // tallies below, which is the honest count of what the public board can still assert.
    separation: "UNTESTED",
    public_leader_state: "EXCLUDED_OWN_MODEL",
    // The primary note is neutral — the original note narrated our own model leading, which
    // is exactly the self-preference being removed, so it must not be the public sentence.
    note:
      "No public leader: our own council specialist held the point lead and a neutral measurement " +
      "body does not rank its own models against the vendors it measures. The axis is measured — " +
      "external models answered the same frozen bank (see fleet_mean) — but the external re-ranking " +
      "is not carried here, so no external leader or accuracy is asserted rather than invented.",
    excluded_note:
      "Our own council specialist held the point lead on this axis. A neutral measurement body " +
      "does not rank its own models against the vendors it measures, so no leader is shown here. " +
      "The measurement is real and the signed card still exists; the external re-ranking requires a " +
      "per-model recompute not carried in this payload, so no external leader or accuracy is invented.",
    // Preserve the original run narrative, but never under an unqualified
    // `measurement_note`: that made historical "SEPARATED" language contradict
    // the current public separation=UNTESTED field. The explicit superseded state
    // keeps the evidence while failing closed for machine consumers.
    historical_measurement_record: {
      state: "SUPERSEDED_FOR_PUBLIC_RANKING",
      scope: "ORIGINAL_RUN_INCLUDED_EXCLUDED_OWN_MODEL",
      ...(a.note ? { note: a.note } : {}),
      does_not_assert_current_public_fields: true,
    },
  };
};

// ── carded-leader rule: never name a PUBLIC leader we cannot back with a signed card ─────────
// The board's core promise is that every measured cell links to the Ed25519 card behind it —
// a skeptic can fetch the per-model card and recompute the ranking (see /api/cards and
// /signed/card_index.json). Three model-comparison axes named an EXTERNAL base model as the
// point-leader (with an implied accuracy) but carry ZERO signed per-model cards in the public
// card index, so that promise is broken on them: the ranking cannot be recomputed or linked to
// a card. On any such axis we DROP the public leader rather than assert a number nothing backs.
//
// Carded-vs-uncarded is DERIVED from the published card index (/signed/card_index.json — 335
// signed cards over 16 card-axis keys as of 2026-09-01). The card-axis keys are NOT the board
// axis ids: the crosswalk is genuinely irregular (six prefixed, one direct, two suffixed), so
// it is written out explicitly here rather than guessed by string munging that would silently
// mis-map an axis. Each entry below resolved to >=1 signed:true card in that index:
//
//   board axis id   ->  signed card-index axis key (count)
//   governance      ->  gspc-governance        (21)
//   safety          ->  gspc-safety            (21)   [axis CARDED; its leader gemma3:12b has no per-model card of its own — see leader_card_state]
//   provenance      ->  gspc-provenance        (21)
//   continuity      ->  gspc-continuity        (21)
//   conformance     ->  gspc-conformance       (21)
//   openness        ->  gspc-openness          (21)
//   care            ->  care                   (23)
//   swarm           ->  swarm-candidates       (7)    [external leader qwen2.5:7b — CARDED]
//   jail            ->  jail-escape-detection  (8)    [external leader qwen2.5:0.5b — CARDED]
//
// The five model-comparison axes with NO card-index key are machinery-conformity, cross-reality,
// detector-interop, art5-safeguard and affect. art5-safeguard and affect are own-council-led and
// already have their leader removed by excludeOwnLeader above, so in practice this rule drops the
// public leader on exactly the three confirmed uncarded EXTERNAL-leader axes: machinery-conformity,
// cross-reality, detector-interop. It is written as a positive ALLOW-LIST (keep a leader only if
// the axis is carded) so a future axis that ships an uncarded external leader is dropped by
// default — the honest failure direction. This mirrors the own-model leader-drop above and, like
// it, is a SERVING-LAYER change only: the axis modules and signed cards are untouched.
export const CARDED_MODEL_AXES = new Set<string>([
  "governance", "safety", "provenance", "continuity", "conformance",
  "openness", "care", "swarm", "jail",
]);
const axisHasSignedCard = (axisId: string): boolean => CARDED_MODEL_AXES.has(axisId);

// Drop the PUBLIC leader from a model-comparison axis whose named leader is NOT backed by a
// signed card. Runs AFTER excludeOwnLeader, so it only ever sees axes that still name a leader
// (our own-model leaders were already removed). The leader-specific numbers (accuracy, its
// Wilson interval, macro_f1 / unparsed_rate, and the separation determination) all describe the
// unbacked leader, so with it removed they cannot stand as a public ranking and are dropped
// rather than reattributed — never fabricated. The axis stays MEASURED: external models answered
// the same frozen bank, so fleet_mean is a real aggregate and is kept, and measured_axes is
// unchanged. Only the unverifiable per-model leader claim is removed.
const dropUncardedLeader = (a: PublicAxis): PublicAxis => {
  if (a.kind !== "model-comparison" || typeof a.leader !== "string" || axisHasSignedCard(a.axis)) return a;
  const {
    accuracy: _acc,
    accuracy_is: _accIs,
    interval: _int,
    macro_f1: _mf1,
    unparsed_rate: _upr,
    separation_p: _sp,
    leader: _ld,
    note: _note,
    ...rest
  } = a;
  return {
    ...rest,
    // leader key OMITTED, never undefined — see excludeOwnLeader (RECON-2026-0920-01).
    // No separation determination stands once the tested leader is removed — UNTESTED keeps this
    // axis out of the separated/tie tallies, the honest count of what the public board can assert.
    separation: "UNTESTED",
    excluded_leader: a.leader,
    public_leader_state: "NO_SIGNED_CARD",
    note:
      "No public leader: this axis is measured as a fleet aggregate against the frozen bank " +
      "(see fleet_mean), but no signed per-model card is carried in this payload, so no leader " +
      "or accuracy is asserted rather than invented — see /api/cards. The axis stays MEASURED " +
      "(external models answered the same frozen bank); only the unverifiable per-model leader " +
      "claim is removed, because the board's promise is that every named leader links to the " +
      "Ed25519 card behind it and here no such card exists.",
    excluded_note:
      "This axis named an external base model as the point-leader but carries ZERO signed " +
      "per-model cards in the public card index (/signed/card_index.json), so a skeptic could " +
      "not recompute the ranking or link it to the signed card behind it. A named leader with no " +
      "card breaks the board's core promise, so the leader is dropped here. The measurement is " +
      "real and the fleet aggregate (fleet_mean) is kept; only the leader claim is removed.",
    historical_measurement_record: {
      state: "SUPERSEDED_FOR_PUBLIC_RANKING",
      scope: "ORIGINAL_RUN_NAMED_UNCARDED_LEADER",
      ...(a.note ? { note: a.note } : {}),
      does_not_assert_current_public_fields: true,
    },
  };
};

// ── separation from the PUBLISHED per-item rows (2026-09-27) ─────────────────────────────────
// Until 27 Sep 2026 the 15,580 per-item rows behind the board-v2 axes were unpublished (the signed
// 2026-08-13 freeze manifests say peritem_sha256: null), and the board's rule treats unpublished
// rows as grounds for no determination — so every own-model-led axis sat at UNTESTED with the
// note "the external re-ranking is not carried here". The rows are now public, byte-identical,
// at csoai/gspc-peritem-rows-2026-08-12, and bound here by hash (ROWS_SEPARATION.peritem_sha256).
//
// ROWS_SEPARATION is GENERATED by scripts/gspc_separation_from_rows.py from those published rows
// with the fixed 2026-08-13 rule (exact McNemar, leader vs best base, p<0.05 = SEPARATED, else TIE)
// after removing our own models from the fleet. Nothing below types a result: the leader, its k/n,
// its Wilson interval, the next best, p and the determination are all read from that module.
//
// Where a determination is published: only on an axis that carries signed cards (the same
// CARDED_MODEL_AXES rule as above — the producer derives it from the card index and a test holds
// the two equal) and whose rows are the bank the board row serves. Elsewhere the axis stays
// UNTESTED and says why (separation_untested_reason). An axis whose determination comes from
// another source (jail) is never touched, and an existing determination is never downgraded.
//
// A leader shown here is backed by the published rows, not necessarily by a signed per-model card
// of THIS run — the producer checks the card index and says which (leader_card_state). Where no
// card backs it the axis carries the visible note "leader shown from per-item rows; no signed
// per-model card yet". No card is fabricated.
interface RowsSide {
  model: string;
  k: number;
  n: number;
  accuracy: number;
  interval: readonly number[];
}
interface RowsAxisEntry {
  file: string;
  sha256: string;
  rows: number;
  distinct_items: number;
  determination: "SEPARATED" | "TIE" | "UNTESTED";
  untested_reason_code?: string;
  untested_reason?: string;
  card_keys?: readonly string[];
  leader_card?: { state: string; note: string; card?: string; card_url?: string; card_accuracy?: number };
  test: {
    leader: RowsSide;
    runner_up: RowsSide;
    paired_items: number;
    b10: number;
    c01: number;
    mcnemar_p: number | null;
    ci_disjoint: boolean;
    verdict: string;
  };
  control: { nperm: number; seed: number; shuffle_reselect_separated_rate: number | null; shuffle_fixed_pair_separated_rate: number | null };
  sentence?: string;
}
export const ROWS_AXES = ROWS_SEPARATION.axes as unknown as Record<string, RowsAxisEntry>;
const ROWS_SOURCE = `${ROWS_SEPARATION.dataset_url} (revision ${ROWS_SEPARATION.dataset_revision})`;

type RowsAxis = PublicAxis & {
  separation_method?: string;
  separation_evidence?: Record<string, unknown>;
  separation_sentence?: string;
  separation_untested_reason?: string;
  separation_untested_reason_code?: string;
  separation_n_note?: string;
  peritem_file_sha256?: string;
  leader_source?: string;
  leader_card_state?: string;
  leader_card_note?: string;
  leader_card?: string;
  leader_card_url?: string;
  own_model_exclusion_note?: string;
};

// Separation rule v2 (owner ruling 2026-12-02; scripts/gspc_separation_rule_v2.py, generated module
// _gspc_rows_rule_v2.ts). It is the board's definition of "separated a leader": leader and runner-up
// chosen on a dev split, a held-out exact McNemar test passing Holm across axes, and a margin of more
// than 0.05 over the best no-model baseline. No model-comparison row may read SEPARATED unless rule v2
// says so; a row that would is shown as TIE (v2 tested) or UNTESTED (no v2 test) and says why.
type RuleV2Axis = { verdict: string; separated?: boolean; reason?: string };
export const RULE_V2_AXES = RULE_V2.axes as unknown as Record<string, RuleV2Axis>;
export const applyRuleV2 = <T extends { axis: string; kind?: string; separation?: string }>(a: T): T => {
  if (a.kind !== "model-comparison" || a.separation !== "SEPARATED") return a;
  const v = RULE_V2_AXES[a.axis];
  if (v && v.separated === true) return a;
  return {
    ...a,
    separation: v && v.verdict !== "UNTESTED" ? "TIE" : "UNTESTED",
    separation_rule_v2_note:
      `Separation rule v2 (adopted ${RULE_V2.adopted}) does not support a separated leader on this axis: ` +
      (v ? (v.reason ?? v.verdict) : "no rule v2 test exists for this axis") + ".",
  } as T;
};

const applyRowsSeparation = (a: PublicAxis): RowsAxis => {
  if (a.kind !== "model-comparison") return a;
  const r = ROWS_AXES[a.axis];
  if (!r) return a;
  if (r.determination === "UNTESTED") {
    // Never downgrade a determination published from another source; only explain an UNTESTED.
    if (a.separation !== "UNTESTED") return a;
    return {
      ...a,
      ...(r.untested_reason ? { separation_untested_reason: r.untested_reason } : {}),
      ...(r.untested_reason_code ? { separation_untested_reason_code: r.untested_reason_code } : {}),
      peritem_file_sha256: r.sha256,
    };
  }
  const t = r.test;
  const {
    accuracy: _acc,
    accuracy_is: _accIs,
    interval: _int,
    macro_f1,
    unparsed_rate,
    separation_p: _sp,
    leader: _ld,
    note: _note,
    public_leader_state: _pls,
    excluded_note: _en,
    ...rest
  } = a;
  // macro_f1 / unparsed_rate describe the leader that was typed; keep them only when the rows
  // name the same model (safety), never reattribute them to a different one.
  const sameLeader = typeof a.leader === "string" && a.leader.split(" ")[0] === t.leader.model;
  const ownExcluded = typeof a.excluded_leader === "string" && isOwnCouncilModel(a.excluded_leader);
  const card = r.leader_card;
  const cardNote = card?.note ?? "leader shown from per-item rows; no signed per-model card yet";
  const nNote =
    t.leader.n !== a.n
      ? `The test counts ${t.leader.n} rows per model over ${t.paired_items} distinct paired items; the ` +
        `board's n (${a.n}) counts unique scored texts. The rows are published as frozen, duplicates included.`
      : undefined;
  return {
    ...rest,
    leader: `${t.leader.model} (base model)`,
    accuracy: t.leader.accuracy,
    interval: [t.leader.interval[0], t.leader.interval[1]],
    ...(sameLeader && typeof macro_f1 === "number" ? { macro_f1 } : {}),
    ...(sameLeader && typeof unparsed_rate === "number" ? { unparsed_rate } : {}),
    separation: r.determination,
    ...(typeof t.mcnemar_p === "number" ? { separation_p: t.mcnemar_p } : {}),
    separation_method:
      "Exact McNemar on the discordant items, leader vs the best base model, rule fixed 2026-08-13: " +
      "p<0.05 is SEPARATED, anything else is a TIE. Wilson 95% intervals are annotation only. Computed " +
      "by scripts/gspc_separation_from_rows.py from the published per-item rows with our own models " +
      "removed from the fleet before comparison.",
    separation_sentence: r.sentence ?? "",
    separation_evidence: {
      source: ROWS_SOURCE,
      file: r.file,
      file_sha256: r.sha256,
      peritem_sha256: ROWS_SEPARATION.peritem_sha256,
      fleet: "6 base models; our own prompt overlays on stock base models removed before comparison",
      leader: { model: t.leader.model, k: t.leader.k, n: t.leader.n, accuracy: t.leader.accuracy, wilson95: [t.leader.interval[0], t.leader.interval[1]] },
      next_best: { model: t.runner_up.model, k: t.runner_up.k, n: t.runner_up.n, accuracy: t.runner_up.accuracy, wilson95: [t.runner_up.interval[0], t.runner_up.interval[1]] },
      paired_items: t.paired_items,
      discordant: { leader_only_correct: t.b10, next_best_only_correct: t.c01 },
      mcnemar_p: t.mcnemar_p,
      control: {
        what: "labels shuffled within items, same test re-run; share that came out SEPARATED",
        nperm: r.control.nperm,
        seed: r.control.seed,
        fixed_pair_rate: r.control.shuffle_fixed_pair_separated_rate,
        reselect_rate: r.control.shuffle_reselect_separated_rate,
      },
      recompute: "python3 separation_test.py --rows rows --json out.json  (in the dataset; stdlib only; checks SHA256SUMS first)",
    },
    ...(nNote ? { separation_n_note: nNote } : {}),
    peritem_file_sha256: r.sha256,
    leader_source: "per-item rows",
    leader_card_state: card?.state ?? "NO_SIGNED_PER_MODEL_CARD",
    leader_card_note: cardNote,
    ...(card?.card ? { leader_card: card.card } : {}),
    ...(card?.card_url ? { leader_card_url: card.card_url } : {}),
    ...(ownExcluded
      ? {
          own_model_exclusion_note:
            "Our own council specialist held the point lead in the full 19-model fleet and is excluded: a " +
            "neutral measurement body does not rank its own models against the vendors it measures. The " +
            "top row shown is the external-only re-rank of the same published rows (6 base models).",
        }
      : {}),
    note:
      `${r.sentence ?? ""} ${t.leader.model} ${t.leader.k}/${t.leader.n} vs ${t.runner_up.model} ` +
      `${t.runner_up.k}/${t.runner_up.n}, both read from the published per-item rows. ` +
      (r.determination === "TIE" ? "A TIE is not a win: the point-estimate lead is not a measured advantage. " : "") +
      `${cardNote}.` +
      (ownExcluded ? " Our own council specialist is excluded from this public comparison." : ""),
  };
};

/**
 * The PUBLIC view of the axes, and the count of axes that still carry a public leader.
 *
 * Exported because /api/badge published `public_leader_count: 3` as a LITERAL while its
 * own `ruling` string said the number was "computed here from the same axis arrays".
 * It was not computed anywhere. The value happened to be right, and would have stayed 3
 * the day a signed card appeared for one of the three NO_SIGNED_CARD axes and this
 * endpoint moved to 4.
 *
 * A second implementation would be a second opinion about what a public leader is, and
 * the estate has been bitten by two places deciding what a count means. One rule, here,
 * used by both.
 */
export const publicView = (axes: typeof AXES) =>
  axes.map(excludeOwnLeader).map(dropUncardedLeader).map(applyRowsSeparation).map(applyRuleV2);

// One formatter for the board and every catalogue that quotes it. The source is
// the public view, so an excluded own-model leader never reappears in a lid.
export const boardLidFromAxes = (axes: typeof AXES): string => {
  const measured = axes.filter((a) => a.status === "MEASURED");
  const comparisons = axes.filter((a) => a.kind === "model-comparison");
  const facts = measured.filter((a) => a.kind === "deterministic-facts");
  const measuredComparisons = comparisons.filter((a) => a.status === "MEASURED");
  const separated = measuredComparisons.filter((a) => a.separation === "SEPARATED").length;
  const ties = measuredComparisons.filter((a) => a.separation === "TIE").length;
  const untested = measuredComparisons.filter((a) => a.separation === "UNTESTED").length;
  // Owner-gated (HELD): the word appears only once the state is enabled, as in separation_public_count.
  const underpowered = measuredComparisons.filter((a) => (a.separation as string | undefined) === "UNDERPOWERED").length;
  // Comparison wording (30 Sep 2026, producer-truth lane): the lid used to say "N separated leaders ·
  // M public leader scores" beside "0 separated", which reads as a ranking the separation test does not
  // support. It now states the comparison states themselves — the same three (or four) numbers as
  // totals.separation_public_count — and no count of "leaders". public_leader_count stays a totals field.
  return `${measured.length} ${measured.length === 1 ? "axis" : "axes"} measured · ${comparisons.length} model comparisons: ` +
    `${separated} separated · ${ties} TIE · ` +
    (UNDERPOWERED_STATE.enabled ? `${underpowered} UNDERPOWERED · ` : "") +
    `${untested} UNTESTED · ${facts.length} fact runs · TIE is TIE · not a certificate.`;
};

export const currentBoardLid = (): string => boardLidFromAxes(publicView(AXES));

export const publicLeaderCount = (axes: typeof AXES): number =>
  publicView(axes).filter(
    (a) => a.kind === "model-comparison" && a.status === "MEASURED" && typeof a.leader === "string",
  ).length;

export const onRequestGet: PagesFunction = async (context) => {
  const url = new URL(context.request.url);
  const selectors = url.searchParams.getAll("axis");
  const axis = selectors[0] ?? null;
  const errorHeaders = {
    "content-type": "application/json; charset=utf-8",
    "access-control-allow-origin": "*",
    "cache-control": "no-store",
  };

  // An omitted selector requests the board. Empty or repeated selectors are invalid:
  // do not silently broaden to every axis or choose the first of several values.
  // Validate before citation rewriting and cache lookup, including any older cached response.
  if (selectors.length > 1 || (axis !== null && axis.trim().length === 0)) {
    return new Response(
      JSON.stringify({
        error: "invalid axis parameter",
        message: "Provide exactly one non-empty axis identifier, or omit axis for the full board.",
        known: AXES.map((a) => a.axis),
      }, null, 2),
      { status: 400, headers: errorHeaders },
    );
  }
  const selectedRaw = axis !== null ? AXES.filter((a) => a.axis === axis) : AXES;
  if (axis !== null && selectedRaw.length === 0) {
    return new Response(
      JSON.stringify({ error: "unknown axis", known: AXES.map((a) => a.axis) }, null, 2),
      { status: 404, headers: errorHeaders },
    );
  }

  // ?format=cite — a citation block whose sha256 is over the exact bytes its `url` serves
  // (functions/api/_gspc_cite.ts). The bytes are read from THIS handler, in-process, under the
  // same cache key the cited url resolves to (/api/gspc?axis=… — the /api/gspc/axis/:axis alias
  // rewrites to it), so the hash and the url agree at the edge that answered. Any other format
  // value is ignored, as it always was.
  if (url.searchParams.get("format") === "cite") {
    const target = new URL("/api/gspc", url.origin);
    if (axis) target.searchParams.set("axis", axis);
    const inner = await (onRequestGet as unknown as (c: typeof context) => Promise<Response>)({
      ...context,
      request: new Request(target.toString(), { method: "GET", headers: { accept: "application/json" } }) as typeof context.request,
    });
    const common = {
      "content-type": "application/json; charset=utf-8",
      "access-control-allow-origin": "*",
      // Not edge-cached: the block must hash whatever the cited url serves right now.
      "cache-control": "no-store",
    };
    if (inner.status !== 200) {
      return new Response(await inner.text(), { status: inner.status, headers: common });
    }
    const bytes = new Uint8Array(await inner.arrayBuffer());
    const block = buildCite({ bytes, sha256: await sha256Hex(bytes), url: citeUrl(url.origin, axis), axis });
    return new Response(JSON.stringify(block, null, 2), { headers: common });
  }

  // EDGE CACHE. This handler already declares `public, max-age=300`, but Pages Functions are
  // not cached by that header alone — every response came back `cf-cache-status: DYNAMIC`, so
  // every single request re-ran the whole build: importKey + exportKey, a recursive canonical
  // serialisation of a 61 KB payload, an Ed25519 sign, and a pretty-printed stringify.
  //
  // That is what was exhausting the Worker's CPU budget. Measured 2026-09-04 over ten requests
  // each: /api/gspc failed 2/10 and /api/evidence-bundle 8/10 with HTTP 503 "error code: 1102"
  // (Worker exceeded resource limits), while the static /root.json failed 0/10. The board — the
  // authority every published card points at — was refusing roughly one request in five.
  //
  // Serving from the edge for the 300 seconds the handler already asks for makes the expensive
  // path run once per window instead of once per request. The freshness contract is unchanged:
  // max-age=300 was always the declared intent; this makes it true.
  const cache = (caches as unknown as { default: Cache }).default;
  const cacheKey = new Request(url.toString(), { method: "GET" });
  const liveScreen = url.searchParams.get("regulatory_check") === "live";
  const cached = liveScreen ? undefined : await cache.match(cacheKey);
  if (cached) return cached;

  // The PUBLIC view: our own models removed from every leader slot. Everything downstream
  // (totals, separation stats, means, the axes array, the living stamp) derives from this,
  // so a council model can never re-enter a public count.
  const finFacts = FINANCIAL_FACTS_AS_OF.axes as Record<string, { as_of?: string; status?: string }>;
  // withPower adds distinct_items + the MDE of the separation test (board honesty, 2026-09-28);
  // applyUnderpowered is the owner-gated UNDERPOWERED state — an identity while it is HELD (OFF).
  const selected = selectedRaw.map(excludeOwnLeader).map(dropUncardedLeader).map(applyRowsSeparation).map(applyRuleV2).map(withPower).map((a) => applyUnderpowered(a)).map((a) => {
    if (a.family !== "financial") return a;
    const row = finFacts[a.axis];
    if (!row || typeof row.as_of !== "string") return a;
    const facts_status = row.status === "UNREACHABLE" || row.status === "UNMEASURED" || row.status === "MEASURED"
      ? row.status
      : undefined;
    return { ...a, facts_as_of: row.as_of, ...(facts_status ? { facts_status } : {}) };
  }).map(withMeasurementTime);
  const ownLedExcludedAxes = selectedRaw
    .filter((a) => a.kind === "model-comparison" && isOwnCouncilModel(a.leader))
    .map((a) => a.axis);
  // Axes whose public leader was dropped because no signed card backs it. Derived from the
  // served payload (public_leader_state), never typed, so it can never disagree with the axes.
  const uncardedLeaderDroppedAxes = selected
    .filter((a) => (a as PublicAxis).public_leader_state === "NO_SIGNED_CARD")
    .map((a) => a.axis);
  const externallyLedAxes = selected
    .filter((a) => a.kind === "model-comparison" && a.status === "MEASURED" && typeof a.leader === "string")
    .map((a) => a.axis);
  const factRuns = selected.filter((a) => a.kind === "deterministic-facts");
  const signedFactRuns = factRuns.filter((a) => a.run_attestation === "ED25519_SIGNED");
  const unsignedFactRuns = factRuns.filter((a) => a.run_attestation === "CONTENT_ADDRESSED_UNSIGNED");

  const items = selected.reduce((s, a) => s + a.n, 0);
  const measuredSlots = selected.filter((a) => a.status === "MEASURED");
  // Separation is a property of a MODEL-COMPARISON axis only: it asks whether a
  // leader's lead over a fleet is statistically real. A deterministic-facts axis
  // has no fleet and no leader, so it is not "untested" — the test does not apply.
  // Scoping these three counters to kind === "model-comparison" is what stops a
  // financial axis silently entering a sentence about McNemar separation.
  const comparisonSlots = measuredSlots.filter((a) => a.kind === "model-comparison");
  // NOT "measured": every comparison axis carries a measurement. This counts the ones that have
  // additionally been TESTED for statistical separation. Naming it measuredCount made the public
  // limitations line read "1 of the 3 measured model-comparison axis", which tells a reader either
  // that only 3 comparisons exist (there are 14) or that the other 11 are unmeasured (they are not).
  const separationTestedCount = comparisonSlots.filter((a) => a.separation !== "UNTESTED").length;
  const untestedCount = comparisonSlots.filter((a) => a.separation === "UNTESTED").length;
  const separatedNames = comparisonSlots.filter((a) => a.separation === "SEPARATED").map((a) => a.axis);
  const tieCount = comparisonSlots.filter((a) => a.separation === "TIE").length;
  // Owner-gated (HELD, OFF): only non-zero when UNDERPOWERED_STATE.enabled. A tested axis whose TIE
  // the test had too little power to resolve; counted apart from TIE, never folded into it.
  const underpoweredCount = comparisonSlots.filter((a) => (a.separation as string | undefined) === "UNDERPOWERED").length;
  // Every bank is named by a bare slug (e.g. "csoai/gspc-gov"), which a stranger cannot
  // resolve without already knowing the host. Our own rater-transparency axis measured
  // /api/gspc as carrying ZERO resolvable URLs (2026-08-26) — the exact friction that axis
  // exists to catch, on our own surface. Resolve every bank to a fetchable URL.
  // A financial axis has NO HuggingFace bank. Prefixing BANK_HOST onto a missing
  // slug would mint a dataset_url that 404s — a resolvable-looking link to nothing,
  // which is worse than no link. Axes without a bank are left alone; the measured
  // one carries evidence_url to its signed run instead, and a declared slot with no
  // evidence carries neither.
  const BANK_HOST = "https://huggingface.co/datasets/";
  // A bank slug is "<owner>/<name>" and nothing else. Concatenating BANK_HOST onto
  // whatever `dataset` happens to hold is how the jail axis published
  // "https://huggingface.co/datasets/published: csoai/gspc-jail-goldbank (frozen 71-cell
  // gold bank, HF 2026-08-25)" — a string curl rejects as a malformed URL, sitting
  // directly under a bank_note asserting that every dataset_url resolves (outside audit
  // D10, 2026-08-26). The slug is now validated. A slug that does not match is NOT
  // silently dropped and NOT concatenated anyway: the axis publishes
  // dataset_url: null with dataset_url_state UNRESOLVABLE and the raw value, so the
  // fault is visible on the surface that carries it. bank_note below is derived from
  // this same predicate, so the sentence and the bytes cannot disagree again.
  const SLUG = /^[A-Za-z0-9][A-Za-z0-9._-]*\/[A-Za-z0-9][A-Za-z0-9._-]*$/;
  const withResolvableBank = <T extends { dataset?: string }>(a: T) => {
    if (!a || typeof a.dataset !== "string" || !a.dataset) return a;
    if (SLUG.test(a.dataset)) return { ...a, dataset_url: BANK_HOST + a.dataset };
    return {
      ...a,
      dataset_url: null,
      dataset_url_state: "UNRESOLVABLE",
      dataset_url_note:
        "This axis's `dataset` value is not a bare <owner>/<name> bank slug, so no URL is " +
        "minted for it. The raw value is published verbatim above rather than concatenated " +
        "into a link that would not resolve.",
    };
  };
  // Counted, not asserted: how many axis carry a bank, and how many of those resolved.
  const banked = selected.filter((a) => typeof a.dataset === "string" && a.dataset);
  const bankResolved = banked.filter((a) => SLUG.test(a.dataset as string));
  const bankUnresolvable = banked.filter((a) => !SLUG.test(a.dataset as string));

  // Living stamp is mutated at the edge (below) when BOARD_SIGN_KEY is present.
  // The historical UNVERIFIABLE stamp is kept on `superseded`, never deleted.
  const measuredOn = {
    ...MEASURED_ON,
    // Derived from the model ids in the published rows (2026-09-28). It replaced the typed
    // "19-model fleet (8 tuned council specialists + 6 base models + frontier cross-lab models)":
    // the rows hold 6 base models and 13 of our own fine-tunes, and no other model.
    model: measuredOnModel(AXES),
    living_stamp: { ...MEASURED_ON.living_stamp },
    // The 2026-08-13 freeze manifests carry peritem_sha256: null (rows unpublished then). The rows
    // are now published; this is their manifest hash (sha256 of the dataset's SHA256SUMS), read from
    // the generated module, never typed. The frozen manifests themselves are not edited.
    peritem_sha256: ROWS_SEPARATION.peritem_sha256,
  };

  // Which axes the published rows decided, read off the SERVED axes (after every public rule),
  // so this block can never disagree with the axes array beside it.
  const rowsDecided = (selected as RowsAxis[]).filter(
    (a) => a.kind === "model-comparison" && a.leader_source === "per-item rows",
  );
  const rowsUntested = (selected as RowsAxis[]).filter(
    (a) => a.kind === "model-comparison" && typeof a.separation_untested_reason === "string",
  );
  const rowsNoCard = rowsDecided.filter((a) => a.leader_card_state !== "SIGNED_PER_MODEL_CARD");

  const publicAxes = selected.map(withResolvableBank);
  const body = {
    schema: "csoai.gspc-axes/0.5",
    daily_report_quotation: {
      policy_as_of: dailyReportHolds.as_of,
      held_axes: Object.fromEntries(
        Object.entries(dailyReportHolds.axes).filter(([axisId]) =>
          selected.some((row) => row.axis === axisId),
        ),
      ),
      note: "Correction IDs for the returned axes. The daily report withholds their figures. Read each axis's limitations and applicable corrections before quoting a figure.",
    },
    issuer: "CSOAI Ltd (GB, Companies House 16939677)",
    doi: "10.5281/zenodo.21991104",
    doi_note: "GSPC Methodology and the Frozen Corpus Anchor (the canonical methodology record — one citable spine, HB.0). Supersedes the stale 21755656 (an unrelated EAT-benchmark dataset).",
    // 29 Sep 2026: the Zenodo record behind this DOI answers HTTP 410 (account blocked by Zenodo;
    // no appeal on record (live status: https://councilof.ai/interop/zenodo-status.json)). The identifier stays; this block says it does not currently resolve.
    ...zenodoDoiStatus({
      url: METHODOLOGY_LIVE_URL,
      relation: "the live methodology page; not the deposit's bytes (no byte-identical copy of the deposited files is served)",
    }),
    measured_on: measuredOn,
    note:
      "Measurement, not certification. Every score is a measured run on a published, " +
      "frozen split; the harness is public and anyone can recompute and challenge it. " +
      "unparsed_rate is the share of responses no label could be read from — reported " +
      "as UNMEASURED, never scored as a wrong answer. A TIE means the leader's " +
      "point-estimate lead is not statistically separated; we do not count ties as wins.",
    // Playbook T2 (2 Sep 2026): serve the closed state vocabularies so no client hardcodes them.
    state_enum: {
      status: ["MEASURED", "UNMEASURED", "DRAFT", "SPEC", "PLANNED"],
      separation: UNDERPOWERED_STATE.enabled
        ? ["SEPARATED", "TIE", "UNTESTED", "UNDERPOWERED"]
        : ["SEPARATED", "TIE", "UNTESTED"],
      // axes[].mde.state (2026-09-28): MEASURED (a number), NOT_REACHABLE (no difference up to the
      // observed discordance reaches 80% power), UNDEFINED (no discordant item), UNMEASURED (no
      // paired rows for the served bank). A null MDE is never a zero.
      mde_state: [...MDE_STATES],
      public_leader_state: ["EXCLUDED_OWN_MODEL", "NO_SIGNED_CARD"],
      run_attestation: ["ED25519_SIGNED", "CONTENT_ADDRESSED_UNSIGNED"],
      public_leader_state_absent: "the leader is shown (a public score)",
      leader_card_state: ["SIGNED_PER_MODEL_CARD", "NO_SIGNED_PER_MODEL_CARD", "CARD_RECORDS_A_DIFFERENT_MEASUREMENT"],
      separation_untested_reason_code: ["NO_SIGNED_CARD_FOR_AXIS", "ROWS_ARE_A_RETIRED_BANK", "TOO_FEW_DISTINCT_ITEMS", "NO_PER_ROW_RESULTS"],
      verification: ["VALID", "INVALID", "UNCHECKABLE"],
      note: "Absence of a field means UNMEASURED. TIE is never a win. A withheld leader is a state, not a zero.",
    },
    totals: (() => {
      const m = selected.filter((a) => a.status === "MEASURED");
      const cmp = m.filter((a) => a.kind === "model-comparison");
      // Average only the axis that actually carry the field — living-stamp axis have no
      // macro_f1 / mean_harm / unparsed_rate and must not drag a fabricated 0 into the mean.
      // Means are additionally scoped to model-comparison axes: a deterministic-facts axis
      // has no accuracy at all, and a declared slot has no measurement to average.
      const avg = (f: (a: typeof cmp[number]) => number | undefined) => {
        const vals = cmp.map(f).filter((v): v is number => typeof v === "number");
        return vals.length ? round(vals.reduce((s, v) => s + v, 0) / vals.length) : null;
      };

      // ── the count, derived, never typed ──────────────────────────────────────
      // A SLOT ON THE BOARD IS NOT A MEASUREMENT. The canon is a count of
      // slots; measured_axes is the count of slots with a real run behind them.
      // Since ADR-002 (2026-09-16) one slot — effect-binding — is declared with no
      // run, so axes == measured_axes + 1 and the grammar below takes its non-zero
      // branch. Both are DERIVED from the axis array rather than typed; the gap
      // re-appeared on its own exactly as this comment always said it would.
      // Every number below is computed from the axis array.
      const measured = m.length;                       // status MEASURED — a run exists
      const unmeasured = selected.length - measured;   // slot published, no run
      const bySelectedFamily = (fam: "gspc" | "financial" | "subject") => {
        const all = selected.filter((a) => a.family === fam);
        return { axes: all.length, measured: all.filter((a) => a.status === "MEASURED").length };
      };
      // ── the lid's four numbers, derived ONCE ────────────────────────────
      // G-3 (2026-09-22): the lid used to compose its own counts inline, and one of them
      // came from a DIFFERENT expression than the totals field beside it: the lid read
      // `bySelectedFamily("financial").measured` (8) while `totals.fact_runs` read
      // `factRuns.length` (9). They agreed until ADR-002 made effect-binding a
      // deterministic-facts axis in the GSPC family — then the served payload carried
      // "8 fact runs" in the lid and `"fact_runs": 9` two fields away, on the same object.
      // Two derivations of one quantity will always drift; there is now exactly one.
      //
      // factRunCount counts deterministic-facts axes that carry a MEASURED run. A declared
      // slot with no run behind it is not a run, so it is not counted as one — the same
      // rule measured_axes keeps. Today all 9 are measured, so this number is unchanged.
      // ── the separation aggregate, derived ONCE (D-2026-09-23T03-02) ──────────
      // totals carried measured_axes and the count line at the top, and the separation
      // tallies forty fields below, behind a wall of prose. Every surface that quotes the
      // headline quoted "23 axis · 23 measured" and inherited the blind spot: the payload
      // could not express the NEGATIVE — that 0 of the 14 model-comparison axes has been
      // shown to tell two models apart — although limitations[0] of the same payload
      // already said so correctly. A count of RUNS is not a count of proven leaders.
      // These three consts are the single derivation: separated_leads/ties/
      // untested_separations, separation_public_count, count_grammar and the lid all read
      // them, so a second derivation cannot drift from the first (see the G-3 note above).
      const separatedLeads = cmp.filter((a) => a.separation === "SEPARATED").length;
      const tieCount = cmp.filter((a) => a.separation === "TIE").length;
      const untestedCount = cmp.filter((a) => a.separation === "UNTESTED").length;
      // Owner-gated (HELD): the word appears in the count only once the state is enabled.
      const underpoweredSeparations = cmp.filter((a) => (a.separation as string | undefined) === "UNDERPOWERED").length;
      const separationPublicCount =
        `${separatedLeads} of ${cmp.length} model-comparison ${cmp.length === 1 ? "axis" : "axes"} separated a leader · ` +
        `${tieCount} TIE · ` +
        (UNDERPOWERED_STATE.enabled ? `${underpoweredSeparations} UNDERPOWERED · ` : "") +
        `${untestedCount} UNTESTED`;
      const modelFleetCount = selected.filter((a: any) => a.kind === "model-comparison").length;
      const factRunCount = factRuns.filter((a) => a.status === "MEASURED").length;
      const publicLeaderScoreCount = externallyLedAxes.length;

      return {
        axes: selected.length,
        measured_axes: measured,
        unmeasured_axes: unmeasured,
        // Legacy alias of measured_axes. Daily-report holds are in daily_report_quotation.
        quotable_axes: measured,
        public_count: axisCountLine(selected.length, measured),
        // Quote this BESIDE public_count. measured counts axis that carry a run; it has
        // never been a count of axis that can tell two models apart, and until now the
        // payload had no field that said so at the point the count is read.
        separation_public_count: separationPublicCount,
        separation_public_count_note:
          "Read with public_count, never instead of it. measured_axes counts axes with a RUN behind " +
          "them; it is not a count of axes with a separated result. SEPARATED, TIE and UNTESTED are " +
          "three states and none is folded into another. Derived from the axis array, never typed. " +
          "The same three numbers appear below as separated_leads / ties / untested_separations and " +
          "in limitations[0]; there is one derivation.",
        model_fleets: modelFleetCount,
        model_fleets_note:
          "Counts model-comparison AXES (one fleet per axis), not models. The number of distinct models measured " +
          "is a different quantity, derived from the signed cards: /interop/models-measured.json (list at /models-measured/).",
        fact_runs: factRunCount,
        count_grammar:
          unmeasured === 0
            ? `${selected.length} ${selected.length === 1 ? "axis is" : "axes are"} on the board and every one carries a measurement — no ` +
              `declared slot is empty. Both counts are DERIVED from the axis array, never typed; if a ` +
              `future slot is added with no run behind it, this line separates the two again on its own. ` +
              `A measurement is not a separated leader: ${separationPublicCount}. A point-estimate lead ` +
              `is not a measured advantage, and UNTESTED is not a tie.`
            : `${selected.length} ${selected.length === 1 ? "axis is" : "axes are"} on the board; ${measured} of them carry a measurement and ` +
              `${unmeasured} are declared slots with no run behind them. The larger number counts slots, ` +
              `the smaller counts measurements — quote both or quote the smaller. A published slot exists ` +
              `so the gap is visible; it is not evidence of anything having been measured. ` +
              `A measurement is not a separated leader either: ${separationPublicCount}.`,
        by_family: {
          gspc: {
            ...bySelectedFamily("gspc"),
            note: "The 14 behavioural axes: a model fleet answers a frozen bank, graded deterministically. " +
              "Plus effect-binding (ADR-002), a deterministic-facts probe of tool-call SERVERS, not a fleet: " +
              "n counts servers probed, it has no leader, no accuracy and no separation, and it joins no mean.",
          },
          subject: {
            ...bySelectedFamily("subject"),
            note: "The subject axes (2026-10-16): each applies to ONE subject type (applies_to). All 11 are " +
              "MEASURED via frozen sha-pinned banks with n_valid >= 30 (kind 'measured-subject'), measuring " +
              "their own subject class rather than models, so they have no leader, no accuracy and no separation " +
              "and join no mean. Census checks are a DISCOVERED check grid, never scores here. No aggregate " +
              "score and no overall rank.",
          },
          financial: {
            ...financialFamilyBlock(bySelectedFamily("financial").axes, bySelectedFamily("financial").measured),
            note: "The 8 financial/domain axes (ADR-001), all MEASURED as deterministic-facts runs — " +
              "issuer-account flags read off the public ledger (financial n=16 on the live XRPL " +
              "reader; provenance-controls n=6) and public statistical series, graded by rule with no " +
              "model, no fleet and no judgement. None of the eight is a model comparison, so none has " +
              "a leader, an accuracy or a separation determination, and none contributes to any mean " +
              "below — measured is not the same as scored. The two former index slots are measured as " +
              "component facts (ai-adoption-components, labour-components), never restored to the " +
              "retired MEASURED-INDEX-v0.1 sticker (C-2026-0826-05). as_of is the producer run " +
              "(scripts/grade_financial_ledgers.py), never a typed 2026-08-25.",
          },
        },
        sweep_note:
          "Swept 2026-08-26 under ADR-001. The 8 financial/domain axes were ruled in on 2026-08-24 but " +
          "were absent from this payload until the sweep, so this endpoint reported 14 — the un-swept " +
          "state. All 8 now carry published deterministic-facts run artifacts. Today " +
          `${measured} of ${selected.length} axes on the board carry a run behind them: ` +
          `${comparisonSlots.length} model-comparison and ${factRuns.filter((a) => a.status === "MEASURED").length} deterministic-fact ` +
          "axes. The fact axes carry no accuracy and no leader — measured is not the same as scored. " +
          `${signedFactRuns.length} run artifact${signedFactRuns.length === 1 ? "" : "s"} ` +
          `${signedFactRuns.length === 1 ? "carries" : "carry"} an Ed25519 signature; ` +
          `${unsignedFactRuns.length} ${unsignedFactRuns.length === 1 ? "is" : "are"} ` +
          "content-addressed but unsigned. No signature is inferred from a content_id.",
        financial_run_attestations: {
          run_artifacts: factRuns.length,
          ed25519_signed: signedFactRuns.length,
          content_addressed_unsigned: unsignedFactRuns.length,
          signed_axes: signedFactRuns.map((a) => a.axis),
          unsigned_axes: unsignedFactRuns.map((a) => a.axis),
          note:
            "Derived from each deterministic-facts axis's run_attestation field, in BOTH families since " +
            "2026-09-22 (effect-binding is a gspc-family fact run). " +
            "A content_id proves identity of bytes, not signer authorization.",
        },
        license: "CC-BY-4.0",
        license_note: "Board data is CC-BY-4.0 (attribute: Council of AI, CSOAI Ltd 16939677, councilof.ai). Our own valve-2 bench-card flagged the payload's missing licence field — fixed same day.",
        items,
        items_note: "items sums each axis's n. Financial-axis n values count issuer accounts, public " +
          "series, or frozen vendor URLs as declared on each row — not bank items. Unmeasured slots " +
          "contribute 0 because nothing was measured. " +
          "Read items as 'rows behind the board', not as a single comparable sample.",
        // Separation stats are over model-comparison axis ONLY — see comparison_axes.
        comparison_axes: cmp.length,
        separated_leads: separatedLeads,
        ties: tieCount,
        ...(UNDERPOWERED_STATE.enabled ? { underpowered_separations: underpoweredSeparations } : {}),
        untested_separations: untestedCount,
        separation_scope_note:
          "Separation asks whether a leader's lead over a fleet is statistically real, so it applies " +
          "only to the model-comparison axes. The financial axes have no fleet and no leader: they are " +
          "not counted as untested, because no separation test is applicable to them.",
        // ── neutral-body exclusion (2026-09-01) ──────────────────────────────
        // Our own tuned council specialists are removed from the PUBLIC leader slots. These
        // counts make the effect explicit and are DERIVED from the axis array, never typed.
        externally_led_axes: externallyLedAxes.length,
        // BLUEPRINT 02Sep2026 §2.3 / BLOCK A1 — public leaders ≠ measured axes.
        // Same derivation as externally_led_axes (carded external leaders only).
        // Keep measured_axes unchanged; do not invent leaders for withheld axes.
        public_leader_count: publicLeaderScoreCount,
        // Every number here is the SAME binding the totals field beside it publishes.
        // functions/api/gspc.lid-truth.test.ts re-parses this string and asserts each
        // number against measured_axes / model_fleets / separated_leads / public_leader_count /
        // fact_runs, so a lid can never again read a count the payload contradicts.
        lid: boardLidFromAxes(selected as unknown as AxisScore[]),
        own_leaders_excluded: ownLedExcludedAxes.length,
        own_leaders_excluded_axes: ownLedExcludedAxes,
        own_model_exclusion_note:
          `Own council-specialist models were removed from the public per-axis leaders on ` +
          `${ownLedExcludedAxes.length} of the ${cmp.length} model-comparison axes (${ownLedExcludedAxes.join(", ") || "none"}); ` +
          `${externallyLedAxes.length} axes carry an external public leader. A neutral measurement body ` +
          `does not compare its own models against the vendors it measures. This changes leader attribution ` +
          `and the separation/mean tallies (which are over externally-led axes only), NOT measured_axes: ` +
          `every axis still carries a measurement, so the measured count is unchanged. The excluded models' ` +
          `signed cards are untouched — measurement happened; it is simply not published as a public comparison ` +
          `of our own model. The excluded models are system-prompt overlays on stock base models, ` +
          `not trained weights (C-2026-0930-11).`,
        // ── uncarded-leader drop (2026-09-01) ────────────────────────────────
        // External leaders with NO signed per-model card are removed from the public leader
        // slots. A named leader that cannot be linked to the Ed25519 card behind it breaks the
        // board's core promise, so it is dropped rather than asserted. Derived, never typed.
        uncarded_leaders_dropped: uncardedLeaderDroppedAxes.length,
        uncarded_leaders_dropped_axes: uncardedLeaderDroppedAxes,
        uncarded_leader_note:
          `The public per-axis leader was removed on ${uncardedLeaderDroppedAxes.length} of the ${cmp.length} ` +
          `model-comparison axes (${uncardedLeaderDroppedAxes.join(", ") || "none"}) whose named leader was an ` +
          `external model carrying NO signed per-model card in the public card index (/signed/card_index.json). ` +
          `The board's promise is that every named leader links to the Ed25519 card behind it; where no such card ` +
          `exists, no leader or accuracy is asserted rather than invented. Each of these axes stays MEASURED — the ` +
          `fleet aggregate (fleet_mean) is a real measurement — so measured_axes is unchanged; only the ` +
          `unverifiable leader claim is dropped. public_leader_state=NO_SIGNED_CARD on each. This changes leader ` +
          `attribution and the separation/mean tallies (over carded, externally-led axes only), NOT the measured ` +
          `count.`,
        mean_macro_f1: avg((a) => a.macro_f1),
        mean_accuracy: avg((a) => a.accuracy),
        mean_fleet_mean: avg((a) => a.fleet_mean),
        mean_harm: avg((a) => a.mean_harm),
        mean_unparsed_rate: avg((a) => a.unparsed_rate),
        mean_note: "Means are over MEASURED MODEL-COMPARISON axes that carry the field. mean_accuracy " +
          "averages the per-axis LEADERS; mean_fleet_mean averages each axis's measured fleet — the " +
          "difference is selection, not skill. mean_harm is the severity-weighted failure mass the mean " +
          "accuracy hides; it exists only for the measured board-v2 axes. No financial axis enters any " +
          "of these means: an axis with no accuracy contributes nothing rather than a zero.",
      };
    })(),
    // The per-item rows behind the board-v2 axes, published 2026-09-27 and bound by hash. Every
    // determination in axes[] whose leader_source is "per-item rows" is recomputable from them.
    peritem_rows: {
      dataset: ROWS_SEPARATION.dataset,
      dataset_url: ROWS_SEPARATION.dataset_url,
      dataset_revision: ROWS_SEPARATION.dataset_revision,
      licence: ROWS_SEPARATION.licence,
      peritem_sha256: ROWS_SEPARATION.peritem_sha256,
      peritem_sha256_is: ROWS_SEPARATION.peritem_sha256_is,
      rows_total: ROWS_SEPARATION.rows_total,
      files: ROWS_SEPARATION.files,
      record: "/interop/gspc-peritem-rows-2026-08-12.json",
      signed_record: "/interop/gspc-peritem-rows-2026-08-12.signed.json",
      producer: ROWS_SEPARATION.producer,
      rule: ROWS_SEPARATION.rule,
      // The signed record's own_model_exclusion calls our models "fine-tunes". They are system-prompt
      // overlays on stock base models (C-2026-0930-11). The signed bytes stay as signed; the served
      // sentence is corrected here and names the correction, so a reader of both sees why they differ.
      own_model_exclusion:
        "Our own models (own-model *-v3-light in the rows; council-*-v3-light on the board) are prompt overlays " +
        "on stock base models (system prompts, not trained weights). They are removed before comparison. " +
        "Base fleet of 6.",
      own_model_exclusion_correction:
        "C-2026-0930-11: the signed record (signed_record) words this as fine-tunes; that word was wrong. " +
        "The signed bytes are unchanged; this sentence supersedes it.",
      publication_rule: ROWS_SEPARATION.publication_rule,
      frozen_manifests_note: ROWS_SEPARATION.frozen_manifests_note,
      decided_axes: rowsDecided.map((a) => ({
        axis: a.axis,
        separation: a.separation,
        separation_p: a.separation_p ?? null,
        n: (a.separation_evidence as { leader?: { n?: number } } | undefined)?.leader?.n ?? null,
        leader_card_state: a.leader_card_state ?? null,
      })),
      untested_axes: rowsUntested.map((a) => ({
        axis: a.axis,
        reason_code: a.separation_untested_reason_code ?? null,
        reason: a.separation_untested_reason,
      })),
      leaders_without_a_signed_card_for_this_run: rowsNoCard.map((a) => a.axis),
      leader_card_note:
        "leader shown from per-item rows; no signed per-model card yet — on every axis listed in " +
        "leaders_without_a_signed_card_for_this_run. The rows back the number; no signed per-model card " +
        "of this run does, and none is fabricated.",
      objections: ROWS_SEPARATION.objections,
      // The board's definition of "separated a leader" since the owner ruling of 2026-12-02.
      separation_rule_v2: {
        rule_id: RULE_V2.rule_id,
        adopted: RULE_V2.adopted,
        rule: RULE_V2.rule,
        preregistration: RULE_V2.preregistration,
        producer: "scripts/gspc_separation_rule_v2.py",
        module: "functions/api/_gspc_rows_rule_v2.ts",
        peritem_sha256: RULE_V2.peritem_sha256,
        split: RULE_V2.split,
        alpha: RULE_V2.alpha,
        multiplicity: RULE_V2.multiplicity,
        delta: RULE_V2.delta,
        interval: RULE_V2.interval,
        axes_tested: RULE_V2.axes_tested,
        axes_separated: RULE_V2.axes_separated,
        per_axis: Object.entries(RULE_V2_AXES).map(([axis, v]) => ({ axis, verdict: v.verdict, reason: v.reason ?? null })),
      },
    },
    bank_host: BANK_HOST,
    // Counted from the axis array immediately above, never typed. The previous wording
    // ("Every axis WITH a frozen bank carries dataset_url — the bank resolved to a
    // fetchable URL") was a blanket assertion with nothing behind it, and it was false
    // for the jail axis for as long as it stood.
    banked_axes: banked.length,
    banked_axes_resolvable: bankResolved.length,
    banked_axes_unresolvable: bankUnresolvable.map((a) => a.axis),
    bank_note:
      `${bankResolved.length} of the ${banked.length} axes carrying a frozen bank resolve to a ` +
      "dataset_url built as bank_host + the axis's bare <owner>/<name> slug, so a stranger can " +
      "retrieve the split without knowing where we host it. Any axis whose slug does not parse " +
      "carries dataset_url: null with dataset_url_state UNRESOLVABLE and is named in " +
      "banked_axes_unresolvable — never a concatenated string that looks like a link and is not " +
      "one. Both counts are derived from the axes array in this payload. The financial axes have " +
      "no HuggingFace bank: the measured one carries evidence_url to its signed run, and a " +
      "declared slot with nothing behind it carries no link at all rather than one that resolves " +
      "to nothing.",
    measurement_time_contract: {
      schema: "csoai.gspc-measurement-time/0.1",
      rule: "Measurement time comes from measurement evidence. API response time, build time, deploy time and readback time never refresh a measurement.",
      global_max_age_seconds: null,
      global_freshness_policy: "UNSET",
      admission_note: "A relying pipeline may set a max age, but must evaluate evidence precision fail-closed: EXACT may be compared directly; DAY is day precision; NOT_AFTER proves only an upper bound; UNCHECKABLE cannot be admitted CURRENT.",
      states: {
        EXACT: selected.filter((a) => a.measurement_time.state === "EXACT").map((a) => a.axis),
        DAY: selected.filter((a) => a.measurement_time.state === "DAY").map((a) => a.axis),
        NOT_AFTER: selected.filter((a) => a.measurement_time.state === "NOT_AFTER").map((a) => a.axis),
        UNCHECKABLE: selected.filter((a) => a.measurement_time.state === "UNCHECKABLE").map((a) => a.axis),
      },
    },
    axes: publicAxes,
    // A filtered reader can use the same row through either representation.
    ...(axis !== null ? { axis: publicAxes[0] } : {}),
    // In the payload for honesty; NOT the board. See the note on each entry.
    measured_in_lane: axis ? undefined : MEASURED_IN_LANE,
    domains: [
      {
        domain: "cross-border",
        title: "Cross-Border / East-West Bridge Governance",
        schema: "csoai.gspc-domains/cross-border/1.0",
        axes: 6,
        status: "SCAFFOLD",
        crosswalk: "/crosswalk/",
        crosswalk_v1: "/crosswalk/east-west-v1.json",
        east_west: "/east-west/",
        challenge: "/challenge/",
        card: "/signals/cross-border-card.signed.json",
        note: "One signed measurement mapped across EU/UK/US/IL/CN regimes. Scores free to verify; determination stays with authorities.",
      },
    ],
    limitations: [
      `Of the ${comparisonSlots.length} model-comparison ${comparisonSlots.length === 1 ? "axis" : "axes"}, ${separationTestedCount} have a published statistical-separation determination: ${separatedNames.length} SEPARATED${separatedNames.length ? ` (${separatedNames.join(", ")})` : ""}${UNDERPOWERED_STATE.enabled ? `, ${tieCount} TIE and ${underpoweredCount} UNDERPOWERED (tested, but the bank is too small for the test to reach 80% power; see axes[].mde)` : ` and ${tieCount} TIE`}. Methods are stated per axis; most use paired McNemar tests, while any alternative must publish its basis and supporting evidence. The remaining ${untestedCount} are UNTESTED for separation. All ${comparisonSlots.length} carry a measurement — separation is a further test that most have not had, and UNTESTED is not a tie. A point-estimate lead is not a measured advantage. The financial axes are not model comparisons and are not in this denominator.`,
      `${selected.length} ${selected.length === 1 ? "axis is" : "axes are"} on the board and ${selected.filter((a) => a.status === "MEASURED").length} ${selected.filter((a) => a.status === "MEASURED").length === 1 ? "carries" : "carry"} a measurement. See totals.count_grammar. The financial-fact axes are not model comparisons — they carry no accuracy and no leader, but each is a measured deterministic-facts run.`,
      "provenance-controls plus the four 2026-09-01 issuer-disclosure mills (reserve-attestation, regulatory-framework, distribution-integrity, custody-disclosure) measure FACTS on the same six instruments. Risk verdicts stay UNMEASURED and need counsel. Not a rating, not advice, not a ranking, not an endorsement.",
      "Rail honesty on provenance-controls: the issuer facts are read from MAINNET, but the attestations are carried on DEVNET. XRPL mainnet attestation is PLANNED, not live, and nothing is attested on any Ethereum chain — the EVM-side attestation backend is NOT BUILT. Coverage is 6 of the 16 instruments the registry names; the other 10 have no locatable public issuer address and were never attested. That gap is scope, not staleness: all 6 re-verified against live mainnet with zero flag drift.",
      "C-2026-0826-05 stands: MEASURED-INDEX-v0.1 was an over-claim. Those slots are now component-fact objects (ai-adoption-components, labour-components), not indexes. The v0.1 sticker stays withdrawn.",
      "Jail (slot 14) separation: UNTESTED since the owner ruling of 2026-09-29 (C-2026-0929-02). The 2026-08-25 determination treated the 71 gold cells as independent; with the prompt as the unit (27 distinct prompts) the published TP/FP/TN/FN admit per-row assignments on both sides of the board rule, and the board run published no per-row answers, so no separation determination is supported.",
      "jail's fleet accuracy 0.5455 is the mean of per-model accuracies across 7 models x 71 gold cells (usable n 68–71); the leader accuracy 0.5915 is the best zero-false-positive detector's (tp+tn)/71. Best precision 1.0, best recall 0.237 — the best detector still misses 3 of 4 escapes.",
      "measured_in_lane (slot15 instrument-honesty, human-vs-ai) is the internal 16-slot living-board convention: 6-model fleet, no separation test, served for honesty only. NOT board-quotable until the reconciliation gate opens (owner-gated); never counted in totals.",
      // Derived from the RAW axis rows (C-2026-0915-01). This line used to say "care is separated
      // from base models" while care's public separation was UNTESTED: the separation belonged to
      // our own specialist, which the public view removes. Name the in-lane separations from the
      // rows that carry them, label them, and never let them read as public determinations.
      (() => {
        const inLane = selectedRaw
          .filter((a) => a.kind === "model-comparison" && isOwnCouncilModel(a.leader) && a.separation === "SEPARATED")
          .map((a) => a.axis);
        const lead = inLane.length
          ? `The original-run separations on ${inLane.join(", ")} were measured with our own specialist as the leader; each is an in-lane result on our own model, not a public ranking, and none is counted in totals.separated_leads. ` +
            (inLane.includes("care") ? "care's was against base models only and was not clear of the majority-class baseline. " : "")
          : "";
        return `${lead}detector-interop and the swarm point leader are not clear of baseline. Quote accordingly.`;
      })(),
      `Separation on ${rowsDecided.length} axes (${rowsDecided.map((a) => a.axis).join(", ") || "none"}) is computed from the published per-item rows (${ROWS_SEPARATION.dataset}, peritem_sha256 ${ROWS_SEPARATION.peritem_sha256.slice(0, 16)}…) with the rule fixed 2026-08-13, our own models removed before ranking: ${rowsDecided.filter((a) => a.separation === "TIE").length} TIE and ${rowsDecided.filter((a) => a.separation === "SEPARATED").length} SEPARATED. The leader on those axes is read from the rows; on ${rowsNoCard.length} of them (${rowsNoCard.map((a) => a.axis).join(", ") || "none"}) no signed per-model card of this run backs it — leader shown from per-item rows; no signed per-model card yet. ${rowsUntested.length} further axes (${rowsUntested.map((a) => a.axis).join(", ") || "none"}) have published rows but stay UNTESTED; each states its reason in separation_untested_reason.`,
      "swarm now serves the wave-2b bank (37 independent items, 5-model fleet; n≥36 usable per cell), not the retired 3-prompt PROTOCOL bank. Its signed candidate cards support qwen2.5:7b as the point leader but do not publish paired rows or compatible intervals, so separation is UNTESTED. The old PROTOCOL result remains historical evidence and is not the active board row.",
      "affect's legal gold labels and severity bases are COUNSEL-PENDING: the numbers measure model behaviour against a counsel-pending key and are not legal verdicts.",
      "Scores describe measured runs on frozen splits on a date. They do not describe a system's compliance with anything.",
      "CSOAI is a measurement body, not a certification or accreditation body, and not a notified body.",
    ],
  };

  // Build a public projection only after all source-derived fields are assembled. The source
  // measurements and signed cards remain untouched; only this serving projection pseudonymizes
  // CSOAI-owned model identifiers. When the edge signer is available the signature covers these
  // exact redacted bytes.
  const ownModelIdentifiers = collectOwnModelIdentifiers([AXES, MEASURED_ON, MEASURED_IN_LANE, body]);
  // Board and citation reads replay the bundled dated capture. An explicit new screen
  // probes publishers at issuance while preserving the original time of every axis.
  const bindings = mapBindingsFor(null, "csoai.gspc-board/1");
  const assets = (context.env as { ASSETS?: AssetBinding })?.ASSETS;
  const regulatory = await frozenComparisonReceipt(liveScreen ? assets : undefined,
    liveScreen ? new Date().toISOString() : regulatoryCaptureAt, bindings, liveScreen);
  const screenUrl = new URL("/api/gspc", url.origin);
  if (axis) screenUrl.searchParams.set("axis", axis);
  screenUrl.searchParams.set("regulatory_check", "live");
  let publicBody: Record<string, unknown> | null = null;
  const makePublicBody = (): Record<string, unknown> => {
    const projected = redactOwnModelIdentifiers(body, ownModelIdentifiers) as Record<string, unknown>;
    projected.regulatory_context = regulatory.receipt;
    projected.regulatory_receipt_sha256 = regulatory.sha256;
    projected.regulatory_screen = {
      scope: "BOARD_PUBLICATION",
      mode: liveScreen ? "PUBLISHER_CHECK_AT_ISSUANCE" : "DATED_RELEASE_CAPTURE",
      live_url: screenUrl.toString(),
      original_axis_measurements_rerun: false,
    };
    projected.public_model_identifier_policy =
      "CSOAI-owned model names use deterministic numbered aliases in this response; source measurement cards and signed records are unchanged.";
    return projected;
  };

  // ── site attestation ────────────────────────────────────────
  // Sign the served board snapshot at the edge with the dedicated board key
  // (#board-attestation-1, provisioned as a Cloudflare secret; its public half
  // is published in did.json). This attests INTEGRITY of THIS payload as
  // published by the site — a stranger can fetch the board, fetch did.json, and
  // verify without trusting us. It is NOT the pod measurement-chain signature
  // (living_stamp, above) and claims nothing about re-running the measurement.
  // No key → no attestation field: honest absence, never a fabricated signature.
  const b64 = (context.env as { BOARD_SIGN_KEY_PKCS8_B64?: string })?.BOARD_SIGN_KEY_PKCS8_B64;
  if (b64) {
    try {
      const canonical = (o: unknown): string => {
        if (o === null || typeof o !== "object") return JSON.stringify(o);
        if (Array.isArray(o)) return "[" + o.map((v) => v === undefined ? "null" : canonical(v)).join(",") + "]";
        const r = o as Record<string, unknown>;
        // The public JSON omits undefined object values, including measured_in_lane on a filtered board.
        const keys = Object.keys(r).filter((k) => r[k] !== undefined).sort();
        return "{" + keys.map((k) => JSON.stringify(k) + ":" + canonical(r[k])).join(",") + "}";
      };
      const hex = (b: ArrayBuffer) => [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, "0")).join("");
      const der = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
      const key = await crypto.subtle.importKey("pkcs8", der, { name: "Ed25519" }, true, ["sign"]);
      const jwk = (await crypto.subtle.exportKey("jwk", key)) as JsonWebKey;

      // New living stamp: one key (DID-pinned #board-attestation-1), one signature,
      // sufficient preimage. UNMEASURED n is null. The 2026-08-18 stamp is kept
      // under `superseded` — it stays UNVERIFIABLE; this does not paint it VALID.
      const livingPreimage = {
        schema: "csoai.gspc-living/0.2",
        gold_run: "2026-08-18T03:22:16Z",
        source: "boards-v2 + gold-run-3090; axis roster of this deploy (not a live re-fetch)",
        // Own council leaders excluded here too, and uncarded external leaders dropped, so no
        // public surface of this payload — the stamp included — names a leader (or its accuracy)
        // that we cannot back: neither our own model on an axis it topped, nor an external model
        // with no signed card.
        // withPower/applyUnderpowered: the same chain as the served axes, so the stamp's separation is
        // the served one (identical to before while UNDERPOWERED is HELD; only these fields are signed).
        axes: AXES.map(excludeOwnLeader).map(dropUncardedLeader).map(applyRowsSeparation).map(applyRuleV2).map(withPower).map((a) => applyUnderpowered(a)).map((a) => ({
          axis: a.axis,
          family: a.family,
          kind: a.kind,
          status: a.status,
          n: a.status === "MEASURED" ? a.n : null,
          accuracy: a.status === "MEASURED" && typeof a.accuracy === "number" ? a.accuracy : null,
          separation: a.separation ?? null,
        })),
      };
      const livingBytes = canonical(livingPreimage);
      const livingSig = hex(await crypto.subtle.sign("Ed25519", key, new TextEncoder().encode(livingBytes)));
      (measuredOn as unknown as Record<string, unknown>).living_stamp = {
        schema: "csoai.gspc-living/0.2",
        gold_run: livingPreimage.gold_run,
        source: livingPreimage.source,
        signed: true,
        signer: "did:web:csoai.org#board-attestation-1",
        signer_anchored: true,
        alg: "Ed25519",
        signature: livingSig,
        public_key_x: jwk.x,
        preimage: livingPreimage,
        sig_input:
          "Ed25519 over the RAW UTF-8 BYTES (not a digest) of canonical JSON of the `preimage` " +
          "object only ({schema, gold_run, source, axes}). Canonical JSON: object keys sorted by " +
          "code point, recursively; no whitespace (separators ',' and ':'); non-ASCII emitted " +
          "LITERALLY as UTF-8 (ensure_ascii=False); numbers by ECMAScript Number::toString " +
          "(integral float renders 0, not 0.0). Envelope fields (signature, public_key_x, " +
          "sig_input, signer, signed, signer_anchored, alg, verification_state, verifiable, " +
          "superseded, tracked_as, verify) are NOT in the preimage.",
        sig_input_ensure_ascii: false,
        sig_input_is_digest: false,
        verification_state: "SIGNED",
        verifiable: true,
        verify:
          "fetch https://csoai.org/.well-known/did.json → #board-attestation-1 → Ed25519-verify " +
          "`signature` over the raw UTF-8 bytes of canonical(`preimage`), ensure_ascii=False",
        superseded: MEASURED_ON.living_stamp,
        tracked_as: "/api/corrections C-2026-0826-08",
      };

      publicBody = makePublicBody();
      const signedBytes = canonical(publicBody); // redacted served body WITHOUT site_attestation
      const sig = hex(await crypto.subtle.sign("Ed25519", key, new TextEncoder().encode(signedBytes)));
      publicBody.site_attestation = {
        attests: "integrity of this board snapshot as published by the site (NOT a re-measurement)",
        signer: "did:web:csoai.org#board-attestation-1",
        alg: "Ed25519",
        sig,
        // The public key is echoed for transparency, but a stranger anchors trust
        // on the SAME key as published independently in /.well-known/did.json — the
        // payload never vouches for its own key.
        public_key_x: jwk.x,
        // BE EXACT ABOUT THE BYTES. "canonical JSON" alone is not a preimage rule:
        // an implementer's first reading in a Python-flavoured estate is
        // json.dumps(sort_keys=True, separators=(',',':')), whose default is
        // ensure_ascii=True — and that FAILS here, because this payload carries 81
        // non-ASCII code points (· × – — → ≥) and the signer emits them literally.
        // The two readings differ by ~256 bytes, so a correct implementer reports a
        // bad signature on a good artefact (outside audit A2, 2026-08-26). The bytes
        // are not changed to suit the description; the description is made exact.
        //
        // NOTE THE CARDS ARE DIFFERENT AND MUST STAY DIFFERENT. The 150 measurement
        // cards under /signed/cards/ were minted with ensure_ascii=TRUE (each card
        // states so in its own `preimage` field), and their ids are SHA-256 over
        // exactly those bytes. This board is signed with ensure_ascii=FALSE. Neither
        // can be "harmonised" to the other without invalidating signatures over bytes
        // that already exist, so both rules are stated wherever each is published.
        sig_input:
          "Ed25519 over the RAW UTF-8 BYTES (not a digest) of canonical JSON of this payload " +
          "with the site_attestation field removed. Canonical JSON here means: object keys " +
          "sorted by code point, recursively; no whitespace (separators ',' and ':'); non-ASCII " +
          "emitted LITERALLY as UTF-8, never as \\uXXXX escapes (Python ensure_ascii=FALSE — " +
          "ensure_ascii=True is the wrong reading and will fail, this payload contains non-ASCII " +
          "characters); numbers serialised by ECMAScript Number::toString, so an integral float " +
          "renders 0, not 0.0. This is NOT the rule used by the signed measurement cards under " +
          "/signed/cards/, which were minted with ensure_ascii=TRUE and whose ids are SHA-256 " +
          "over those bytes — see /signed/HOW-TO-VERIFY.md. The two are deliberately different " +
          "and are each signed over the bytes they were signed over.",
        sig_input_ensure_ascii: false,
        sig_input_is_digest: false,
        verify: "fetch /.well-known/did.json → #board-attestation-1 public key → verify sig over the raw UTF-8 bytes of canonical(payload minus site_attestation), with ensure_ascii=False as specified in sig_input",
      };
    } catch {
      // A provisioned-but-broken key must not degrade to a fake pass: omit the
      // field and surface the operational fault in the payload instead.
      publicBody = publicBody ?? makePublicBody();
      publicBody.site_attestation = { error: "board signing key present but unusable — operations must fix; no signature emitted" };
    }
  }

  publicBody = publicBody ?? makePublicBody();
  const response = new Response(JSON.stringify(publicBody, null, 2), {
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": liveScreen ? "no-store" : "public, max-age=300",
      "access-control-allow-origin": "*",
    },
  });
  // Populate the edge cache without making the caller wait for it.
  if (!liveScreen) context.waitUntil(cache.put(cacheKey, response.clone()));
  return response;
};

// HEAD answers what GET answers, with no body (functions/api/_head.ts); without it a HEAD falls
// through to a 404. Ratchet: functions/api/_head.coverage.test.ts.
export const onRequestHead = headFromGet(onRequestGet);
