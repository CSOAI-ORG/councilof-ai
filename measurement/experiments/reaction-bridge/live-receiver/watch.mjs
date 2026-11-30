// SPDX-License-Identifier: Apache-2.0
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { setTimeout } from 'node:timers/promises';
import { pathToFileURL } from 'node:url';
import { evaluateEpisode } from '../reaction-bridge.mjs';
import { checkIntegrity, describeAxis, describeSource, readLiveEvidence } from './verify_evidence_receiver.mjs';

const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const methodHash = hash(JSON.stringify([
  './watch.mjs', './verify_evidence_receiver.mjs', '../reaction-bridge.mjs',
].map(path => hash(readFileSync(new URL(path, import.meta.url))))));
const requiredSources = ['board', 'corrections', 'index', 'indexSignature', 'anchors', 'proof', 'did'];
const integrityKeys = ['board', 'corrections', 'index', 'proof'];

export function classify(integrity, axes, adapters, observedAt) {
  if (integrityKeys.some(key => integrity[key] !== true)) return 'INTEGRITY_FAILED';
  if (!axes.length || !adapters.length) return 'SOURCE_UNOBSERVABLE';
  const timestamp = Date.parse(adapters[0].indexDate);
  const expectedDay = observedAt.slice(0, 10);
  const previousDay = new Date(Date.parse(expectedDay) - 86400000).toISOString().slice(0, 10);
  if (!Number.isFinite(timestamp) || ![expectedDay, previousDay].includes(adapters[0].indexDate) ||
      axes.some(row => row.quotation === 'HOLD_SCOPE_UNKNOWN' ||
        (row.quotation === 'QUOTE_HELD' && row.correction?.reference !== 'RESOLVED'))) {
    return 'REVIEW_REQUIRED';
  }
  if (adapters.some(row => row.freshness !== 'FRESH' || row.timestampState === 'UNCHECKABLE')) {
    return 'REVIEW_REQUIRED';
  }
  return 'VERIFIED_SNAPSHOT';
}

export function observation(sequence, previous, read = readLiveEvidence, now = () => new Date()) {
  const observedAt = now().toISOString();
  const sourceDigests = {};
  let integrity = {};
  let axes = [];
  let adapters = [];
  let state;
  let reason;
  try {
    const { raw, input } = read();
    for (const key of requiredSources) sourceDigests[key] = hash(raw[key]);
    integrity = checkIntegrity(input);
    if (integrity.board) {
      axes = (input.board.axes ?? []).map(({axis}) => describeAxis(
        axis, input.board.daily_report_quotation, input.corrections.corrections, integrity
      ));
    }
    if (integrity.index) {
      adapters = Object.keys(input.index.freshness?.adapters ?? {}).map(name =>
        describeSource(name, input.index, input.anchors, integrity));
    }
    state = classify(integrity, axes, adapters, observedAt);
  } catch (error) {
    state = 'SOURCE_UNOBSERVABLE';
    reason = error.message;
  }
  const evidenceHash = hash(JSON.stringify({ observedAt, sourceDigests, state }));
  const custody = evaluateEpisode({
    schema: 'csoai.reaction-experiment/0.1',
    experiment_id: 'gspc-live-evidence-receiver',
    case_id: 'poll-' + observedAt.toLowerCase().replace(/[:.]/g, '-') + '-' + sequence,
    realm: 'OBSERVED',
    condition: 'NO_HUMAN',
    input_sha256: evidenceHash,
    method_sha256: methodHash,
    stages: {
      request: { state: 'REPORTED', source_realm: 'OBSERVED', receipt_sha256: evidenceHash },
      method: { state: 'REPORTED', source_realm: 'OBSERVED', receipt_sha256: methodHash },
    },
  });
  const previousState = previous?.state ?? null;
  const previousDigests = previous?.lastObservedSourceDigests ?? previous?.sourceDigests ?? {};
  const unobservedSources = requiredSources.filter(key => !Object.hasOwn(sourceDigests, key));
  const changedSources = requiredSources.filter(key =>
    Object.hasOwn(sourceDigests, key) && Object.hasOwn(previousDigests, key) &&
    sourceDigests[key] !== previousDigests[key]);
  const lastObservedSourceDigests = { ...previousDigests, ...sourceDigests };
  return {
    schema: 'csoai.gspc-live-receiver/0.1',
    observedAt, sequence, state, previousState, transition: previousState !== state,
    sourceDigests, changedSources, unobservedSources, lastObservedSourceDigests,
    integrity, axes, adapters, ...(reason ? { reason } : {}),
    humanReviewRequired: state !== 'VERIFIED_SNAPSHOT',
    evidenceHash, custody,
  };
}

async function main() {
  const args = process.argv.slice(2);
  const count = args.length ? Number(args[0]) : 1;
  const interval = args.length === 2 ? Number(args[1]) : 60;
  if (args.length > 2 || !Number.isInteger(count) || count < 1 || count > 120 ||
      !Number.isInteger(interval) || interval < 15 || interval > 3600) {
    console.error('Usage: node watch.mjs [samples 1–120] [seconds between polls 15–3600]');
    process.exitCode = 2;
    return;
  }
  let previous = null;
  for (let sequence = 1; sequence <= count; sequence++) {
    const row = observation(sequence, previous);
    console.log(JSON.stringify(row));
    if (row.state === 'SOURCE_UNOBSERVABLE' || row.state === 'INTEGRITY_FAILED') process.exitCode = 1;
    previous = row;
    if (sequence < count) await setTimeout(interval * 1000);
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) await main();
