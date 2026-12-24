/**
 * corrections-structure — the machine-readable side of a /api/corrections entry.
 *
 * WHY. An entry tells a reader in prose what was wrong and what changed. A program that wants to
 * answer "what does this field say now, and what did it say before this correction?" needs the
 * values themselves. Of the 97 entries served on 2026-12-18, 6 carry old_values and new_values
 * (21 old values pair with a new one) and 1 carries a supersedes_text link; the rest are prose
 * only. A reader that trusts a CURRENT or SUPERSEDED label will repeat whatever the label says,
 * so the values and the links are worth publishing only if something checks them. This file is
 * that check.
 *
 * WHAT IT READS. Three optional fields, all already in use:
 *   old_values / new_values  objects keyed by the place the text or number appears. An old key may
 *                            end "(quoted, not claimed)" or "(…, quoted, not claimed)": the quoted
 *                            text is reproduced, not asserted. pairValues() strips that marker to
 *                            pair an old value with its new one and reports what does not pair.
 *   supersedes_text          {id, field, original_sha256}: this entry replaces the text of one field
 *                            of an earlier entry, whose original is recorded only by its digest.
 *   text_superseded_by       the id of the entry that replaced some of this entry's text.
 * And one new optional field, for entries dated after VALUES_REQUIRED_AFTER:
 *   values_not_applicable    a reason, when a correction changed no quotable text or number.
 *
 * WHAT IT DOES NOT DO. It never fills in a value. Entries dated on or before VALUES_REQUIRED_AFTER
 * are not required to carry values and are never backfilled here; a value that was not recorded
 * when the correction was made is not recorded now. Nothing in the served or signed ledger changes.
 */

/** Entries dated after this day must carry old_values and new_values, or values_not_applicable. */
export const VALUES_REQUIRED_AFTER = "2026-12-19";

const HEX64 = /^[0-9a-f]{64}$/;
const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;

export type Scalar = string | number | boolean | null;

export interface StructureEntry {
  id: string;
  date?: unknown;
  old_values?: unknown;
  new_values?: unknown;
  supersedes_text?: unknown;
  text_superseded_by?: unknown;
  values_not_applicable?: unknown;
  [k: string]: unknown;
}

export interface ValuePair {
  field: string;
  old_key: string;
  old: Scalar;
  new: Scalar;
}

export interface PairedValues {
  pairs: ValuePair[];
  old_only: string[];
  new_only: string[];
}

const isPlainObject = (v: unknown): v is Record<string, unknown> =>
  v !== null && typeof v === "object" && !Array.isArray(v);

const isScalar = (v: unknown): v is Scalar =>
  v === null || typeof v === "string" || typeof v === "number" || typeof v === "boolean";

/** The field name an old key refers to, with the "quoted, not claimed" marker removed. */
export function fieldOfOldKey(key: string): string {
  if (/ \(quoted, not claimed\)$/.test(key)) return key.replace(/ \(quoted, not claimed\)$/, "");
  if (/, quoted, not claimed\)$/.test(key)) return key.replace(/, quoted, not claimed\)$/, ")");
  return key;
}

/** Pair each old value with the new value for the same field. Unpaired keys are listed, not guessed. */
export function pairValues(e: StructureEntry): PairedValues {
  const oldV = isPlainObject(e.old_values) ? e.old_values : {};
  const newV = isPlainObject(e.new_values) ? e.new_values : {};
  const newKeys = new Set(Object.keys(newV));
  const pairs: ValuePair[] = [];
  const old_only: string[] = [];
  const used = new Set<string>();
  for (const [oldKey, oldVal] of Object.entries(oldV)) {
    const field = fieldOfOldKey(oldKey);
    if (newKeys.has(field) && !used.has(field)) {
      used.add(field);
      pairs.push({ field, old_key: oldKey, old: oldVal as Scalar, new: newV[field] as Scalar });
    } else {
      old_only.push(oldKey);
    }
  }
  const new_only = [...newKeys].filter((k) => !used.has(k));
  return { pairs, old_only, new_only };
}

/** Everything wrong with one entry's structured fields. An empty list means it passes. */
export function structureProblems(e: StructureEntry, byId: Map<string, StructureEntry>): string[] {
  const p: string[] = [];
  const hasOld = e.old_values !== undefined;
  const hasNew = e.new_values !== undefined;

  if (hasOld !== hasNew) p.push(`${e.id}: has ${hasOld ? "old_values" : "new_values"} without ${hasOld ? "new_values" : "old_values"}`);
  for (const [name, v] of [["old_values", e.old_values], ["new_values", e.new_values]] as const) {
    if (v === undefined) continue;
    if (!isPlainObject(v)) { p.push(`${e.id}: ${name} is not an object`); continue; }
    if (Object.keys(v).length === 0) p.push(`${e.id}: ${name} is empty`);
    for (const [k, val] of Object.entries(v)) {
      if (!k.trim()) p.push(`${e.id}: ${name} has an empty key`);
      if (!isScalar(val)) p.push(`${e.id}: ${name}[${k}] is not a string, number, boolean or null`);
      if (typeof val === "string" && !val.trim()) p.push(`${e.id}: ${name}[${k}] is an empty string`);
    }
  }
  if (hasOld && hasNew && isPlainObject(e.old_values) && isPlainObject(e.new_values)) {
    const { pairs } = pairValues(e);
    if (pairs.length === 0) p.push(`${e.id}: no old value pairs with a new value`);
  }

  if (e.supersedes_text !== undefined) {
    const s = e.supersedes_text;
    if (!isPlainObject(s)) p.push(`${e.id}: supersedes_text is not an object`);
    else {
      const target = typeof s.id === "string" ? byId.get(s.id) : undefined;
      if (typeof s.id !== "string") p.push(`${e.id}: supersedes_text.id is missing`);
      else if (s.id === e.id) p.push(`${e.id}: supersedes_text names itself`);
      else if (!target) p.push(`${e.id}: supersedes_text.id ${s.id} is not in the ledger`);
      if (typeof s.field !== "string" || !s.field) p.push(`${e.id}: supersedes_text.field is missing`);
      else if (target && !(s.field in target)) p.push(`${e.id}: ${s.id} has no field ${s.field}`);
      if (typeof s.original_sha256 !== "string" || !HEX64.test(s.original_sha256))
        p.push(`${e.id}: supersedes_text.original_sha256 is not 64 lowercase hex characters`);
      if (target && typeof target.date === "string" && typeof e.date === "string" && target.date > e.date)
        p.push(`${e.id}: supersedes ${s.id}, which is dated later`);
      if (target && target.text_superseded_by !== e.id)
        p.push(`${e.id}: ${s.id} does not name it in text_superseded_by`);
    }
  }

  if (e.text_superseded_by !== undefined) {
    const by = typeof e.text_superseded_by === "string" ? byId.get(e.text_superseded_by) : undefined;
    if (!by) p.push(`${e.id}: text_superseded_by ${String(e.text_superseded_by)} is not in the ledger`);
    else if (!isPlainObject(by.supersedes_text) || by.supersedes_text.id !== e.id)
      p.push(`${e.id}: ${by.id} does not name it in supersedes_text`);
  }

  if (e.values_not_applicable !== undefined) {
    if (typeof e.values_not_applicable !== "string" || !e.values_not_applicable.trim())
      p.push(`${e.id}: values_not_applicable must be a reason in words`);
    if (hasOld || hasNew) p.push(`${e.id}: carries values and values_not_applicable together`);
  }

  if (typeof e.date === "string" && ISO_DATE.test(e.date) && e.date > VALUES_REQUIRED_AFTER) {
    if (!(hasOld && hasNew) && e.values_not_applicable === undefined)
      p.push(`${e.id}: dated after ${VALUES_REQUIRED_AFTER}, so it needs old_values and new_values, or values_not_applicable`);
  }
  return p;
}

export function ledgerStructureProblems(entries: StructureEntry[]): string[] {
  const byId = new Map(entries.map((e) => [e.id, e] as const));
  const dup = entries.length - byId.size;
  const out = entries.flatMap((e) => structureProblems(e, byId));
  if (dup) out.unshift(`${dup} duplicate id(s) in the ledger`);
  return out;
}

/** Counts for the report. Computed from the ledger as it stands; nothing is stored. */
export function structureCoverage(entries: StructureEntry[]) {
  const withValues = entries.filter((e) => e.old_values !== undefined && e.new_values !== undefined);
  const paired = withValues.map((e) => ({ id: e.id, ...pairValues(e) }));
  return {
    entries: entries.length,
    with_old_and_new_values: withValues.length,
    value_pairs: paired.reduce((n, x) => n + x.pairs.length, 0),
    unpaired_old_keys: paired.reduce((n, x) => n + x.old_only.length, 0),
    unpaired_new_keys: paired.reduce((n, x) => n + x.new_only.length, 0),
    with_supersedes_text: entries.filter((e) => e.supersedes_text !== undefined).length,
    with_text_superseded_by: entries.filter((e) => e.text_superseded_by !== undefined).length,
    with_values_not_applicable: entries.filter((e) => e.values_not_applicable !== undefined).length,
    prose_only: entries.length - withValues.length - entries.filter((e) => e.values_not_applicable !== undefined).length,
    values_required_after: VALUES_REQUIRED_AFTER,
    per_entry: paired.map((x) => ({
      id: x.id,
      pairs: x.pairs.length,
      old_only: x.old_only,
      new_only: x.new_only,
    })),
  };
}
