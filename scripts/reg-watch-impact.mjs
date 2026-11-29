#!/usr/bin/env node
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../", import.meta.url));
const read = path => readFileSync(resolve(root, path));
const json = path => JSON.parse(read(path));
const sha = bytes => createHash("sha256").update(bytes).digest("hex");
const hex = /^[a-f0-9]{64}$/;
const celexPattern = /^3\d{4}[A-Z]\d{4}$/;

export function compareProvisionEvidence({ manifest, capped, rows, event, coverage, routeMap, sidecar }) {
  const celex = event.celex;
  if (event.schema !== "csoai.provision-change-event/0.1" || event.scope !== "CELLAR_RELATIONS" ||
      !celexPattern.test(celex) || event.confirmations !== 2 || !Number.isFinite(Date.parse(event.detected_at))) {
    throw new Error("A confirmed Cellar event is required");
  }
  if (coverage.corpus.corpus_root !== manifest.corpus_root || routeMap.corpus_root !== manifest.corpus_root ||
      sidecar.generated_from.manifest.corpus_root !== manifest.corpus_root) throw Error("Corpus roots disagree");
  const prefix = celex + ":";
  const old = new Map(Object.entries(manifest.anchors).filter(([id]) => id.startsWith(prefix)));
  if (!old.size || [...old.values()].some(hash => !hex.test(hash))) throw Error("Missing verified baseline");
  const successor = new Map();
  for (const row of rows) {
    if (typeof row.provision_id !== "string" || !row.provision_id.startsWith(prefix)) continue;
    if (successor.has(row.provision_id)) throw Error("Duplicate candidate provision");
    successor.set(row.provision_id, row);
  }

  if (rows.length && !successor.size) throw Error("Candidate has no rows for the affected instrument");

  const impacts = [...new Set([...old.keys(), ...successor.keys()])].sort().map(id => {
    const previous = old.get(id);
    const current = successor.get(id);
    const comparable = current?.normaliser_version === manifest.normaliser_version && hex.test(current.provision_sha256);
    let state;
    if (!current) state = rows.length ? "MISSING_FROM_CANDIDATE" : "CANDIDATE_UNAVAILABLE";
    else if (!comparable) state = "UNCOMPARABLE";
    else if (!previous) state = "NEW_REFERENCE";
    else if (current.provision_sha256 !== previous) state = "DIGEST_CHANGED";
    else state = capped.has(id) ? "MATCHED_CAPPED_TEXT" : "DIGEST_MATCHED";

    const evidence = coverage.provisions_touched.find(row => row.provision_id === id);
    const routes = routeMap.mappings.filter(row => row.provision_id === id);
    const capsule_batches = sidecar.batches.flatMap(batch => {
      const count = batch.bindings.filter(binding => binding.provisions.some(p => p.provision_id === id)).length;
      return count ? [{ batch: batch.batch, sidecar_links: count }] : [];
    });

    return { provision_id: id, state, previous_sha256: previous ?? null,
      candidate_sha256: comparable ? current.provision_sha256 : null,
      baseline_text_capped: capped.has(id),
      related_axes: evidence?.related_axes ?? [],
      crosswalk_rows: evidence?.crosswalk_rows ?? [],
      predicate_routes: routes.map(route => ({ predicate: route.predicate, kind: route.kind, scope: route.scope })),
      capsule_batches };
  });

  return {
    schema: "csoai.regulatory-impact-review/0.1",
    source_event: { celex, detected_at: event.detected_at, added_references: event.added_references ?? [],
      removed_references: event.removed_references ?? [] },
    baseline_root: manifest.corpus_root,
    review_state: "HOLD_CURRENT_REGULATORY_CLAIM",
    reason: "A confirmed source event requires a current, reviewed official version and a scoped applicability decision.",
    provisions: impacts,
  };
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const [eventPath, candidatePath] = process.argv.slice(2);
  if (!eventPath) throw Error("Usage: node scripts/reg-watch-impact.mjs EVENT_JSON [CANDIDATE_JSONL]");
  const candidate = candidatePath ? read(candidatePath) : null;
  const coverage = json("public/mechanism/coverage.json");
  const core = compareProvisionEvidence({
    event: json(eventPath),
    rows: candidate ? candidate.toString("utf8").split("\n").filter(line => line.trim()).map(line => JSON.parse(line)) : [],
    manifest: json("public/interop/frozen-provision-hashes.json"),
    capped: new Set(coverage.corpus.source_texts.texts_at_frozen_cap),
    coverage,
    routeMap: json("public/mechanism/capsule-provision-map.json"),
    sidecar: json("public/mechanism/capsule-provision-bindings.json"),
  });
  console.log(JSON.stringify({ ...core, candidate_sha256: candidate ? sha(candidate) : null }, null, 2));
}
