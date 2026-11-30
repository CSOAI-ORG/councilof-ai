// Local private benchmark revisions and deterministic arithmetic only.
// Scoring functions below are copied verbatim from the pinned public Forecast Replay.
// No network, storage, model invocation, authority, signing or publication.
export const FORECAST_SCHEMA = "csoai.paired-forecast-revision/1";
export const FORECAST_LIMITS = Object.freeze({
  inputBytes: 65536, importBytes: 262144, cases: 200,
  questionBytes: 2000, idBytes: 160, sourceBytes: 1000,
  jsonDepth: 12, jsonNodes: 5000, revisionNumber: 10000,
});
export const FORECAST_SCORER_PIN = Object.freeze({
  repository: "CSOAI-ORG/councilof-ai",
  commit: "50ee18b9cfa981a11684b85fa48a86cbb6f8f4d6",
  path: "public/benchmarks/forecast-replay/index.html",
  source_sha256: "492585a5cf21be62f8473378e0dde3e1dd54f1f3f05600980600902abff8defd",
  metric: "paired-brier-v1",
});
export const SYNTHETIC_FORECAST_TEMPLATE = JSON.stringify({
  study_id: "synthetic-paired-forecast-example",
  question: "Did the explicitly synthetic event occur?",
  method: { scope: "Synthetic arithmetic example; outcomes are supplied, not independently verified." },
  cases: [
    { id: "synthetic-no", source: "urn:csoai:synthetic:no", outcome: 0, reference: 0.5, candidate: 0.25 },
    { id: "synthetic-yes", source: "urn:csoai:synthetic:yes", outcome: 1, reference: 0.5, candidate: 0.75 },
    { id: "synthetic-unresolved", source: "urn:csoai:synthetic:unresolved", outcome: null, reference: 0.5, candidate: 0.5 },
  ],
}, null, 2);

const FIXED = Object.freeze({
  visibility: "private", classification: "PROPOSED", test_state: "NOT_RUN",
  human_review: "UNASSIGNED", rights_review: "UNREVIEWED",
  execute_authorized: false, publication_authorized: false,
  gspc_admitted: false, independently_verified: false,
  input_provenance: "USER_SUPPLIED_UNVERIFIED",
  source_provenance: "UNSIGNED_METADATA_NOT_INDEPENDENTLY_VERIFIED",
});
const SOURCE_KEYS = ["repository", "revision", "snapshot_sha256", "observed_at"];
const SCORER_KEYS = ["repository", "commit", "path", "source_sha256", "metric"];
const BODY_KEYS = ["schema", "revision_number", "predecessor_id", ...Object.keys(FIXED),
  "source", "scorer", "input_sha256", "input_text"];
const ENVELOPE_KEYS = [...BODY_KEYS, "revision_sha256", "revision_id"];
const HEX256 = /^[a-f0-9]{64}$/;
const REVISION_ID = /^csoai:forecast-revision:sha256:[a-f0-9]{64}$/;
const encoder = new TextEncoder();

function requireThat(value, message) { if (!value) throw new Error(message); }
function object(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value)
    && Object.getPrototypeOf(value) === Object.prototype;
}
function exactKeys(value, keys, label) {
  requireThat(object(value), label + " must be a JSON object.");
  const descriptors = Object.getOwnPropertyDescriptors(value);
  const actual = Reflect.ownKeys(descriptors);
  requireThat(actual.length === keys.length && keys.every(key => Object.hasOwn(descriptors, key))
    && actual.every(key => typeof key === "string" && keys.includes(key)
      && descriptors[key].enumerable && Object.hasOwn(descriptors[key], "value")),
    label + " has missing or unsupported fields.");
}
function wellFormed(value) {
  for (let index = 0; index < value.length; index++) {
    const code = value.charCodeAt(index);
    if (code >= 0xd800 && code <= 0xdbff) {
      const next = value.charCodeAt(++index);
      if (!(next >= 0xdc00 && next <= 0xdfff)) return false;
    } else if (code >= 0xdc00 && code <= 0xdfff) return false;
  }
  return true;
}
function boundedText(value, maximum, label, allowBlank = false) {
  requireThat(typeof value === "string" && wellFormed(value), label + " must be valid Unicode text.");
  requireThat(value.length <= maximum && encoder.encode(value).byteLength <= maximum,
    label + " exceeds the " + maximum + "-byte limit.");
  requireThat(allowBlank || value.trim().length > 0, label + " cannot be blank.");
}
function parseJSON(text, limit, label) {
  boundedText(text, limit, label);
  try { return JSON.parse(text); }
  catch { throw new Error(label + " must contain valid JSON."); }
}
function boundedJSON(root) {
  const pending = [{ value: root, depth: 0 }]; let nodes = 0;
  while (pending.length) {
    const { value, depth } = pending.pop();
    requireThat(++nodes <= FORECAST_LIMITS.jsonNodes, "Input JSON contains too many values.");
    requireThat(depth <= FORECAST_LIMITS.jsonDepth, "Input JSON nesting exceeds 12 levels.");
    if (typeof value === "string") requireThat(wellFormed(value), "Input JSON contains invalid Unicode text.");
    if (value && typeof value === "object") {
      for (const key of Object.keys(value)) {
        requireThat(wellFormed(key), "Input JSON contains an invalid Unicode key.");
        pending.push({ value: value[key], depth: depth + 1 });
      }
    }
  }
}
function parseForecastInput(inputText) {
  const data = parseJSON(inputText, FORECAST_LIMITS.inputBytes, "Benchmark input");
  requireThat(object(data), "Benchmark input must be a JSON object.");
  boundedJSON(data);
  boundedText(data.question, FORECAST_LIMITS.questionBytes, "Question");
  requireThat(Array.isArray(data.cases) && data.cases.length > 0, "Supply at least one case.");
  requireThat(data.cases.length <= FORECAST_LIMITS.cases, "Use at most 200 cases per local benchmark.");
  const ids = new Set(); let paired = 0;
  for (const row of data.cases) {
    requireThat(object(row), "Each case must be a JSON object.");
    boundedText(row.id, FORECAST_LIMITS.idBytes, "Case ID");
    requireThat(!ids.has(row.id), "Each case needs a unique text ID.");
    ids.add(row.id);
    boundedText(row.source, FORECAST_LIMITS.sourceBytes, "Case source");
    requireThat([0, 1, null].includes(row.outcome), "Outcome must be 0, 1 or null for " + row.id + ".");
    for (const key of ["reference", "candidate"]) {
      const value = row[key];
      requireThat(value === null || (Number.isFinite(value) && value >= 0 && value <= 1),
        key + " must be a probability from 0 to 1 or null for " + row.id + ".");
    }
    if (row.outcome !== null && row.reference !== null && row.candidate !== null) paired++;
  }
  return { data, summary: { question: data.question, total: data.cases.length, paired,
    missingRows: data.cases.length - paired } };
}
export function inspectForecastInput(inputText) {
  return Object.freeze(parseForecastInput(inputText).summary);
}
function sourcePin(value) {
  exactKeys(value, SOURCE_KEYS, "Source pin");
  boundedText(value.repository, 150, "Source repository");
  requireThat(/^[A-Za-z0-9_-][A-Za-z0-9_.-]*\/[A-Za-z0-9_-][A-Za-z0-9_.-]*$/.test(value.repository),
    "Source repository must have an owner/name.");
  requireThat(typeof value.revision === "string" && /^[a-f0-9]{40}$/.test(value.revision),
    "Source revision must be a full lowercase Git commit.");
  requireThat(typeof value.snapshot_sha256 === "string" && HEX256.test(value.snapshot_sha256),
    "Source snapshot must have a lowercase SHA-256 digest.");
  const date = value.observed_at;
  requireThat(typeof date === "string" && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,3})?Z$/.test(date)
    && Number.isFinite(Date.parse(date))
    && new Date(date).toISOString().slice(0, 19) === date.slice(0, 19),
    "Source observation time must be a valid UTC timestamp.");
  return { repository: value.repository, revision: value.revision,
    snapshot_sha256: value.snapshot_sha256, observed_at: value.observed_at };
}
function deepFreeze(value) {
  if (value && typeof value === "object" && !Object.isFrozen(value)) {
    Object.values(value).forEach(deepFreeze); Object.freeze(value);
  }
  return value;
}
async function hash(text) {
  requireThat(globalThis.crypto?.subtle, "SHA-256 requires a secure browser context.");
  const result = await globalThis.crypto.subtle.digest("SHA-256", encoder.encode(text));
  return [...new Uint8Array(result)].map(value => value.toString(16).padStart(2, "0")).join("");
}
function body(inputText, source, revisionNumber, predecessorId, inputHash) {
  return { schema: FORECAST_SCHEMA, revision_number: revisionNumber, predecessor_id: predecessorId,
    ...FIXED, source, scorer: { ...FORECAST_SCORER_PIN }, input_sha256: inputHash, input_text: inputText };
}
// This explicit schema-v1 tuple is the identity format. It is not RFC 8785/JCS.
function identityText(value) {
  return FORECAST_SCHEMA + "\n" + JSON.stringify([
    value.schema, value.revision_number, value.predecessor_id,
    ...Object.keys(FIXED).map(key => value[key]),
    SOURCE_KEYS.map(key => value.source[key]),
    SCORER_KEYS.map(key => value.scorer[key]),
    value.input_sha256, value.input_text,
  ]);
}
async function seal(value) {
  const digest = await hash(identityText(value));
  return deepFreeze({ ...value, revision_sha256: digest,
    revision_id: "csoai:forecast-revision:sha256:" + digest });
}
async function validateRevision(value) {
  exactKeys(value, ENVELOPE_KEYS, "Revision");
  requireThat(value.schema === FORECAST_SCHEMA, "Unsupported forecast revision schema.");
  for (const [key, expected] of Object.entries(FIXED)) {
    requireThat(value[key] === expected, "Revision " + key + " must retain its private, unapproved state.");
  }
  requireThat(Number.isSafeInteger(value.revision_number) && value.revision_number >= 1
    && value.revision_number <= FORECAST_LIMITS.revisionNumber, "Invalid revision number.");
  requireThat(value.revision_number === 1 ? value.predecessor_id === null
    : typeof value.predecessor_id === "string" && REVISION_ID.test(value.predecessor_id),
    "Revision predecessor does not match its position.");
  const source = sourcePin(value.source);
  exactKeys(value.scorer, SCORER_KEYS, "Scorer pin");
  for (const key of SCORER_KEYS) requireThat(value.scorer[key] === FORECAST_SCORER_PIN[key],
    "Unsupported scorer pin.");
  requireThat(typeof value.input_sha256 === "string" && HEX256.test(value.input_sha256), "Invalid input digest.");
  requireThat(typeof value.revision_sha256 === "string" && HEX256.test(value.revision_sha256), "Invalid revision digest.");
  requireThat(typeof value.revision_id === "string" && REVISION_ID.test(value.revision_id), "Invalid revision ID.");
  requireThat(value.predecessor_id !== value.revision_id, "A revision cannot be its own predecessor.");
  parseForecastInput(value.input_text);
  // Copy all primitives and nested metadata synchronously, before hashing awaits.
  const snapshot = body(value.input_text, source, value.revision_number, value.predecessor_id, value.input_sha256);
  const expectedDigest = value.revision_sha256, expectedId = value.revision_id;
  requireThat(await hash(snapshot.input_text) === snapshot.input_sha256, "Benchmark input digest mismatch.");
  const verified = await seal(snapshot);
  requireThat(verified.revision_sha256 === expectedDigest && verified.revision_id === expectedId,
    "Revision metadata or digest mismatch.");
  return verified;
}
export async function createForecastRevision(inputText, source) {
  parseForecastInput(inputText);
  const pinned = sourcePin(source);
  return seal(body(inputText, pinned, 1, null, await hash(inputText)));
}
export async function importForecastRevision(serialized) {
  return validateRevision(parseJSON(serialized, FORECAST_LIMITS.importBytes, "Revision file"));
}
export async function importForecastRevisionBytes(buffer) {
  let byteLength;
  try {
    byteLength = ArrayBuffer.isView(buffer) ? buffer.byteLength
      : Object.getOwnPropertyDescriptor(ArrayBuffer.prototype, "byteLength").get.call(buffer);
  } catch { throw new Error("Revision file must provide UTF-8 bytes."); }
  requireThat(byteLength <= FORECAST_LIMITS.importBytes,
    "Revision file exceeds the " + FORECAST_LIMITS.importBytes + "-byte limit.");
  let serialized;
  // Consume a leading BOM as File.text() did, but never replace malformed bytes.
  try { serialized = new TextDecoder("utf-8", { fatal: true }).decode(buffer); }
  catch { throw new Error("Revision file must use valid UTF-8 text."); }
  return importForecastRevision(serialized);
}
export async function reviseForecastRevision(previous, inputText) {
  // Capture the next input before awaiting validation of the immutable parent.
  parseForecastInput(inputText);
  const parent = await validateRevision(previous);
  requireThat(parent.input_text !== inputText, "Change the benchmark input before creating a new revision.");
  requireThat(parent.revision_number < FORECAST_LIMITS.revisionNumber, "The revision limit has been reached.");
  return seal(body(inputText, { ...parent.source }, parent.revision_number + 1,
    parent.revision_id, await hash(inputText)));
}
export async function exportForecastRevision(revision) {
  return JSON.stringify(await validateRevision(revision), null, 2) + "\n";
}

function score(data){
 if(typeof data.question!=='string'||!data.question.trim()||!Array.isArray(data.cases)||!data.cases.length)throw Error('Supply a question and at least one case.');
 const ids=new Set(), rows=[];let a=0,b=0,used=0;
 for(const row of data.cases){
  if(!row||typeof row.id!=='string'||!row.id.trim()||ids.has(row.id)||typeof row.source!=='string'||!row.source.trim())throw Error('Each case needs a unique text ID and a source.');
  ids.add(row.id);
  if(![0,1,null].includes(row.outcome))throw Error('Invalid outcome for '+row.id);
  for(const v of [row.reference,row.candidate])if(v!==null&&!(Number.isFinite(v)&&v>=0&&v<=1))throw Error('Invalid probability for '+row.id);
  const missing=['outcome','reference','candidate'].filter(k=>row[k]===null);
  const loss=v=>(v-row.outcome)**2;
  if(!missing.length){used++;a+=loss(row.reference);b+=loss(row.candidate)}
  rows.push({id:row.id,missing,reference_loss:missing.length?null:loss(row.reference),candidate_loss:missing.length?null:loss(row.candidate)});
 }
 return {metric:'paired-brier-v1',total:rows.length,paired:used,reference:used?a/used:null,candidate:used?b/used:null,rows};
}
function sameJSON(left,right){
 if(left===right)return true;
 if(left===null || right===null || typeof left!=='object' || typeof right!=='object')return false;
 if(Array.isArray(left)!==Array.isArray(right))return false;
 const keys=Object.keys(right);
 return keys.length===Object.keys(left).length && keys.every(key=>Object.hasOwn(left,key) && sameJSON(left[key],right[key]));
}

export async function runForecastRevision(revision) {
  const verified = await validateRevision(revision);
  const result = score(JSON.parse(verified.input_text));
  return deepFreeze({ scope: "private exploratory replay", input_sha256: verified.input_sha256,
    input_text: verified.input_text, result });
}
export async function exportForecastReceipt(receipt) {
  exactKeys(receipt, ["scope", "input_sha256", "input_text", "result"], "Comparison receipt");
  requireThat(receipt.scope === "private exploratory replay", "Unsupported comparison receipt scope.");
  const inputText = receipt.input_text, expectedHash = receipt.input_sha256;
  const { data } = parseForecastInput(inputText);
  const result = score(data);
  requireThat(sameJSON(receipt.result, result), "Reported result differs from the recomputed scores.");
  requireThat(await hash(inputText) === expectedHash, "Input digest mismatch. Check the original evidence file.");
  return JSON.stringify({ scope: "private exploratory replay", input_sha256: expectedHash,
    input_text: inputText, result }, null, 2);
}
