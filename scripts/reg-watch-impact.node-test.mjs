import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { compareProvisionEvidence } from "./reg-watch-impact.mjs";

const json = path => JSON.parse(readFileSync(new URL("../public/" + path, import.meta.url)));
const manifest = json("interop/frozen-provision-hashes.json");
const coverage = json("mechanism/coverage.json");
const routeMap = json("mechanism/capsule-provision-map.json");
const sidecar = json("mechanism/capsule-provision-bindings.json");
const event = { schema: "csoai.provision-change-event/0.1", scope: "CELLAR_RELATIONS",
  celex: "32024R1689", detected_at: "2026-11-29T00:00:00Z", confirmations: 2 };
const common = { manifest, coverage, routeMap, sidecar, event,
  capped: new Set(coverage.corpus.source_texts.texts_at_frozen_cap) };
const article = (number, hash) => ({ provision_id: "32024R1689:" + number,
  provision_sha256: hash, normaliser_version: manifest.normaliser_version });

test("a watcher event routes every frozen provision even with no replacement text", () => {
  const report = compareProvisionEvidence({ ...common, rows: [] });
  assert.equal(report.provisions.length, 126);
  assert.equal(report.review_state, "HOLD_CURRENT_REGULATORY_CLAIM");
  assert.ok(report.provisions.every(row => row.state === "CANDIDATE_UNAVAILABLE"));
  const art50 = report.provisions.find(row => row.provision_id === "32024R1689:50");
  assert.deepEqual(art50.predicate_routes.map(p => p.predicate), ["art50-marking-evidence"]);
});

test("a candidate distinguishes changed, newly seen, capped and absent references", () => {
  const report = compareProvisionEvidence({ ...common, rows: [
    article(50, "a".repeat(64)), article("1a", "b".repeat(64)), article(3, manifest.anchors["32024R1689:3"])
  ] });
  const find = number => report.provisions.find(row => row.provision_id === "32024R1689:" + number).state;
  assert.equal(find(50), "DIGEST_CHANGED");
  assert.equal(find("1a"), "NEW_REFERENCE");
  assert.equal(find(3), "MATCHED_CAPPED_TEXT");
  assert.equal(find(4), "MISSING_FROM_CANDIDATE");
  assert.equal(report.review_state, "HOLD_CURRENT_REGULATORY_CLAIM");
});

test("an unconfirmed event or duplicate article cannot produce a review outcome", () => {
  assert.throws(() => compareProvisionEvidence({ ...common, rows: [], event: { ...event, confirmations: 1 } }));
  assert.throws(() => compareProvisionEvidence({ ...common, rows: [article(50, "a".repeat(64)), article(50, "b".repeat(64))] }));
});
