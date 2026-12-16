/** Local projection of the existing evidence event. No network, signer or decision path. */
export const EVALUATION_METHOD = 'gspc-evalhub-oci-review';
export const EVALUATION_BYTE_LIMIT = 2 * 1024 * 1024;
const imported = new WeakSet();
const hex = /^[0-9a-f]{64}$/;
const digest = /^sha256:[0-9a-f]{64}$/;
const object = v => v !== null && typeof v === 'object' && !Array.isArray(v);
const need = (value, message) => { if (!value) throw new Error(message); };
const text = (value, max = 200) => typeof value === 'string' && value.length > 0 && value.length <= max;
const shape = (value, keys) => object(value) && Object.keys(value).length === keys.length && keys.every(key => Object.hasOwn(value, key));
const timestamp = value => typeof value === 'string' && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})$/.test(value) && Number.isFinite(Date.parse(value));
const stateFor = state => state === 'MATCHED_EXPORT' ? 'PARTIAL' :
  ['WRONG_JOB', 'INTEGRITY_MISMATCH', 'CONTEXT_MISMATCH', 'RESULT_MISMATCH', 'INVALID_RECORD'].includes(state) ? 'DIVERGENT' : 'UNCHECKABLE';
const evidenceStates = new Set(['MATCHED_EXPORT', 'SELECTED_JOB_MISSING', 'WRONG_JOB',
  'RUN_CLOSED_WITHOUT_RESULT', 'RUN_NOT_FINAL', 'EXPORT_FAILED', 'EXPORT_NOT_CONFIRMED',
  'ARTIFACT_UNAVAILABLE', 'INTEGRITY_MISMATCH', 'CONTEXT_MISMATCH', 'RESULT_MISMATCH', 'INVALID_RECORD']);
const sha = async bytes => Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)), x => x.toString(16).padStart(2, '0')).join('');

// RFC 8785 uses ECMAScript number/string serialization and UTF-16 key ordering.
// This checks the event's content identity only; it authenticates no assertion.
function canonical(value, depth = 0, budget = {left: 20000}) {
  need(depth <= 40 && --budget.left >= 0, 'Evidence event exceeds the structural limit.');
  if (value === null || typeof value === 'boolean') return JSON.stringify(value);
  if (typeof value === 'number') { need(Number.isSafeInteger(value), 'Only exact safe integers are supported in this unscored event.'); return JSON.stringify(value); }
  if (typeof value === 'string') {
    need(!/[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?<![\uD800-\uDBFF])[\uDC00-\uDFFF]/u.test(value), 'Invalid Unicode in evidence event.');
    return JSON.stringify(value);
  }
  if (Array.isArray(value)) return '[' + value.map(v => canonical(v, depth + 1, budget)).join(',') + ']';
  need(object(value), 'Expected JSON evidence values.');
  return '{' + Object.keys(value).sort().map(k => canonical(k, depth + 1, budget) + ':' + canonical(value[k], depth + 1, budget)).join(',') + '}';
}

function filePin(value) {
  if (value === null) return null;
  need(shape(value, ['sha256', 'bytes']) && hex.test(value.sha256) && Number.isSafeInteger(value.bytes) && value.bytes > 0 && value.bytes <= 4 * 1024 * 1024, 'Missing or invalid source-file binding.');
  return Object.freeze({sha256: value.sha256, bytes: value.bytes});
}

export async function readEvaluationEvent(input) {
  need(input instanceof Uint8Array || input instanceof ArrayBuffer, 'Supply the exact imported file bytes.');
  // Own a copy before an asynchronous digest; a caller cannot replace the retained bytes.
  const bytes = new Uint8Array(input instanceof ArrayBuffer ? input.slice(0) : input.slice());
  need(bytes.length > 0 && bytes.length <= EVALUATION_BYTE_LIMIT, 'Choose a non-empty evaluation event up to 2 MiB.');
  const rawText = new TextDecoder('utf-8', {fatal: true, ignoreBOM: true}).decode(bytes);
  const event = JSON.parse(rawText);
  need(object(event) && event.schema === 'csoai.evidence-event/0.1' && event.method?.id === EVALUATION_METHOD && event.method?.version === '0.1', 'Supported input: the EvalHub review evidence event. No format conversion was guessed.');
  // Requiring canonical input (apart from surrounding JSON whitespace) rejects
  // duplicate keys and ambiguous numeric/escape spellings without a new parser.
  need(rawText.trim() === canonical(event), 'Use the canonical JSON emitted by the evaluation review exporter; ambiguous or reformatted input is refused.');
  need(shape(event, ['schema', 'event_id', 'subject', 'claim', 'method', 'declared', 'observed', 'state', 'value', 'negative_control', 'limits', 'supersedes', 'signature', 'anchors', 'maintenance']), 'Canonical evidence-event context is incomplete or unsupported.');
  need(shape(event.method, ['id', 'version', 'holder', 'code_sha256']) && event.method.holder === 'csoai' && hex.test(event.method.code_sha256), 'Evidence method identity is incomplete.');
  need(shape(event.subject, ['kind', 'locator', 'declared_by']) && shape(event.claim, ['text', 'source_url', 'source_sha256', 'read_at']) && text(event.claim.text, 1000) && event.claim.source_url === null && timestamp(event.claim.read_at), 'Evidence claim, subject or observation time is incomplete.');
  need(Array.isArray(event.limits) && event.limits.length > 0 && event.limits.length <= 16 && event.limits.every(limit => text(limit, 2000)), 'Evidence limitations are missing.');
  need(shape(event.negative_control, ['id', 'expected', 'got']) && event.negative_control.id === null && event.negative_control.expected === null && event.negative_control.got === 'NOT_RUN', 'This import supports the unqualified local review projection only.');
  need(event.supersedes === null && event.maintenance === null && shape(event.anchors, ['ots', 'rekor']) && event.anchors.ots === 'none' && shape(event.anchors.rekor, ['log_index', 'uuid']) && event.anchors.rekor.log_index === null && event.anchors.rekor.uuid === null, 'A local review import cannot declare publication, anchoring or maintenance.');
  need(event.signature === null && event.value === null && event.subject?.kind === 'model_run', 'Only unsigned, unscored review candidates are supported.');
  need(digest.test(event.event_id), 'Evidence event identity is missing.');
  const identity = Object.fromEntries(Object.entries(event).filter(([key]) => !['event_id', 'signature', 'anchors'].includes(key)));
  const expectedId = 'sha256:' + await sha(new TextEncoder().encode(canonical(identity)));
  need(event.event_id === expectedId, 'Evidence event changed without a matching content identity.');

  const declared = event.declared, observed = event.observed, appraisal = observed?.appraisal;
  need(shape(declared, ['selected_job_id', 'source_kind', 'files']) && shape(observed, ['appraisal', 'reported_model_name', 'receiver_revision', 'receiver_source_sha256', 'human_review', 'receiver_acceptance', 'execution_allowed']) && object(appraisal), 'Evaluation context is missing.');
  need(['SUPPLIED_FILE_UNAUTHENTICATED', 'SYNTHETIC_CONTRACT_FIXTURE'].includes(declared.source_kind), 'Unsupported evidence provenance.');
  need(event.subject.declared_by === declared.source_kind && /^[0-9a-f]{40}$/.test(observed.receiver_revision) && shape(observed.receiver_source_sha256, ['bin/appraise-evalhub.js', 'src/evalhub.js', 'src/verify.js', 'package.json']) && Object.values(observed.receiver_source_sha256).every(value => hex.test(value)), 'Producer context is inconsistent or incomplete.');
  need(text(declared.selected_job_id) && event.subject.locator === 'evalhub-job:' + declared.selected_job_id, 'Selected job binding is inconsistent.');
  need(shape(appraisal, ['schema', 'jobId', 'reportedRunState', 'reportedExportState', 'evidenceState', 'manifestDigest', 'cardDigest', 'disposition', 'releaseAuthority', 'runtimeAttestation']) && appraisal.schema === 'csoai.evalhub-oci-appraisal/0.1' && appraisal.jobId === declared.selected_job_id && evidenceStates.has(appraisal.evidenceState), 'Unsupported appraisal or changed job identity.');
  need(event.state === stateFor(appraisal.evidenceState), 'Evidence state does not preserve the appraisal outcome.');
  need(appraisal.disposition === (appraisal.evidenceState === 'MATCHED_EXPORT' ? 'REVIEW_ONLY' : 'HOLD'), 'Appraisal disposition cannot be promoted.');
  need(appraisal.releaseAuthority === 'NOT_ESTABLISHED' && appraisal.runtimeAttestation === 'NOT_EVALUATED' && observed.human_review === 'NOT_ESTABLISHED' && observed.receiver_acceptance === 'NOT_ESTABLISHED' && observed.execution_allowed === false, 'A local import cannot establish approval, attestation, acceptance or execution authority.');
  for (const key of ['reportedRunState', 'reportedExportState']) need(appraisal[key] === null || text(appraisal[key], 80), 'Invalid reported lifecycle state.');
  for (const key of ['manifestDigest', 'cardDigest']) need(appraisal[key] === null || digest.test(appraisal[key]), 'Invalid artifact identity.');
  const files = declared.files;
  need(shape(files, ['job_status', 'manifest', 'card']), 'Source-file bindings are missing.');
  const sourceFiles = Object.freeze({job_status: filePin(files.job_status), manifest: filePin(files.manifest), card: filePin(files.card)});
  need(event.claim.source_sha256 === (sourceFiles.job_status?.sha256 ?? null), 'Claim source digest does not match the retained job-status binding.');
  for (const [key, file] of [['manifestDigest', sourceFiles.manifest], ['cardDigest', sourceFiles.card]]) {
    need(appraisal[key] === null || (file && appraisal[key] === 'sha256:' + file.sha256), 'Appraisal artifact digest conflicts with its retained source-file binding.');
  }
  if (appraisal.evidenceState === 'MATCHED_EXPORT') {
    need(['completed', 'partially_failed'].includes(appraisal.reportedRunState) && appraisal.reportedExportState === 'completed', 'A matched export requires a final run and completed export.');
    need(sourceFiles.job_status && sourceFiles.manifest && sourceFiles.card && appraisal.manifestDigest === 'sha256:' + sourceFiles.manifest.sha256 && appraisal.cardDigest === 'sha256:' + sourceFiles.card.sha256, 'Matched export is missing its exact file bindings.');
  }
  need(observed.reported_model_name === null || text(observed.reported_model_name), 'Invalid reported model label.');
  const view = Object.freeze({
    kind: 'EVALHUB_OCI', eventId: event.event_id, artifactSha256: await sha(bytes), artifactBytes: bytes.length,
    sourceKind: declared.source_kind, jobId: appraisal.jobId, modelName: observed.reported_model_name,
    reportedRunState: appraisal.reportedRunState, reportedExportState: appraisal.reportedExportState,
    evidenceState: appraisal.evidenceState, eventState: event.state, producerDisposition: appraisal.disposition,
    manifestDigest: appraisal.manifestDigest, cardDigest: appraisal.cardDigest, sourceFiles,
    signatureStatus: 'UNSIGNED', verification: 'IMPORTED_CLAIMS_UNVERIFIED',
    reviewState: 'HOLD_FOR_HUMAN_REVIEW', humanReview: 'NOT_ESTABLISHED',
    receiverAcceptance: 'NOT_ESTABLISHED', grantsAuthority: false, executionAllowed: false,
  });
  imported.add(view);
  return view;
}

export function pendingEvaluationReview(view, preparedAt = new Date().toISOString()) {
  need(imported.has(view), 'Import exact evidence bytes before preparing a review draft.');
  need(timestamp(preparedAt), 'Invalid preparation time.');
  return {
    schema: 'csoai.panel-review-draft/1', state: 'UNSENT_DRAFT', category: 'Evaluation evidence', preparedAt,
    artifact: {sha256: view.artifactSha256, bytes: view.artifactBytes, event_id: view.eventId, event_schema: 'csoai.evidence-event/0.1'},
    observation: {source_kind: view.sourceKind, selected_job_id: view.jobId, reported_model_name: view.modelName,
      reported_run_state: view.reportedRunState, reported_export_state: view.reportedExportState,
      evidence_state: view.evidenceState, producer_disposition: view.producerDisposition,
      manifest_digest: view.manifestDigest, card_digest: view.cardDigest, source_files: view.sourceFiles},
    disposition: 'HOLD', human_review: 'NOT_ESTABLISHED', receiver_acceptance: 'NOT_ESTABLISHED',
    signatureStatus: 'UNSIGNED', authorityProfileRecorded: false, sent: false, grantsAuthority: false, executionAllowed: false,
    includeAfterReview: ['Re-run the pinned receiver against the retained source bytes', 'Check the model, method, input revision and actual denominators', 'Qualify the reviewer, current mandate, conflicts and permitted scope', 'Bind any later decision to this exact artifact and record receiver read-back separately'],
    notice: 'Local unsent review draft. The panel hashes the imported file and checks its structure; it does not re-run EvalHub, verify a source signature, create a human decision or send evidence to a receiver.',
  };
}
