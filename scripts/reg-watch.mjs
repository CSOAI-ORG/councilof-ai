#!/usr/bin/env node
/**
 * reg-watch.mjs — the regulation-change detector (living-loop trigger, v0.1).
 *
 * Polls official, free sources for the instruments the GSPC board measures
 * against, fingerprints each, and compares to the committed state file. On
 * change it emits a provision-change event (JSON to stdout + reg-watch-events/)
 * and exits 2 so the workflow can raise the alarm (issue/notification).
 *
 * Honest v0.1 scope: DETECTION only. No pass exists yet, so nothing flips to
 * EXPIRED-REGULATION-CHANGED — the event is the primitive later stages consume
 * (pass issuer → Bitstring status flip). Fingerprints prefer stable metadata
 * (Last-Modified, ETag) and fall back to a content hash of the fetched body.
 * Change detection (adopted 29 Sep 2026 from the harness router, winner
 * gated_fetchok_2fetch: false-change rate 0.000 vs 0.931 naive): a fetch counts
 * only when fetch_ok (HTTP 2xx, non-empty body, sha256 != e3b0c442...), and a
 * new fingerprint is a change only when the same value is seen on two fetch_ok
 * fetches at least 10 minutes apart (reg-watch-policy.mjs). A failed fetch is
 * FETCH_FAILED and a once-seen value is UNCONFIRMED; neither is ever a change.
 * 21 of the 36 events in reg-watch-events/ (Aug-Sep 2026) had an empty body on
 * one side; they are relabelled FETCH_FAILED in
 * reg-watch-derived/relabel-fetch-failed-20260929.json (history untouched).
 *
 * Run: node scripts/reg-watch.mjs            (compare + emit)
 *      node scripts/reg-watch.mjs --init     (write initial state, no events)
 * State: reg-watch-state.json (committed — the memory between runs)
 */

import { join } from "node:path";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync, mkdirSync, existsSync, appendFileSync } from "node:fs";
import { assessFingerprint, fetchOk, EMPTY_SHA256, boundedRegulationRead, normaliseRegulationBody } from "./reg-watch-policy.mjs";

// Existing instrument sources retain their ids, URLs and fingerprint history.
const WATCH = {
  "eu-ai-act-2024-1689": {
    url: "https://eur-lex.europa.eu/eli/reg/2024/1689/oj",
    note: "EU AI Act — the board's primary anchor (Art 4/5/50, Annex III)",
  },
  "eu-gdpr-2016-679": {
    url: "https://eur-lex.europa.eu/eli/reg/2016/679/oj",
    note: "GDPR — crosswalked provisions",
  },
  "eu-machinery-2023-1230": {
    url: "https://eur-lex.europa.eu/eli/reg/2023/1230/oj",
    note: "Machinery Regulation — MachBench axis anchor",
  },
  "uk-dpa-2018": {
    url: "https://www.legislation.gov.uk/ukpga/2018/12/data.xml",
    note: "UK Data Protection Act 2018 (legislation.gov.uk XML carries revision metadata)",
  },
  "uk-duaa-2025-changes": {
    url: "https://www.legislation.gov.uk/changes/affected/ukpga/2025?results-count=20&sort=affecting-year-number",
    note: "UK DUAA 2025 — changes-affecting feed (PECR/analytics posture depends on it)",
  },
};

// Every instrument represented by the frozen anchor manifest gets a separate
// official Cellar relationship check. The original Official Journal URLs stay intact.
const manifest = JSON.parse(readFileSync(new URL("../public/interop/frozen-provision-hashes.json", import.meta.url), "utf8"));
const anchorIds = Object.keys(manifest.anchors);
if (!anchorIds.length || anchorIds.length !== manifest.provisions) {
  throw new Error("Invalid frozen provision manifest");
}
const celexIds = [...new Set(anchorIds.map(id => id.split(":", 1)[0]))].sort();
for (const celex of celexIds) {
  if (!/^3\d{4}[A-Z]\d{4}$/.test(celex)) throw new Error("Invalid frozen instrument identifier");
  WATCH[`cellar-celex-${celex.toLowerCase()}`] = {
    url: `https://publications.europa.eu/resource/celex/${celex}`,
    note: "Cellar metadata for amendments, corrections, consolidations and repeals",
    celex,
  };
}

const STATE_FILE = new URL("../reg-watch-state.json", import.meta.url).pathname;
const EVENTS_DIR = new URL("../reg-watch-events/", import.meta.url).pathname;
const INIT = process.argv.includes("--init");

const sha = (s) => createHash("sha256").update(s).digest("hex");

/** Fingerprint = stable headers if present, else body hash with volatile bits stripped. */
const CELLAR_PARSER = fileURLToPath(new URL("./reg-watch-cellar.py", import.meta.url));

async function cellarFingerprint(url, celex) {
  const options = { headers: { accept: "application/rdf+xml" },
    redirect: "manual", signal: AbortSignal.timeout(30000) };
  let response = await fetch(url, options);
  if (response.status === 303 || response.status === 302 || response.status === 301) {
    const location = new URL(response.headers.get("location") ?? "", url);
    if (location.hostname !== "publications.europa.eu" || !location.pathname.startsWith("/resource/cellar/"))
      throw new Error("Unexpected Cellar redirect");
    location.protocol = "https:";
    response = await fetch(location, options);
  }
  if (response.status !== 200 || !response.body) throw new Error(`Cellar HTTP ${response.status}`);
  let size = 0;
  const chunks = [];
  for await (const chunk of response.body) {
    size += chunk.length;
    if (size > 96 * 1024 * 1024) throw new Error("Cellar notice exceeds limit");
    chunks.push(chunk);
  }
  if (!size) throw new Error("Empty Cellar notice");
  const output = execFileSync("python3", [CELLAR_PARSER, celex], {
    input: Buffer.concat(chunks), encoding: "utf8", timeout: 5000, stdio: ["pipe", "pipe", "ignore"]
  });
  const relations = JSON.parse(output);
  return { method: "cellar-relations", last_modified: "", etag: "",
    body_sha256: sha(JSON.stringify(relations)), relations };
}

function newReferences(previous, current) {
  const existing = new Set(previous.map(row => JSON.stringify(row)));
  return current.filter(row => !existing.has(JSON.stringify(row)));
}

async function fingerprint({ url, celex }, id) {
  if (celex) return cellarFingerprint(url, celex);
  const captureUK = id === "uk-dpa-2018" && Boolean(process.env.REG_WATCH_UK_BYTES);
  const response = await boundedRegulationRead(url, { retainBytes: captureUK });
  const { status, lastMod, etag, body: responseBody } = response;
  let body = responseBody;
  // fetch_ok gate (harness-router winner): 2xx AND a non-empty body whose sha256 is not the empty-string hash.
  const rawSha = sha(body);
  if (!fetchOk({ status, bodyLength: body.length, bodySha256: rawSha })) {
    throw new Error(`FETCH_FAILED (HTTP ${status}, ${body.length} bytes${rawSha === EMPTY_SHA256 ? ", empty-body hash" : ""})`);
  }
  body = normaliseRegulationBody(body);
  if (sha(body) === EMPTY_SHA256 || body.trim() === "") throw new Error("FETCH_FAILED (body empty after normalisation)");
  const fingerprintSha = sha(body);
  let capture = null;
  if (captureUK) {
    const directory = process.env.REG_WATCH_UK_BYTES;
    const artifact = process.env.REG_WATCH_UK_ARTIFACT;
    if (!artifact || response.finalUrl !== url) throw new Error("UK capture identity unavailable");
    const bytesSha = sha(response.bytes);
    capture = {
      url, observed_at: new Date().toISOString(), artifact,
      raw_sha256: bytesSha, bytes: response.bytes.length, fingerprint_sha256: fingerprintSha,
      last_modified: lastMod, etag,
    };
    mkdirSync(directory, { recursive: true });
    writeFileSync(join(directory, bytesSha), response.bytes);
    writeFileSync(join(directory, "uk-dpa-2018.json"), JSON.stringify(capture) + "\n");
  }
  return {
    ...(id === "uk-dpa-2018" ? { source_capture: capture } : {}),
    method: lastMod || etag ? "headers+body" : "body",
    last_modified: lastMod,
    etag,
    body_sha256: fingerprintSha,
  };
}

const state = existsSync(STATE_FILE) ? JSON.parse(readFileSync(STATE_FILE, "utf8")) : { instruments: {} };
const now = new Date().toISOString();
const events = [];
let unreachable = 0;
let unconfirmed = 0;

for (const [id, source] of Object.entries(WATCH)) {
  const { url, note, celex } = source;
  process.stdout.write(`checking ${id} ... `);
  try {
    const fp = await fingerprint(source, id);
    const prev = state.instruments[id];
    if (!prev?.body_sha256 || INIT) {
      state.instruments[id] = { url, note, ...(celex ? { celex } : {}), ...fp, first_seen: prev?.first_seen ?? now, checked: now };
      console.log(INIT ? "initialised" : "first-seen (baseline recorded)");
      continue;
    }
    const assessment = assessFingerprint(prev, fp, now);
    if (assessment.changed) {
      const event = {
        schema: "csoai.provision-change-event/0.1",
        instrument: id,
        ...(celex ? {
          celex, scope: "CELLAR_RELATIONS",
          added_references: newReferences(prev.relations ?? [], fp.relations),
          removed_references: newReferences(fp.relations, prev.relations ?? []),
        } : {}),
        url,
        note,
        detected_at: now,
        previous: { last_modified: prev.last_modified, body_sha256: prev.body_sha256, checked: prev.checked },
        current: { last_modified: fp.last_modified, body_sha256: fp.body_sha256 },
        ...(id === "uk-dpa-2018" ? { source_captures: {
          previous: prev.source_capture?.fingerprint_sha256 === prev.body_sha256 ? prev.source_capture : null,
          current: fp.source_capture,
        } } : {}),
        detection_basis: assessment.basis,
        confirmations: assessment.confirmations,
        register:
          "A detected change in the published source of a legal instrument. Detection only — " +
          "Review the official version and any affected provisions before changing downstream claims.",
      };
      events.push(event);
      console.log("CHANGED");
    } else if (assessment.state === "UNCONFIRMED") {
      unconfirmed++;
      console.log(`UNCONFIRMED (${assessment.basis}) — seen on one fetch only; needs the same value >= 10 min later`);
    } else if (assessment.state === "FETCH_FAILED") {
      unreachable++;
      console.log("FETCH_FAILED — state kept, not treated as a change");
    } else {
      console.log("unchanged");
    }
    state.instruments[id] = { url, note, ...assessment.next };
  } catch (e) {
    unreachable++;
    console.log(`FETCH_FAILED (${e.message}) — state kept, not treated as a change`);
    state.instruments[id] ??= { url, note, ...(celex ? { celex } : {}) };
    state.instruments[id].last_error = `${now}: ${e.message.split("\n", 1)[0]}`;
  }
}

writeFileSync(STATE_FILE, JSON.stringify(state, null, 2) + "\n");

if (events.length) {
  mkdirSync(EVENTS_DIR, { recursive: true });
  for (const ev of events) {
    const p = `${EVENTS_DIR}${ev.detected_at.slice(0, 10)}-${ev.instrument}.json`;
    writeFileSync(p, JSON.stringify(ev, null, 2) + "\n");
    console.log(`event written: ${p}`);
  }
  console.log(`\nREG-WATCH: ${events.length} provision-change event(s) detected.`);
  if (process.env.GITHUB_OUTPUT) appendFileSync(process.env.GITHUB_OUTPUT, "confirmed_changes=true\n");
  process.exit(2);
}
console.log(`\nREG-WATCH: no changes (${unreachable} FETCH_FAILED, ${unconfirmed} UNCONFIRMED).`);
