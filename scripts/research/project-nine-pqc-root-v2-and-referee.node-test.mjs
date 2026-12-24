import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "../..");

test("verify workbench and project-nine pqc referee note stay air-gap safe and within doctrine", () => {
  const wb = fs.readFileSync(path.join(ROOT, "public/verify/workbench/index.html"), "utf8");
  const note = fs.readFileSync(path.join(ROOT, "public/notes/project-nine-pqc-root-v2-and-referee-2026-12/index.html"), "utf8");
  assert.ok(wb.includes("We measure; we never certify, and verification is free forever."));
  assert.ok(!/<(script|link)\b[^>]+https?:\/\//i.test(wb), "workbench must load zero external CDN scripts/styles");
  assert.ok(note.includes("1,553 B"));
  assert.ok(note.includes("0.000061"));
});
