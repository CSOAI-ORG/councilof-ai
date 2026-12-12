/**
 * The land step names the dated census artifact from the artifact, not from the clock.
 *
 * On 10 and 11 Dec 2026 loops-distribution measured for ~20 min across midnight UTC, the producer
 * wrote distribution-2026-12-10.json / -11.json (its START date), and the land step rebuilt the
 * name with `date -u +%Y-%m-%d` after midnight, looked for -11 / -12 and halted. The census went
 * stale past its own 48 h policy and the public figures were withheld. The helper under test
 * derives the basename by the producer's own rule from `measurement_started`.
 *
 * The producer is RUN here (`--registries ""` measures nothing, so no request is made) and the
 * helper's answer is checked against the file it actually wrote: a text match on either side would
 * pass while the rule drifted.
 */
import { describe, expect, it } from "vitest";
import { spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { datedBasename } from "./distribution-dated-name.mjs";

const ROOT = resolve(__dirname, "..");
const HELPER = "scripts/distribution-dated-name.mjs";
const WORKFLOW = ".github/workflows/loops-distribution.yml";
const opts = { cwd: ROOT, encoding: "utf8" as const, timeout: 60_000 };

describe("scripts/distribution-dated-name.mjs", () => {
  it("names the 11 Dec 2026 artifact by its start date, not by the as_of after midnight", () => {
    // Field values from the failed run's own artifact: started 23:58Z on the 11th, finished 00:20Z on the 12th.
    expect(datedBasename({ measurement_started: "2026-12-11T23:58:55Z", as_of: "2026-12-12T00:20:39Z" })).toBe(
      "distribution-2026-12-11.json",
    );
  });

  it("refuses to invent a date when measurement_started is missing or not ISO", () => {
    expect(() => datedBasename({ as_of: "2026-12-12T00:20:39Z" })).toThrow(/measurement_started/);
    expect(() => datedBasename({ measurement_started: "2026-12-11" })).toThrow(/measurement_started/);
    const dir = mkdtempSync(join(tmpdir(), "distribution-dated-"));
    try {
      writeFileSync(join(dir, "distribution-latest.json"), JSON.stringify({ as_of: "2026-12-12T00:20:39Z" }));
      const r = spawnSync("node", [HELPER, join(dir, "distribution-latest.json")], opts);
      expect(r.status).toBe(1);
      expect(r.stdout).toBe("");
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  });

  it("agrees with the dated file scripts/distribution-measure.py actually writes", () => {
    const dir = mkdtempSync(join(tmpdir(), "distribution-dated-"));
    try {
      writeFileSync(join(dir, "list.json"), "{}");
      const census = spawnSync(
        "python3",
        ["-I", "-B", "scripts/distribution-measure.py", "--now", "--list", join(dir, "list.json"), "--out-dir", dir, "--registries", ""],
        opts,
      );
      expect(census.status, census.stderr).toBe(0);
      const wrote = census.stdout.match(/^WROTE .*\/(distribution-\d{4}-\d{2}-\d{2}\.json)$/m)?.[1];
      expect(wrote).toBeTruthy();
      const r = spawnSync("node", [HELPER, join(dir, "distribution-latest.json")], opts);
      expect(r.status, r.stderr).toBe(0);
      expect(r.stdout.trim()).toBe(wrote);
      expect(existsSync(join(dir, r.stdout.trim()))).toBe(true);
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  });

  it("is what the loops-distribution land step uses, and the clock is not", () => {
    const text = readFileSync(join(ROOT, WORKFLOW), "utf8");
    expect(text).toContain('DATED="$(node scripts/distribution-dated-name.mjs out/distribution/distribution-latest.json)"');
    expect(text).not.toMatch(/DATED="distribution-\$\(date/);
    // The latest artifact must be checked before it is read for the name.
    expect(text.indexOf('test -s "out/distribution/distribution-latest.json"')).toBeLessThan(text.indexOf("DATED="));
  });
});
