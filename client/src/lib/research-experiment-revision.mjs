// Local unsigned file integrity only. No network, storage, scorer, or authority service.
import { createResearchDraft, validateSavedResearchDraft } from "./research-experiment-draft.mjs";

export const MAX_BENCHMARK_BYTES = 512 * 1024;
export const MAX_BENCHMARK_CASES = 1000;
export const MAX_PREVIEW_CASES = 20;
// An input is JSON-escaped into revision_text, then escaped into the outer file.
// Four times the input bound plus metadata covers every file this writer emits.
export const MAX_REVISION_BYTES = 4 * MAX_BENCHMARK_BYTES + 64 * 1024;
const hashPattern = /^[a-f0-9]{64}$/;
const FILE_SCHEMA = "csoai.experiment-studio-file/0.1";
const REVISION_SCHEMA = "csoai.experiment-studio-revision/0.1";
export const PAIRED_METHOD = Object.freeze({
  metric: "paired-brier-v1",
  missingness: "complete-pairs-only",
  case_identity: "exact-raw-string",
  input_identity: "exact-utf8-text",
  scorer_path: "public/benchmarks/forecast-replay/index.html",
  scorer_revision: "f1903a690d30cc4b6af96e817fd2657f1589985a",
  scorer_sha256: "492585a5cf21be62f8473378e0dde3e1dd54f1f3f05600980600902abff8defd",
});

function requireThat(ok, message) { if (!ok) throw Error(message); }
function object(value) { return value !== null && typeof value === "object" && !Array.isArray(value) && Object.getPrototypeOf(value) === Object.prototype; }
function exactKeys(value, keys) { return object(value) && Object.keys(value).length === keys.length && keys.every(key => Object.hasOwn(value, key)); }
function bytes(text) { return new TextEncoder().encode(text); }
function wellFormed(text) {
  if (typeof text !== "string") return false;
  for (let i = 0; i < text.length; i++) {
    const unit = text.charCodeAt(i);
    if (unit >= 0xd800 && unit <= 0xdbff) {
      const next = text.charCodeAt(++i);
      if (!(next >= 0xdc00 && next <= 0xdfff)) return false;
    } else if (unit >= 0xdc00 && unit <= 0xdfff) return false;
  }
  return true;
}
function boundedText(text, limit, message) {
  requireThat(wellFormed(text), "Use well-formed Unicode text without unpaired surrogates.");
  requireThat(typeof text === "string" && text.length <= limit && bytes(text).length <= limit, message);
}
function freeze(value) {
  if (value && typeof value === "object") { Object.values(value).forEach(freeze); Object.freeze(value); }
  return value;
}

export async function sha256Text(text) {
  requireThat(wellFormed(text), "Use well-formed Unicode text without unpaired surrogates.");
  const digest = await globalThis.crypto.subtle.digest("SHA-256", bytes(text));
  return Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, "0")).join("");
}

// Only validates the existing scorer's input shape and produces a bounded preview.
// It performs no loss calculation; Forecast Replay remains the scoring surface.
export function previewPairedForecast(text) {
  boundedText(text, MAX_BENCHMARK_BYTES, "Forecast input must be at most 512 KiB of UTF-8 JSON.");
  let data;
  try { data = JSON.parse(text); } catch { throw Error("Forecast input must be valid JSON."); }
  requireThat(object(data) && typeof data.question === "string" && data.question.trim() && Array.isArray(data.cases) && data.cases.length > 0, "Supply a question and at least one case.");
  requireThat(wellFormed(data.question), "The forecast question must use well-formed Unicode.");
  requireThat(data.cases.length <= MAX_BENCHMARK_CASES, "Use at most 1,000 forecast cases in this local builder.");
  const ids = new Set(), rows = [];
  let paired = 0;
  for (const [index, row] of data.cases.entries()) {
    requireThat(object(row) && typeof row.id === "string" && row.id.trim() && !ids.has(row.id) && typeof row.source === "string" && row.source.trim(), `Case ${index + 1} needs a unique text ID and a source.`);
    requireThat(wellFormed(row.id) && wellFormed(row.source), `Case ${index + 1} ID and source must use well-formed Unicode.`);
    ids.add(row.id);
    requireThat([0, 1, null].includes(row.outcome), `Case ${index + 1} needs outcome 0, 1 or null.`);
    requireThat([row.reference, row.candidate].every(value => value === null || (typeof value === "number" && Number.isFinite(value) && value >= 0 && value <= 1)), `Case ${index + 1} needs probabilities from 0 to 1 or null.`);
    const missing = ["outcome", "reference", "candidate"].filter(key => row[key] === null);
    if (!missing.length) paired++;
    if (rows.length < MAX_PREVIEW_CASES) rows.push({ id: row.id, outcome: row.outcome, reference: row.reference, candidate: row.candidate, missing });
  }
  return freeze({ question: data.question, total: data.cases.length, paired, excluded: data.cases.length - paired, rows });
}

function validatePayload(payload) {
  requireThat(exactKeys(payload, ["schema", "predecessor_sha256", "draft", "method", "benchmark_input_text"]) && payload.schema === REVISION_SCHEMA, "Unsupported private revision fields or version.");
  requireThat(payload.predecessor_sha256 === null || (typeof payload.predecessor_sha256 === "string" && hashPattern.test(payload.predecessor_sha256)), "Invalid predecessor digest.");
  const draft = validateSavedResearchDraft(payload.draft);
  requireThat([draft.question, draft.baseline, draft.candidate, ...Object.values(draft.source).filter(value => typeof value === "string")].every(wellFormed), "Saved draft metadata must use well-formed Unicode.");
  if (draft.metric !== "paired_brier") {
    requireThat(payload.method === null && payload.benchmark_input_text === null, "Ordinary plans cannot contain a forecast method or dataset.");
    return null;
  }
  requireThat(exactKeys(payload.method, Object.keys(PAIRED_METHOD)) && Object.entries(PAIRED_METHOD).every(([key, value]) => payload.method[key] === value), "Unsupported paired-forecast method or source pin.");
  const preview = previewPairedForecast(payload.benchmark_input_text);
  requireThat(preview.question === draft.question, "The JSON question must exactly match the research question.");
  requireThat(preview.total === draft.planned_sample_size, "The forecast case count must match the saved plan.");
  return preview;
}

export async function createPrivateRevision(projection, repository, input, benchmarkText = null, predecessor = null, now = Date.now()) {
  const draft = createResearchDraft(projection, repository, input, now);
  requireThat(draft.metric === "paired_brier" || benchmarkText === null, "Ordinary plans cannot contain a forecast dataset.");
  const payload = {
    schema: REVISION_SCHEMA,
    predecessor_sha256: predecessor,
    draft,
    method: draft.metric === "paired_brier" ? { ...PAIRED_METHOD } : null,
    benchmark_input_text: draft.metric === "paired_brier" ? benchmarkText : null,
  };
  const preview = validatePayload(payload);
  const revisionText = JSON.stringify(payload, null, 2) + "\n";
  const sha256 = await sha256Text(revisionText);
  const fileText = JSON.stringify({ schema: FILE_SCHEMA, revision_text: revisionText, revision_sha256: sha256 }, null, 2) + "\n";
  boundedText(fileText, MAX_REVISION_BYTES, "Private revision file exceeds its import limit.");
  return freeze({ fileText, revisionText, sha256, payload, preview });
}

export function decodePrivateRevision(buffer) {
  requireThat(buffer instanceof ArrayBuffer || ArrayBuffer.isView(buffer), "Choose a local revision file.");
  requireThat(buffer.byteLength <= MAX_REVISION_BYTES, "Private revision file is too large (maximum 2,162,688 bytes).");
  // Keep a UTF-8 BOM if present so a redownload retains the original bytes.
  try { return new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(buffer); }
  catch { throw Error("Private revision must use valid UTF-8 text."); }
}

export async function reopenPrivateRevision(fileText) {
  boundedText(fileText, MAX_REVISION_BYTES, "Private revision file is too large (maximum 2,162,688 bytes).");
  let file;
  try { file = JSON.parse(fileText.startsWith("\uFEFF") ? fileText.slice(1) : fileText); } catch { throw Error("Choose a valid private revision JSON file."); }
  requireThat(exactKeys(file, ["schema", "revision_text", "revision_sha256"]) && file.schema === FILE_SCHEMA && typeof file.revision_text === "string" && typeof file.revision_sha256 === "string" && hashPattern.test(file.revision_sha256), "Choose a saved private revision; ordinary plan drafts do not include a revision digest.");
  const actual = await sha256Text(file.revision_text);
  requireThat(actual === file.revision_sha256, "Revision digest mismatch. The saved content changed.");
  let payload;
  try { payload = JSON.parse(file.revision_text); } catch { throw Error("Invalid revision payload JSON."); }
  const preview = validatePayload(payload);
  requireThat(payload.predecessor_sha256 !== actual, "A revision cannot be its own predecessor.");
  // Preserve the exact loaded UTF-8 file text, including whitespace and key order.
  return freeze({ fileText, revisionText: file.revision_text, sha256: actual, payload, preview });
}

export function revisionDraftInput(revision) {
  const d = revision.payload.draft;
  return { role: d.role, question: d.question, baseline: d.baseline, candidate: d.candidate, metric: d.metric, direction: d.direction, threshold: String(d.threshold), sampleSize: String(d.planned_sample_size) };
}
