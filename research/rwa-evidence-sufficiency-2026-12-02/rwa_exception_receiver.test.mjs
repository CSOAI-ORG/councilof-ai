import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {inspectCasePack} from "./rwa_exception_receiver.mjs";

const read=f=>JSON.parse(readFileSync(new URL("./"+f,import.meta.url),"utf8"));
const graph=read("rwa-rlusd-evidence-thread.json");
const capsules=read("rwa-venturi-capsule-research.json");
const pub=read("rwa-exception-public-triage.json");
const sim=read("rwa-exception-consequential-review-simulation.json");
const clone=x=>structuredClone(x);
function verify(x,g=graph,c=capsules){return inspectCasePack(x,g,c);}
function deny(x,k,g=graph,c=capsules){
 const r=verify(x,g,c);
 assert.equal(r.state,"REJECT_OR_HOLD_FALSE_CASE_HANDOFF",JSON.stringify(r));
 assert.ok(r.errors.some(e=>e.includes(k)),r.errors.join(" | "));
}
test("public mode no live H.I.M. cases; original canonical proofs checked",()=>{
 const r=verify(pub);
 assert.equal(r.state,"SOURCE_BOUND_CANDIDATES_REPLAYED_NOT_SUBMITTED");
 assert.equal(r.errors.length,0);
 assert.equal(r.canonical_evidence_verified,true);
 assert.equal(r.actual_him_case_created,false);
});
test("hypothetical collateral review adds exactly two UNASSIGNED candidates",()=>{
 const r=verify(sim);
 assert.equal(r.state,"SOURCE_BOUND_CANDIDATES_REPLAYED_NOT_SUBMITTED");
 assert.equal(sim.human_candidate_count,2);
 assert.equal(sim.cases_submitted_to_him,0);
});
test("regular ledger index change must never become human escalation",()=>{
 const q=clone(pub);q.monitoring[0].new_professional_review_tasks=1;
 deny(q,"ROUTINE_LEDGER_FALSE_ESCALATION");
});
test("identical current terms cannot become a legal case",()=>{
 const q=clone(pub);q.monitoring[1].state="NEW_LAW_APPLIES";
 deny(q,"TERMS_UNCHANGED_FALSE_ESCALATION");
});
test("future US OCC rule not current permission",()=>{
 const q=clone(pub);q.regulatory_future[0].human_review_request_now=true;
 deny(q,"FUTURE_LAW_INCORRECTLY_OPERATIVE");
});
test("proposed NYDFS source fetch 403 cannot be called verified legal text",()=>{
 const q=clone(pub);q.source_recoveries[0].source_bytes_sha256="a".repeat(64);
 deny(q,"SOURCE_DIGEST_OR_UNAVAILABLE_MISREPRESENTED");
});
test("source drift must preserve actual source-byte digest",()=>{
 const q=clone(pub);q.review_candidates[0].source_bytes_sha256="a".repeat(64);
 deny(q,"CASE_ID_UNQUALIFIED");
});
test("forged private human identity cannot appear",()=>{
 const q=clone(sim);q.review_candidates[1].assigned_reviewer_identity="SOMEONE";
 deny(q,"FABRICATED_AUTHORITY");
});
test("forged institutional mandate cannot appear",()=>{
 const q=clone(sim);q.review_candidates[1].authenticated_institutional_mandate=true;
 deny(q,"FABRICATED_AUTHORITY");
});
test("forged MEOK/HIM case cannot appear",()=>{
 const q=clone(sim);q.review_candidates[1].real_HIM_case_created=true;
 deny(q,"FABRICATED_AUTHORITY");
});
test("signed research capsule cannot become true from a flag",()=>{
 const q=clone(sim);q.signed_or_scitt_registered=true;
 deny(q,"AUTHORITY_OR_EFFECT_OVERCLAIM");
});
test("simulated pledge cannot transfer assets",()=>{
 const q=clone(sim);q.asset_trade_or_customer_redemption_performed=true;
 deny(q,"AUTHORITY_OR_EFFECT_OVERCLAIM");
});
test("automatic correction cannot be claimed by case only",()=>{
 const q=clone(sim);q.corrected_historical_capsules=true;
 deny(q,"AUTHORITY_OR_EFFECT_OVERCLAIM");
});
test("forged finance delivery cannot be claimed by prospective human case",()=>{
 const q=clone(sim);q.review_candidates[0].actual_asset_or_money_effect=true;
 deny(q,"FABRICATED_AUTHORITY");
});
test("changing original source/root references is rejected",()=>{
 const q=clone(pub);q.original_evidence_graph_sha256="f".repeat(64);
 deny(q,"SOURCE_ROOTS");
});
test("changing canonical source graph is rejected before evaluating prospective queue",()=>{
 const g=clone(graph);g.thread.asset_transfer=true;
 const r=verify(pub,g,capsules);
 assert.equal(r.state,"REJECT_UNQUALIFIED_CANONICAL_SOURCES");
});
test("changing Venturi capsule source is rejected before assessing queue",()=>{
 const c=clone(capsules);c.capsules[1].claim.statement="paid compliance approval";
 const r=verify(pub,graph,c);
 assert.equal(r.state,"REJECT_UNQUALIFIED_CANONICAL_SOURCES");
});
test("extra sensitive person/contact field rejected",()=>{
 const q=clone(sim);q.review_candidates[0].email="sensitive@example.com";
 deny(q,"CASE_KEYS");
});
test("duplicate case ID refused even if other attributes differ",()=>{
 const q=clone(sim);q.review_candidates[1].case_id=q.review_candidates[0].case_id;
 deny(q,"CASE_ID_UNQUALIFIED");
});
test("arbitrary execution mode rejected",()=>{
 const q=clone(sim);q.mode="REAL_CUSTODIAN_SETTLEMENT";
 deny(q,"MODE");
});
test("false public research labelled real human count refused",()=>{
 const q=clone(pub);q.human_candidate_count=20;
 deny(q,"HUMAN_CANDIDATES_UNBOUNDED_OR_WRONG");
});
test("unknown brand, buyer or asset source cannot appear as event link",()=>{
 const q=clone(sim);q.review_candidates[1].source_evidence_event_ids=["sha256:"+"a".repeat(64)];
 deny(q,"BAD_EVIDENCE_REFERENCE");
});
test("all change tickets stay bounded and contain no accepted owner",()=>{
 const q=sim;
 assert.equal(new Set([...q.review_candidates,...q.source_recoveries].map(x=>x.case_id)).size,5);
 for(const x of [...q.review_candidates,...q.source_recoveries]){
  assert.equal(x.scope,"HISTORICAL_PUBLIC_RESEARCH_ONLY");
  assert.equal(x.assigned_reviewer_identity,null);
  assert.equal(x.actual_asset_or_money_effect,false);
 }
});
test("no genuine signatures, institutional effect or private data read",()=>{
 for(const x of [pub,sim]){
  const r=verify(x);
  assert.equal(r.human_effect_performed,undefined);
  assert.equal(r.financial_effect,false);
  assert.equal(r.institution_mandate_qualified,false);
  assert.equal(r.correction_published,false);
 }
});
