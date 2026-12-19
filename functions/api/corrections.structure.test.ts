/**
 * The machine-readable fields of the corrections ledger hold together, and do not shrink.
 *
 * functions/_lib/corrections-structure.ts says what each field means. This test holds the served
 * ledger to it: every old_values has its new_values, at least one old value pairs with a new one,
 * every supersedes_text link points at a real, earlier entry that points back, and every entry
 * dated after VALUES_REQUIRED_AFTER carries values or says in words why it has none.
 *
 * The floor below is the coverage on 2026-12-19 (97 entries, 6 with values, 21 pairs, 1 link).
 * It may rise; it may not fall, so structured values cannot be dropped from an entry unnoticed.
 * Nothing here backfills an older entry.
 */
import { describe, expect, it } from "vitest";
import { LEDGER } from "./corrections";
import {
  VALUES_REQUIRED_AFTER,
  fieldOfOldKey,
  ledgerStructureProblems,
  pairValues,
  structureCoverage,
  type StructureEntry,
} from "../_lib/corrections-structure";

const entries = (LEDGER as unknown as { corrections: StructureEntry[] }).corrections;

const FLOOR = { with_old_and_new_values: 6, value_pairs: 21, with_supersedes_text: 1 };

describe("corrections ledger structured fields", () => {
  it("has no structural problems", () => {
    expect(ledgerStructureProblems(entries)).toEqual([]);
  });

  it("keeps at least the structured coverage it had on 2026-12-19", () => {
    const c = structureCoverage(entries);
    expect(c.with_old_and_new_values).toBeGreaterThanOrEqual(FLOOR.with_old_and_new_values);
    expect(c.value_pairs).toBeGreaterThanOrEqual(FLOOR.value_pairs);
    expect(c.with_supersedes_text).toBeGreaterThanOrEqual(FLOOR.with_supersedes_text);
  });
});

describe("corrections-structure rules", () => {
  const base = (over: Partial<StructureEntry>): StructureEntry => ({ id: "C-T-1", date: "2026-10-01", ...over });
  const check = (...es: StructureEntry[]) => ledgerStructureProblems(es);

  it("strips the quoted marker to pair old and new", () => {
    expect(fieldOfOldKey("site footer (quoted, not claimed)")).toBe("site footer");
    expect(fieldOfOldKey("x.body (status sentence, quoted, not claimed)")).toBe("x.body (status sentence)");
    const p = pairValues(base({
      old_values: { "a (quoted, not claimed)": "was", "b (quoted, not claimed)": "gone" },
      new_values: { a: "is", c: "added" },
    }));
    expect(p.pairs).toEqual([{ field: "a", old_key: "a (quoted, not claimed)", old: "was", new: "is" }]);
    expect(p.old_only).toEqual(["b (quoted, not claimed)"]);
    expect(p.new_only).toEqual(["c"]);
  });

  it("refuses old_values without new_values, and values that never pair", () => {
    expect(check(base({ old_values: { a: "x" } }))).toContain("C-T-1: has old_values without new_values");
    expect(check(base({ old_values: { a: "x" }, new_values: { b: "y" } }))).toContain(
      "C-T-1: no old value pairs with a new value",
    );
    expect(check(base({ old_values: { a: { nested: 1 } }, new_values: { a: "y" } }))[0]).toMatch(/not a string/);
  });

  it("requires a supersedes link to name a real, earlier entry that names it back", () => {
    const sha = "a".repeat(64);
    const older = base({ id: "C-T-0", date: "2026-09-01", what_was_wrong: "text", text_superseded_by: "C-T-1" });
    const newer = base({ supersedes_text: { id: "C-T-0", field: "what_was_wrong", original_sha256: sha } });
    expect(check(older, newer)).toEqual([]);
    expect(check(base({ supersedes_text: { id: "C-NONE", field: "x", original_sha256: sha } }))).toContain(
      "C-T-1: supersedes_text.id C-NONE is not in the ledger",
    );
    const oneWay = { ...older, text_superseded_by: undefined };
    expect(check(oneWay, newer)).toContain("C-T-1: C-T-0 does not name it in text_superseded_by");
    const later = { ...older, date: "2026-12-01" };
    expect(check(later, newer)).toContain("C-T-1: supersedes C-T-0, which is dated later");
  });

  it(`asks entries dated after ${VALUES_REQUIRED_AFTER} for values or a reason`, () => {
    const after = "2026-12-20";
    expect(check(base({ date: after }))[0]).toMatch(/needs old_values and new_values, or values_not_applicable/);
    expect(check(base({ date: after, values_not_applicable: "a process change; no published text or number moved" }))).toEqual([]);
    expect(check(base({ date: after, old_values: { a: "x" }, new_values: { a: "y" } }))).toEqual([]);
    expect(check(base({ date: VALUES_REQUIRED_AFTER }))).toEqual([]);
    expect(check(base({ date: after, values_not_applicable: " " }))).toContain(
      "C-T-1: values_not_applicable must be a reason in words",
    );
  });
});
