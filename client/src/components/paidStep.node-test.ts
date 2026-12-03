import assert from "node:assert/strict";
import test from "node:test";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { PAID_STEP_COMMISSION, PAID_STEP_FEED, PAID_STEP_HREF, PAID_STEP_LINE } from "./paidStep.ts";

const here = dirname(fileURLToPath(import.meta.url));

test("names the live catalog and feed door, never a price", () => {
  assert.equal(PAID_STEP_HREF, "/api/x402");
  assert.equal(PAID_STEP_FEED, "/api/signed-data-feed?feed=1");
  assert.equal(PAID_STEP_COMMISSION, "/api/request-attestation");
  assert.match(PAID_STEP_LINE.toLowerCase(), /verification is free/);
  assert.match(PAID_STEP_LINE, /commission_card/);
  assert.equal(/\$/.test(PAID_STEP_LINE), false);
});

test("the global footer no longer carries the paid-step line (site audit 2026-12-01, P0-6)", () => {
  const src = readFileSync(join(here, "Footer.tsx"), "utf8");
  assert.doesNotMatch(src, /from ['"]\.\/paidStep['"]/);
  assert.doesNotMatch(src, /data-paid-step/);
});
