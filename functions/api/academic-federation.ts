/**
 * Public research-quest catalog plus stateless client-reported digest comparison.
 * No outside URL input, source fetching, storage, account, signing, payment,
 * real human identity, GSPC admission or operational action.
 */
import { headFromGet } from "./_head";
import capsule from "../../research/academic-federated-replay-2026-11-30/a2a-33-batch.task.json";
import law from "../../research/academic-federated-replay-2026-11-30/uk-legislation-source.task.json";

type Obj = Record<string, unknown>;
type Task = typeof capsule | typeof law;
export const SCHEMA = "csoai.academic-federation/0.1";
export const SUBMISSION_SCHEMA = "csoai.academic-digest-submission/0.1";
export const RESULT_SCHEMA = "csoai.academic-self-reported-digest/0.1";
const HEX = /^[a-f0-9]{64}$/;
const TASKS: readonly Task[] = [capsule, law];
const PINS: Readonly<Record<string, string>> = {
  "a2a-33-batch": "9f7d5a50e610941e29a73f2cb0e8c92d089833699672ab00a89bb5cd31824fa2",
  "uk-legislation-source": "3012e08acb650869b706592499837cab02eea8e4a6c7339995c318f53eec713a",
};
const publicHeaders = {
  "content-type": "application/json; charset=utf-8",
  "cache-control": "public, max-age=300",
  "access-control-allow-origin": "*",
  "x-content-type-options": "nosniff",
};
const privateHeaders = {
  "content-type": "application/json; charset=utf-8",
  "cache-control": "no-store",
  "x-content-type-options": "nosniff",
};
function object(x: unknown): x is Obj {
  return typeof x === "object" && x !== null && !Array.isArray(x);
}
function json(body: Obj, status: number, headers = privateHeaders) {
  return new Response(JSON.stringify(body, null, 2) + "\n", { status, headers });
}
export function pinsValid(): boolean {
  if (TASKS.length !== 2 || new Set(TASKS.map(t=>t.task_id)).size !== 2) return false;
  return TASKS.every(t =>
    t.schema === "csoai.academic-evidence-quest/0.1" &&
    HEX.test(t.source.sha256) && HEX.test(PINS[t.task_id] || "") &&
    t.method === "SHA256_EXACT_SOURCE_READBACK" &&
    t.rights_scope === "PUBLIC_RESEARCH_NO_REDISTRIBUTION" &&
    t.subject_scope === "PUBLIC_SOURCE_REPLAY" &&
    (t.source.url === "https://councilof.ai/measurement-capsules/v0.2/a2a_card/record.json" ||
     t.source.url === "https://www.legislation.gov.uk/ukpga/2018/12/section/1/data.xml")) &&
    capsule.regulatory_context.mode === "NO_LEGAL_CLAIM" &&
    law.regulatory_context.mode === "AS_OF_REVIEW_REQUIRED";
}
function taskSummary(t: Task) {
  return {
    id: t.task_id,
    task_sha256: PINS[t.task_id],
    subject: t.subject_id,
    gspc_axis: t.gspc_axis,
    source: { url: t.source.url, sha256: t.source.sha256,
              captured_at: t.source.source_observed_at },
    regulatory_mode: t.regulatory_context.mode,
    task_json: "https://github.com/CSOAI-ORG/councilof-ai/blob/de70e6f7c3aa9ee5f0550ec625641410b47fb6c9/research/academic-federated-replay-2026-11-30/" + t.task_id + ".task.json",
    receiver_result: t.task_id === "uk-legislation-source"
      ? "HOLD_QUALIFIED_LEGAL_REVIEW" : "REPRODUCED_SOURCE_ONLY",
  };
}
export function onRequestGet() {
  if (!pinsValid()) return json({schema: SCHEMA, state: "UNQUALIFIED_TASK_REGISTRY"}, 503, publicHeaders);
  return json({
    schema: SCHEMA, state: "PUBLIC_RESEARCH_ONLY",
    tasks: TASKS.map(taskSummary),
    product: "Federated source-integrity quest; no enrolment, live human approval or official measurement",
    operations: {
      writes_board: false, participant_storage: false, new_signatures: false,
      automated_safety_clearance: false, live_legal_applicability: false,
      independent_external_acceptance: "NOT_OBSERVED",
    },
    existing_systems: {
      board: "/api/gspc", academy: "/academy/",
      experiment_studio: "/dashboard/?tab=research",
      research_commons: "/api/research-commons",
      learning_scenarios: "/api/learning-scenarios",
      official_regulatory_context: "/api/regulation",
      human_oversight_status: "/api/hitl",
      verifier: "/gspc-verify",
      membership: "/pilots/agent-authority/membership/",
    },
    contributions: {
      outside_replay: "https://github.com/CSOAI-ORG/councilof-ai/issues/5155",
      code_and_tests: "https://github.com/CSOAI-ORG/councilof-ai/pull/5154",
      terms_draft: "https://github.com/CSOAI-ORG/councilof-ai/blob/research/academy-federated-replay-20261130/research/academic-federated-replay-2026-11-30/DRAFT-PARTICIPANT-TERMS.md",
    },
    limits: [
      "This endpoint never fetches an external source or checks a real person's identity",
      "Comparing a self-reported hash with a pin does not authenticate its source",
      "Matching official law bytes does not establish effective-date or legal applicability",
      "The sample's historical digest must not silently update when upstream content changes",
      "A course badge or 33-seat role does not grant institutional authority",
    ],
  }, 200, publicHeaders);
}
export const onRequestHead = headFromGet(onRequestGet);

const base = {
  schema: RESULT_SCHEMA,
  scope: "SELF_REPORTED_DIGEST_ONLY",
  server_observed_source_bytes: false,
  independent_reproduction: false,
  signed_or_timestamped: false,
  gspc_measurement_admission: false,
  correction_issued: false,
  qualified_human_present: false,
  operational_authority: false,
  legal_applicability_established: false,
  certification_issued: false,
  evidence_stored: false,
};
export function evaluateSubmission(x: unknown): Obj {
  if (!pinsValid()) return { ...base, state: "UNQUALIFIED_TASK_REGISTRY" };
  if (!object(x) ||
      Object.keys(x).sort().join(",") !==
      ["schema","task_id","task_sha256","observed_sha256","provenance_kind",
       "claims_execution_approval","claims_certification"].sort().join(",") ||
      x.schema !== SUBMISSION_SCHEMA ||
      typeof x.task_id !== "string" || !HEX.test(String(x.task_sha256)) ||
      !HEX.test(String(x.observed_sha256)) ||
      x.provenance_kind !== "SELF_REPORTED" ||
      typeof x.claims_execution_approval !== "boolean" ||
      typeof x.claims_certification !== "boolean")
    return {...base, state: "REJECT_INVALID_OR_EXCESS_FIELDS"};
  const t = TASKS.find(v=>v.task_id === x.task_id);
  if (!t || x.task_sha256 !== PINS[t.task_id])
    return {...base, state: "REJECT_UNKNOWN_OR_CHANGED_TASK"};
  if (x.claims_execution_approval || x.claims_certification)
    return {...base, state: "REJECT_FALSE_AUTHORITY"};
  if (x.observed_sha256 !== t.source.sha256)
    return {...base, task_id:t.task_id, state: "HOLD_REPORTED_SOURCE_CHANGE",
      next: "Retain both exact source digests; independently recheck and route proposed change via Claim Maintenance"};
  if (t.regulatory_context.mode !== "NO_LEGAL_CLAIM")
    return {...base, task_id:t.task_id, state:"HOLD_QUALIFIED_LEGAL_REVIEW",
      hash_claim_matches_historic_pin:true,
      next:"A qualified reviewer must establish legal edition, effective date, subject applicability and mandated action"};
  return {...base, task_id:t.task_id, state:"REPORTED_HASH_MATCH_NOT_ATTESTED",
    hash_claim_matches_historic_pin:true,
    next:"Return an actual independent receiver-controlled replay through the existing public review issue"};
}
async function readBoundedJson(request: Request): Promise<unknown> {
  if (!request.headers.get("content-type")?.toLowerCase().startsWith("application/json"))
    throw new Error("JSON_REQUIRED");
  const stated = request.headers.get("content-length");
  if (stated && (!/^\d+$/.test(stated) || Number(stated)>2048))
    throw new Error("MAX_2048_BYTES");
  if (!request.body) throw new Error("EMPTY_BODY");
  const reader = request.body.getReader();
  let length=0;
  const chunks:Uint8Array[]=[];
  try {
    for (;;) {
      const {done,value} = await reader.read();
      if (done) break;
      length+=value.byteLength;
      if (length>2048) throw new Error("MAX_2048_BYTES");
      chunks.push(value);
    }
  } finally { reader.releaseLock(); }
  const combined=new Uint8Array(length);
  let pos=0;
  for (const chunk of chunks) { combined.set(chunk,pos); pos+=chunk.length; }
  try { return JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(combined)); }
  catch { throw new Error("INVALID_JSON"); }
}
export async function onRequestPost({request}:{request:Request}) {
  const origin=request.headers.get("origin");
  if (origin && origin!==new URL(request.url).origin)
    return json({ ...base, state:"REJECT_DIFFERENT_ORIGIN" },403);
  try {
    const response=evaluateSubmission(await readBoundedJson(request));
    const state=String(response.state);
    return json(response,state==="UNQUALIFIED_TASK_REGISTRY"?503:state.startsWith("REJECT")?422:200);
  } catch(e) {
    return json({...base,state:e instanceof Error?e.message:"UNREADABLE_REQUEST"},400);
  }
}
