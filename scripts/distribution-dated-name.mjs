#!/usr/bin/env node
// Name the dated census artifact from the artifact itself, not from the clock.
//
// scripts/distribution-measure.py writes two files: distribution-latest.json and
// distribution-<YYYY-MM-DD>.json, where the date is the measurement's own START
// (`started.strftime('%Y-%m-%d')`, also written into the document as
// `measurement_started`). The loops-distribution workflow used to rebuild that name
// with `date -u +%Y-%m-%d` in a LATER step. A census takes about twenty minutes, and
// the scheduled run has been starting near midnight UTC, so on 10 and 11 Dec 2026 the
// producer wrote distribution-2026-12-10.json / -11.json and the land step looked for
// -11 / -12, halted ("HALT: no dated artifact"), and the public census went stale past
// its own 48 h policy; /api/momentum and the site footer withheld the registry figures.
//
// This prints the dated basename the producer actually wrote, derived by the producer's
// rule from the latest artifact's `measurement_started`. It reads one local file and
// never invents a date: a missing or malformed field exits non-zero.
import { readFileSync } from "node:fs";

export function datedBasename(doc) {
  const started = doc?.measurement_started;
  const m = typeof started === "string" ? /^(\d{4}-\d{2}-\d{2})T\d{2}:\d{2}:\d{2}Z$/.exec(started) : null;
  if (!m) throw new Error("distribution-latest.json carries no ISO measurement_started; refusing to invent a date");
  return `distribution-${m[1]}.json`;
}

if (process.argv[1] && import.meta.url === new URL(`file://${process.argv[1]}`).href) {
  const path = process.argv[2];
  if (!path) {
    console.error("usage: node scripts/distribution-dated-name.mjs <path/to/distribution-latest.json>");
    process.exit(2);
  }
  try {
    process.stdout.write(datedBasename(JSON.parse(readFileSync(path, "utf8"))) + "\n");
  } catch (e) {
    console.error(String(e?.message ?? e));
    process.exit(1);
  }
}
