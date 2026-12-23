import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const html = readFileSync(new URL("../../public/state-of-measurement/index.html", import.meta.url), "utf8");

test("state-of-measurement static page is non-executable HTML5 with accessibility landmarks", () => {
  assert.match(html, /^<!doctype html>/i);
  assert.match(html, /<main id="main">/);
  assert.match(html, /<a class="skip" href="#main">/);
  assert.match(html, /prefers-reduced-motion/);
  assert.doesNotMatch(html, /<script\b|<form\b|localStorage|sessionStorage/i);
});

test("state-of-measurement links all three merged #5643 corpus artefacts and states doctrine boundary", () => {
  assert.ok(html.includes("state-of-measurement-2026-evidence-handoffs.md"));
  assert.ok(html.includes("evidence-handoff-matched-pairs.v0.1.json"));
  assert.ok(html.includes("evidence-handoff-practice.ipynb"));
  assert.match(html, /We measure; we never certify, and verification is free forever/);
});
