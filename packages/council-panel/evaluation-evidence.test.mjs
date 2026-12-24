import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFile} from 'node:fs/promises';
import test from 'node:test';
import {readEvaluationEvent, pendingEvaluationReview, EVALUATION_BYTE_LIMIT} from './evaluation-evidence.mjs';

const raw = await readFile(new URL('./fixtures/evaluation-evidence.json', import.meta.url));
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const clone = () => JSON.parse(raw);
const canonical = value => Array.isArray(value) ? '[' + value.map(canonical).join(',') + ']' : value && typeof value === 'object' ? '{' + Object.keys(value).sort().map(key => JSON.stringify(key) + ':' + canonical(value[key])).join(',') + '}' : JSON.stringify(value);
function encode(event, reidentify = true) {
  if (reidentify) event.event_id = 'sha256:' + hash(canonical(Object.fromEntries(Object.entries(event).filter(([key]) => !['event_id', 'signature', 'anchors'].includes(key)))));
  return Buffer.from(canonical(event) + '\n');
}

test('matched export imports as unsigned unverified review with separate states', async () => {
  const view = await readEvaluationEvent(raw);
  assert.equal(view.reportedRunState, 'completed');
  assert.equal(view.reportedExportState, 'completed');
  assert.equal(view.evidenceState, 'MATCHED_EXPORT');
  assert.equal(view.verification, 'IMPORTED_CLAIMS_UNVERIFIED');
  assert.equal(view.signatureStatus, 'UNSIGNED');
  assert.equal(view.artifactSha256, hash(raw));
  assert.equal(view.reviewState, 'HOLD_FOR_HUMAN_REVIEW');
  assert.equal(view.executionAllowed, false);
  assert.equal(view.grantsAuthority, false);
  assert(!('score' in view));
});

test('review draft binds exact imported bytes, not only canonical event metadata', async () => {
  const a = await readEvaluationEvent(raw), b = await readEvaluationEvent(Buffer.concat([raw, Buffer.from('\n')]));
  assert.equal(a.eventId, b.eventId);
  assert.notEqual(a.artifactSha256, b.artifactSha256);
  const draft = pendingEvaluationReview(a, '2026-12-14T00:00:00Z');
  assert.equal(draft.schema, 'csoai.panel-review-draft/1');
  assert.equal(draft.artifact.sha256, hash(raw));
  assert.equal(draft.artifact.bytes, raw.length);
  assert.equal(draft.disposition, 'HOLD');
  for (const key of ['sent', 'authorityProfileRecorded', 'grantsAuthority', 'executionAllowed']) assert.equal(draft[key], false);
  assert.equal(draft.human_review, 'NOT_ESTABLISHED');
  assert.equal(draft.receiver_acceptance, 'NOT_ESTABLISHED');
  for (const key of ['principal', 'decision', 'expires_at', 'score']) assert(!(key in draft));
  assert.throws(() => pendingEvaluationReview({...a}), /Import exact/);
});

test('partial failure never becomes a completed model run', async () => {
  const event = clone(); event.observed.appraisal.reportedRunState = 'partially_failed';
  const view = await readEvaluationEvent(encode(event));
  assert.equal(view.reportedRunState, 'partially_failed');
  assert.equal(pendingEvaluationReview(view).disposition, 'HOLD');
});

test('failed export preserves completed run and HOLD', async () => {
  const event = clone(); event.state = 'UNCHECKABLE';
  Object.assign(event.observed.appraisal, {reportedExportState: 'failed', evidenceState: 'EXPORT_FAILED', disposition: 'HOLD', manifestDigest: null, cardDigest: null});
  const view = await readEvaluationEvent(encode(event));
  assert.equal(view.reportedRunState, 'completed'); assert.equal(view.reportedExportState, 'failed');
  assert.equal(view.producerDisposition, 'HOLD'); assert.equal(pendingEvaluationReview(view).disposition, 'HOLD');
});

test('unavailable card remains explicit and does not acquire an artifact digest', async () => {
  const event = clone(); event.state = 'UNCHECKABLE'; event.declared.files.card = null;
  Object.assign(event.observed.appraisal, {evidenceState: 'ARTIFACT_UNAVAILABLE', disposition: 'HOLD', manifestDigest: null, cardDigest: null});
  const view = await readEvaluationEvent(encode(event));
  assert.equal(view.cardDigest, null); assert.equal(view.sourceFiles.card, null);
  assert.equal(view.reviewState, 'HOLD_FOR_HUMAN_REVIEW');
});

for (const [name, alter] of [
  ['unknown event schema', e => e.schema = 'csoai.evidence-event/99'],
  ['missing claim context', e => delete e.claim],
  ['claim digest conflict', e => e.claim.source_sha256 = '0'.repeat(64)],
  ['missing observation time', e => delete e.claim.read_at],
  ['observation time without timezone', e => e.claim.read_at = '2026-12-14T01:00:00'],
  ['method source digest missing', e => delete e.method.code_sha256],
  ['contradictory producer context', e => e.subject.declared_by = 'AUTHENTICATED_SOURCE'],
  ['unknown appraisal schema', e => e.observed.appraisal.schema = 'future-schema'],
  ['signed import', e => e.signature = {asserted: true}],
  ['promoted release', e => e.observed.appraisal.releaseAuthority = 'APPROVED'],
  ['invented human review', e => e.observed.human_review = 'APPROVED'],
  ['execution grant', e => e.observed.execution_allowed = true],
  ['invented source attestation', e => e.observed.appraisal.runtimeAttestation = 'VERIFIED'],
  ['invented receiver acceptance', e => e.observed.receiver_acceptance = 'ACCEPTED'],
  ['invented score', e => e.value = 100],
  ['incomplete matched run', e => e.observed.appraisal.reportedRunState = 'running'],
  ['matched card missing', e => e.declared.files.card = null],
  ['wrong card binding', e => e.declared.files.card.sha256 = '0'.repeat(64)],
  ['changed job', e => e.observed.appraisal.jobId = 'another-job'],
  ['wrong event disposition', e => e.state = 'CONSISTENT'],
]) test(name + ' is refused even with a recomputed content identity', async () => {
  const event = clone(); alter(event); await assert.rejects(readEvaluationEvent(encode(event)));
});

test('edited event without a new identity is refused', async () => {
  const event = clone(); event.observed.reported_model_name = 'changed';
  await assert.rejects(readEvaluationEvent(encode(event, false)), /changed without/);
});

test('non-matched appraisal cannot contradict the retained manifest or card digest', async () => {
  for (const key of ['manifestDigest', 'cardDigest']) {
    const event = clone();event.state = 'DIVERGENT';
    Object.assign(event.observed.appraisal, {evidenceState: 'INTEGRITY_MISMATCH', disposition: 'HOLD', [key]: 'sha256:' + '0'.repeat(64)});
    await assert.rejects(readEvaluationEvent(encode(event)), /conflicts/);
  }
});

test('duplicate keys, reordered or pretty JSON and alternate numeric spellings are refused', async () => {
  const s = raw.toString();
  const duplicate = s.replace('"schema":"csoai.evidence-event/0.1"', '"schema":"csoai.evidence-event/0.1","schema":"csoai.evidence-event/0.1"');
  const decimal = s.replace(/"bytes":(\d+)/, '"bytes":$1.0');
  for (const ambiguous of [duplicate, decimal, JSON.stringify(clone(), null, 2)]) await assert.rejects(readEvaluationEvent(Buffer.from(ambiguous)), /canonical/);
});

test('limits, invalid Unicode, malformed JSON and numeric overflow are refused', async () => {
  for (const bytes of [Buffer.alloc(0), Buffer.alloc(EVALUATION_BYTE_LIMIT + 1), Buffer.from('{'), Buffer.from([255])]) await assert.rejects(readEvaluationEvent(bytes));
  const event = clone(); event.observed.reported_model_name = '\ud800';
  await assert.rejects(readEvaluationEvent(encode(event)), /Unicode/);
  await assert.rejects(readEvaluationEvent(Buffer.from(raw.toString().replace('"value":null', '"value":1e999'))));
});
