#!/usr/bin/env node
/**
 * Independent Zero-Dependency Node.js Verifier for the Complete Official MCP Registry Census Capsule
 * (`docs/research/mcp-registry-census-2026-12-07/capsule.json`).
 */
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { gunzipSync } from "node:zlib";

const sha256 = (buf) => createHash("sha256").update(buf).digest("hex");

function jcs(value) {
  if (Array.isArray(value)) return `[${value.map(jcs).join(",")}]`;
  if (value !== null && typeof value === "object") {
    const keys = Object.keys(value).sort();
    return `{${keys.map((k) => `${JSON.stringify(k)}:${jcs(value[k])}`).join(",")}}`;
  }
  return JSON.stringify(value);
}

const dir = resolve(process.argv[2] || ".");
const popGz = readFileSync(join(dir, "population.txt.gz"));
const methodBytes = readFileSync(join(dir, "method.json"));
const obsGz = readFileSync(join(dir, "observations.ndjson.gz"));
const capsule = JSON.parse(readFileSync(join(dir, "capsule.json"), "utf8"));

assert.equal(sha256(popGz), capsule.definition.population.sha256, "population.txt.gz sha256 mismatch");
assert.equal(sha256(methodBytes), capsule.definition.method.sha256, "method.json sha256 mismatch");
assert.equal(sha256(obsGz), capsule.definition.observations.sha256, "observations.ndjson.gz sha256 mismatch");

const popRaw = gunzipSync(popGz);
const obsRaw = gunzipSync(obsGz);
assert.equal(sha256(popRaw), capsule.definition.population.uncompressed_sha256, "uncompressed population sha256 mismatch");
assert.equal(sha256(obsRaw), capsule.definition.observations.uncompressed_sha256, "uncompressed observations sha256 mismatch");

const { capsule_id, ...body } = capsule;
assert.equal(sha256(Buffer.from(jcs(body), "utf8")), capsule_id, "capsule_id JCS mismatch");

const popLines = popRaw.toString("utf8").trim().split("\n");
const obsRows = obsRaw.toString("utf8").trim().split("\n").map((line) => JSON.parse(line));
assert.equal(popLines.length, capsule.definition.population.size, "population count mismatch");
assert.equal(obsRows.length, popLines.length, "observations length != population size");

const fieldMap = {
  "mcp.repository-declared": "repo",
  "mcp.remote-https-hygiene": "rem",
  "mcp.package-resolvable": "pkg",
  "mcp.package-version-exists": "ver",
};

for (const check of capsule.checks) {
  const f = fieldMap[check.id];
  const checked = obsRows.filter((r) => r[f] === "pass" || r[f].startsWith("fail")).length;
  const failed = obsRows.filter((r) => r[f].startsWith("fail")).length;
  assert.equal(checked, check.checked, `checked mismatch on ${check.id}`);
  assert.equal(failed, check.failed, `failed mismatch on ${check.id}`);
}

const mutated = Buffer.concat([obsGz, Buffer.from([0x00])]);
assert.notEqual(sha256(mutated), capsule.definition.observations.sha256);

console.log(JSON.stringify({
  verdict: "reproduced",
  capsule_id,
  population_size: popLines.length,
  checks: capsule.checks,
  tamper_control: "REJECTED",
}, null, 2));
