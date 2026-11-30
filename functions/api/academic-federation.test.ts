import { describe, expect, it, vi } from "vitest";
import capsule from "../../research/academic-federated-replay-2026-11-30/a2a-33-batch.task.json";
import law from "../../research/academic-federated-replay-2026-11-30/uk-legislation-source.task.json";
import { SCHEMA, SUBMISSION_SCHEMA, evaluateSubmission, onRequestGet, onRequestHead, onRequestPost, pinsValid } from "./academic-federation";

const URL="https://councilof.ai/api/academic-federation";
const PINS={
  "a2a-33-batch":"9f7d5a50e610941e29a73f2cb0e8c92d089833699672ab00a89bb5cd31824fa2",
  "uk-legislation-source":"3012e08acb650869b706592499837cab02eea8e4a6c7339995c318f53eec713a",
};
function request(task: typeof capsule | typeof law = capsule, overrides: Record<string,unknown>={}) {
  return {
    schema:SUBMISSION_SCHEMA,task_id:task.task_id,
    task_sha256:PINS[task.task_id as keyof typeof PINS],
    observed_sha256:task.source.sha256,
    provenance_kind:"SELF_REPORTED",
    claims_execution_approval:false,
    claims_certification:false,
    ...overrides,
  };
}
async function post(body:unknown, headers:Record<string,string>={}) {
  const req=new Request(URL,{method:"POST",headers:{"content-type":"application/json",...headers},body:JSON.stringify(body)});
  const res=await onRequestPost({request:req});
  return {res,body:await res.json()};
}
describe("Academic contributor research endpoint",()=>{
 it("publishes exactly the two source-pinned tasks and existing URLs",async()=>{
   expect(pinsValid()).toBe(true);
   const res=onRequestGet(); const x=await res.json();
   expect(res.status).toBe(200);
   expect(x.schema).toBe(SCHEMA);
   expect(x.state).toBe("PUBLIC_RESEARCH_ONLY");
   expect(x.tasks).toHaveLength(2);
   expect(x.tasks.map((t:{id:string})=>t.id)).toEqual(["a2a-33-batch","uk-legislation-source"]);
   expect(x.existing_systems.board).toBe("/api/gspc");
   expect(x.existing_systems.research_commons).toBe("/api/research-commons");
   expect(x.existing_systems.academy).toBe("/academy/");
   expect(x.operations.participant_storage).toBe(false);
   expect(x.operations.new_signatures).toBe(false);
   expect(x.operations.live_legal_applicability).toBe(false);
 });
 it("uses HEAD with same status/headers and empty body",async()=>{
   const res=await onRequestHead({request:new Request(URL,{method:"HEAD"})});
   expect(res.status).toBe(200);
   expect(await res.text()).toBe("");
   expect(res.headers.get("cache-control")).toContain("max-age=300");
 });
 it("is server-side static: no actual remote fetch from GET",()=>{
   const fetchSpy=vi.spyOn(globalThis,"fetch").mockImplementation(()=>{throw Error("never fetch");});
   expect(onRequestGet().status).toBe(200);
   expect(fetchSpy).not.toHaveBeenCalled();
   fetchSpy.mockRestore();
 });
 it("rejects forged claim to a Council signature, human or certification by construction",()=>{
   const x=evaluateSubmission(request());
   expect(x.state).toBe("REPORTED_HASH_MATCH_NOT_ATTESTED");
   for(const key of ["server_observed_source_bytes","independent_reproduction","signed_or_timestamped","gspc_measurement_admission","qualified_human_present","operational_authority","legal_applicability_established","certification_issued","evidence_stored"])
     expect(x[key]).toBe(false);
 });
 it("requires genuinely independent replay despite digest match",async()=>{
   const {res,body}=await post(request());
   expect(res.status).toBe(200);
   expect(res.headers.get("cache-control")).toBe("no-store");
   expect(body.state).toBe("REPORTED_HASH_MATCH_NOT_ATTESTED");
   expect(body.scope).toBe("SELF_REPORTED_DIGEST_ONLY");
 });
 it("holds official law despite a digest match",async()=>{
   const {res,body}=await post(request(law));
   expect(res.status).toBe(200);
   expect(body.state).toBe("HOLD_QUALIFIED_LEGAL_REVIEW");
   expect(body.legal_applicability_established).toBe(false);
 });
 it("holds changed source and prepares correction, not silent overwrites",async()=>{
   const {body}=await post(request(capsule,{observed_sha256:"a".repeat(64)}));
   expect(body.state).toBe("HOLD_REPORTED_SOURCE_CHANGE");
   expect(body.correction_issued).toBe(false);
   expect(body.gspc_measurement_admission).toBe(false);
 });
 it("refuses wrong task pin",async()=>{
   const {res,body}=await post(request(capsule,{task_sha256:"a".repeat(64)}));
   expect(res.status).toBe(422);
   expect(body.state).toBe("REJECT_UNKNOWN_OR_CHANGED_TASK");
 });
 it("refuses unknown id",async()=>{
   const {body}=await post(request(capsule,{task_id:"other-project"}));
   expect(body.state).toBe("REJECT_UNKNOWN_OR_CHANGED_TASK");
 });
 it("refuses fabricated approval",async()=>{
   const {body}=await post(request(capsule,{claims_execution_approval:true}));
   expect(body.state).toBe("REJECT_FALSE_AUTHORITY");
 });
 it("refuses fabricated certification",async()=>{
   const {body}=await post(request(capsule,{claims_certification:true}));
   expect(body.state).toBe("REJECT_FALSE_AUTHORITY");
 });
 it("never accepts extra personal information or spoofed verifier identities",async()=>{
   const {res,body}=await post(request(capsule,{name:"Alice",email:"private@example.test"}));
   expect(res.status).toBe(422);
   expect(body.state).toBe("REJECT_INVALID_OR_EXCESS_FIELDS");
   expect(JSON.stringify(body)).not.toContain("Alice");
 });
 it("refuses unsupported provenance",async()=>{
   const {body}=await post(request(capsule,{provenance_kind:"INDEPENDENT_VERIFIED"}));
   expect(body.state).toBe("REJECT_INVALID_OR_EXCESS_FIELDS");
 });
 it("refuses malformed digest",async()=>{
   const {body}=await post(request(capsule,{observed_sha256:"bad"}));
   expect(body.state).toBe("REJECT_INVALID_OR_EXCESS_FIELDS");
 });
 it("rejects different-origin submissions",async()=>{
   const {res,body}=await post(request(),{origin:"https://evil.example"});
   expect(res.status).toBe(403);
   expect(body.state).toBe("REJECT_DIFFERENT_ORIGIN");
 });
 it("rejects oversized body before parsing",async()=>{
   const {res,body}=await post(request(capsule,{long:"x".repeat(3000)}));
   expect(res.status).toBe(400);
   expect(body.state).toBe("MAX_2048_BYTES");
 });
 it("rejects non-json content type",async()=>{
   const res=await onRequestPost({request:new Request(URL,{method:"POST",body:"a=1",headers:{"content-type":"text/plain"}})});
   expect(res.status).toBe(400);
   expect((await res.json()).state).toBe("JSON_REQUIRED");
 });
 it("rejects null, arrays and missing fields",()=>{
   expect(evaluateSubmission(null).state).toBe("REJECT_INVALID_OR_EXCESS_FIELDS");
   expect(evaluateSubmission([]).state).toBe("REJECT_INVALID_OR_EXCESS_FIELDS");
   expect(evaluateSubmission({schema:SUBMISSION_SCHEMA}).state).toBe("REJECT_INVALID_OR_EXCESS_FIELDS");
 });
 it("never does council writes or processes private user data",()=>{
   const result=evaluateSubmission(request());
   expect(result.evidence_stored).toBe(false);
   expect(result.gspc_measurement_admission).toBe(false);
 });
});
