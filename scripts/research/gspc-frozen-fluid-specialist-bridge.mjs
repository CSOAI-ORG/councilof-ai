#!/usr/bin/env node
/**
 * GSPC Frozen-to-Fluid specialist reconciliation (report-only, unsigned).
 *
 * Reuses the canonical 34-axis specialist registry and its generated audit index.
 * The 2026-10-29 SAFE signal is historical (33 axes): record missing coverage,
 * never silently reinterpret it as a current 34-axis watch.
 *
 * Optional source observations are caller-owned, synthetic or rights-cleared
 * fixtures. This is NOT the canonical csoai.evidence-event ledger, a watcher,
 * a measurement producer, an authorised action, a signature, or certification.
 */
import { readFileSync, realpathSync } from "node:fs";
import { createHash } from "node:crypto";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "../..");
const SHA = /^[a-f0-9]{64}$/i;
const OBS_SCHEMA = "csoai.gspc-fluid-observation-fixture/0.1";
const REPORT_SCHEMA = "csoai.gspc-fluid-specialist-projection/0.1";

function uniqueRows(rows, field, label) {
  if (!Array.isArray(rows)) throw new Error(label + ": expected array");
  const seen = new Set();
  for (const row of rows) {
    const value = row?.[field];
    if (typeof value !== "string" || !value) throw new Error(label + ": invalid " + field);
    if (seen.has(value)) throw new Error(label + ": duplicate " + value);
    seen.add(value);
  }
  return seen;
}
const setDifference = (a, b) => [...a].filter(x => !b.has(x)).sort();

export function reconcileSpecialists(registry, index, historic) {
  if (registry?.schema !== "csoai.axis-specialist-registry/1.0") throw new Error("registry schema");
  if (index?.schema !== "csoai.axis-specialist-index/1.0") throw new Error("index schema");
  if (historic?.schema !== "csoai.safe-fluid-reverification-daily-signal/1.0") throw new Error("historical signal schema");
  const required = uniqueRows(registry.specialists, "axis", "registry");
  const actual = uniqueRows(index.specialists, "axis", "audit index");
  const oldRows = historic.all_33_axes_frozen_to_fluid_watch_map;
  const historical = uniqueRows(oldRows, "axis", "historical fluid map");
  const missingIndex = setDifference(required, actual);
  const extraIndex = setDifference(actual, required);
  const missingHistorical = setDifference(required, historical);
  const extraHistorical = setDifference(historical, required);
  const indexMap = new Map(index.specialists.map(row => [row.axis, row]));
  const holdFailures = [];
  const roster = registry.specialists.map(spec => {
    const row = indexMap.get(spec.axis);
    const hold = Boolean(row) && row.human_decision === "HOLD" && row.may_apply === false;
    const logical = Boolean(row) && row.cluster_state === "DECLARED_NOT_PROVISIONED";
    if (row && (!hold || !logical)) holdFailures.push(spec.axis);
    return {
      axis: spec.axis,
      specialist_id: row?.specialist_id ?? null,
      reviewer_role: spec.reviewer_role,
      audit_present: Boolean(row),
      historical_watch_present: historical.has(spec.axis),
      audit_state: row?.audit_state ?? "UNKNOWN",
      cluster_state: row?.cluster_state ?? "UNKNOWN",
      human_decision: row?.human_decision ?? "HOLD",
      may_apply: false,
      audit_sha256: row?.audit_sha256 ?? null,
      observation_status: "NO_FRESH_OBSERVATION_IN_THIS_REPORT"
    };
  });
  const invalidPolicy = registry.cluster_model?.shared_write_access !== false ||
    registry.cluster_model?.state !== "DECLARED_NOT_PROVISIONED" ||
    registry.rsi_contract?.mode !== "RECOMMENDATION_ONLY" ||
    registry.human_gate?.initial_decision !== "HOLD" ||
    registry.human_gate?.approval_may_be_inferred !== false;
  const parityBlocked = Boolean(missingIndex.length || extraIndex.length || holdFailures.length || invalidPolicy);
  return {
    canonical_axis_count: required.size,
    audit_index_axis_count: actual.size,
    historical_fluid_axis_count: historical.size,
    missing_from_audit_index: missingIndex,
    extra_in_audit_index: extraIndex,
    missing_from_historical_fluid: missingHistorical,
    extra_in_historical_fluid: extraHistorical,
    failed_hold_or_logical_cluster: holdFailures,
    source_policy_violation: invalidPolicy,
    status: parityBlocked ? "HOLD_CANONICAL_PARITY" :
      (missingHistorical.length || extraHistorical.length) ? "HOLD_HISTORICAL_FLUID_GAP" : "DECLARATION_RECONCILED",
    runtime_provisioning_verified: false,
    autonomous_agents_verified: false,
    new_measurement: false,
    roster
  };
}

function snapshotMap(value, label) {
  if (value?.schema !== OBS_SCHEMA) throw new Error(label + ": fixture schema mismatch");
  const rows = Array.isArray(value.records) ? value.records : null;
  if (!rows) throw new Error(label + ": records array required");
  const keys = uniqueRows(rows, "source_id", label);
  const map = new Map();
  for (const row of rows) {
    if (typeof row.subject_id !== "string" || !row.subject_id ||
        !["OBSERVED", "UNAVAILABLE"].includes(row.availability) ||
        typeof row.observed_at !== "string" || !/^\d{4}-\d\d-\d\dT/.test(row.observed_at) ||
        !Array.isArray(row.axes) || new Set(row.axes).size !== row.axes.length ||
        row.axes.some(x => typeof x !== "string" || !x)) {
      throw new Error(label + ": invalid observation fields " + row.source_id);
    }
    if (row.availability === "OBSERVED" && !SHA.test(row.sha256 ?? "")) {
      throw new Error(label + ": observed source requires SHA-256 " + row.source_id);
    }
    if (row.availability === "UNAVAILABLE" && row.sha256 != null) {
      throw new Error(label + ": unavailable source cannot assert observed digest " + row.source_id);
    }
    map.set(row.source_id, row);
  }
  return { map, keys };
}

/** Candidate change-impact ONLY; no downstream claims are cleared or mutated. */
export function compareSourceObservations(before, after, allowedAxes) {
  const a = snapshotMap(before, "before").map;
  const b = snapshotMap(after, "after").map;
  const allowed = new Set(allowedAxes);
  const entries = [];
  for (const id of [...new Set([...a.keys(), ...b.keys()])].sort()) {
    const prev = a.get(id), next = b.get(id);
    const axes = [...new Set([...(prev?.axes ?? []), ...(next?.axes ?? [])])].sort();
    const unknown_axes = axes.filter(x => !allowed.has(x));
    const reasons = [];
    if (!prev) reasons.push("NEW_SOURCE_UNVERIFIED");
    if (!next) reasons.push("SOURCE_NOT_REOBSERVED");
    if (next?.availability === "UNAVAILABLE") reasons.push("SOURCE_UNAVAILABLE");
    if (prev?.availability === "UNAVAILABLE" && next?.availability === "OBSERVED") reasons.push("SOURCE_RECOVERED_NEEDS_QUALIFICATION");
    if (prev && next && prev.subject_id !== next.subject_id) reasons.push("SUBJECT_IDENTITY_CHANGED");
    if (prev?.availability === "OBSERVED" && next?.availability === "OBSERVED" && prev.sha256 !== next.sha256) reasons.push("BYTES_CHANGED_CANDIDATE");
    if (prev && next && JSON.stringify([...prev.axes].sort()) !== JSON.stringify([...next.axes].sort())) reasons.push("AXIS_SCOPE_CHANGED");
    if (prev && next && prev.sha256 === next.sha256 && prev.revision !== next.revision) reasons.push("REVISION_METADATA_CHANGED");
    if (unknown_axes.length) reasons.push("UNKNOWN_AXIS");
    const reobservedSame = prev?.availability === "OBSERVED" && next?.availability === "OBSERVED" &&
      prev.sha256 === next.sha256 && prev.subject_id === next.subject_id &&
      prev.revision === next.revision && !reasons.length;
    entries.push({
      source_id: id, subject_id: next?.subject_id ?? prev.subject_id,
      state: reobservedSame ? "REOBSERVED_SAME_BYTES" : "REVIEW_REQUIRED",
      reasons, affected_axes: axes.filter(x => allowed.has(x)), unknown_axes,
      before_sha256: prev?.sha256 ?? null, after_sha256: next?.sha256 ?? null,
      before_observed_at: prev?.observed_at ?? null, after_observed_at: next?.observed_at ?? null,
      human_decision: reobservedSame ? "NOT_REQUESTED" : "HOLD",
      may_apply: false, confirmed_measurement_change: false
    });
  }
  return {
    fixture_only: true,
    reobserved_unchanged: entries.filter(e=>e.state==="REOBSERVED_SAME_BYTES").length,
    review_required: entries.filter(e=>e.state==="REVIEW_REQUIRED").length,
    entries, review_queue: entries.filter(e=>e.state==="REVIEW_REQUIRED")
  };
}

function load(root, path) { return JSON.parse(readFileSync(join(root, path), "utf8")); }
const shaBytes = path => createHash("sha256").update(readFileSync(path)).digest("hex");
export function buildReport(root = ROOT, before = null, after = null) {
  const paths = {
    registry: "council-os/axis-specialists/registry.json",
    index: "public/axis-specialists/index.json",
    historical_fluid: "public/interop/safe-fluid-reverification-daily-signal-v1.json"
  };
  const inputs = Object.fromEntries(Object.entries(paths).map(([k,p]) => [k, shaBytes(join(root,p))]));
  const registry = load(root,paths.registry);
  const index = load(root,paths.index);
  const historic = load(root,paths.historical_fluid);
  const parity = reconcileSpecialists(registry,index,historic);
  if (Boolean(before) !== Boolean(after)) throw new Error("Both before and after observation fixtures required");
  const impact = before ? compareSourceObservations(before,after,parity.roster.map(r=>r.axis)) : null;
  return {
    schema: REPORT_SCHEMA,
    mode: "READ_ONLY_REPORT_NOT_A_WATCHER_OR_CERTIFICATION",
    source_sha256: inputs,
    parity,
    impact,
    writes_evidence_ledger: false,
    signs_or_publishes: false,
    grants_authority: false,
    provenance_note: "Source hashes attest the bytes read locally, not source authenticity or fact truth.",
    next_gate: "Repair and requalify 33-axis historical fluid coverage against 34-axis current registry, then connect rights-cleared source/Claim Maintenance receipts through owner review."
  };
}
if (process.argv[1] && realpathSync(process.argv[1]) === realpathSync(fileURLToPath(import.meta.url))) {
  const args = process.argv.slice(2);
  const flag = name => { const at = args.indexOf(name); return at === -1 ? null : args[at+1]; };
  try {
    const root = resolve(flag("--root") || ROOT);
    const before = flag("--before"), after = flag("--after");
    if (Boolean(before) !== Boolean(after)) throw Error("Both --before and --after required");
    const report = buildReport(root, before ? JSON.parse(readFileSync(before,"utf8")) : null,
      after ? JSON.parse(readFileSync(after,"utf8")) : null);
    process.stdout.write(JSON.stringify(report,null,2)+"\n");
    if (report.parity.status === "HOLD_CANONICAL_PARITY") process.exitCode=2;
  } catch(e) { process.stderr.write("GSPC fluid bridge refused: "+e.message+"\n"); process.exitCode=1; }
}
