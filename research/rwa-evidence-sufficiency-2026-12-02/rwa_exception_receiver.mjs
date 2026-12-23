#!/usr/bin/env node
/* SPDX-License-Identifier: Apache-2.0
 * Independent read-only verifier for source-pinned RWA potential human cases.
 * Validates canonical Evidence Fabric and native Venturi inputs FIRST.
 * Does not call an authenticated H.I.M. endpoint, register a decision,
 * sign, send messages, access private client data or execute effects.
 */
import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {verifyThread} from "./rwa_temporal_graph_receiver.mjs";
import {validateBatch} from "./rwa_venturi_research_receiver.mjs";

const SCHEMA="csoai.rwa-him-source-change-review-candidates/0.1";
const CASE_SCHEMA="csoai.rwa-unassigned-review-candidate/0.1";
const SUBJECT="RLUSD::XRPL::Ripple-public-source-study";
const GRAPH="d9085520eb383f6ef6b1fd0fb923cf91e399f825eb6dea1eadf0c1b800361555";
const CAPSULE_ROOT="1b9c775b00ad34d9d76d3bc7d5ec5c0d7e54db18529e5552a4c3c614d1bc3c0e";
const HEX=/^[a-f0-9]{64}$/;
const CASE_ID=/^rwa-[a-f0-9]{24}$/;
const MODES=new Set(["PUBLIC_RESEARCH_ONLY","PLEDGE_REVIEW_SIMULATION","REDEEM_REVIEW_SIMULATION"]);
const ALLOWED_CASE_KEYS=[
  "schema","case_id","subject","routing_class","issue_kind","topic","scope",
  "proposed_owner_role","reason","source_bytes_sha256",
  "source_bytes_verified_available","source_evidence_event_ids",
  "proposed_next_check","signals","assigned_reviewer_identity",
  "authenticated_institutional_mandate","professional_competence_evaluated",
  "real_HIM_case_created","correction_published","actual_asset_or_money_effect",
  "formal_signing_or_transparency_receipt"
].sort();
const GRADES=new Set(["PROPOSED_FINANCIAL_DATA_REVIEW","PROPOSED_LEGAL_AND_ENTITLEMENT_REVIEW",
  "PROPOSED_SOURCE_NORMALISER_TRIAGE","SOURCE_RECOVERY_NOT_LEGAL_CLEARANCE"]);
const sha=s=>createHash("sha256").update(s,"utf8").digest("hex");
const sameKeys=(o,ks)=>Object.keys(o).sort().join(",")===ks.join(",");
function caseId(c){
 const s=[SUBJECT,c.topic,c.source_bytes_sha256??"SOURCE_UNAVAILABLE",c.issue_kind].join("|");
 return "rwa-"+sha(s).slice(0,24);
}
export function inspectCasePack(pack,graph,capsules) {
 const errors=[],flag=(ok,k)=>{if(!ok)errors.push(k)};
 const v=verifyThread(graph);
 const m=validateBatch(capsules);
 if(v.errors.length || m.errors.length)return {state:"REJECT_UNQUALIFIED_CANONICAL_SOURCES",errors:[...v.errors,...m.errors]};
 if(!pack||typeof pack!=="object"||Array.isArray(pack))
   return {state:"REJECT_UNQUALIFIED_CASE_PACK",errors:["CASE_PACK_NOT_OBJECT"]};
 flag(pack.schema===SCHEMA,"SCHEMA");
 flag(MODES.has(pack.mode),"MODE");
 flag(pack.kind==="READ_ONLY_CANDIDATE_QUEUE_NOT_ENROLLED_HUMAN_PROCESS","CASE_KIND");
 flag(pack.original_evidence_graph_sha256===GRAPH &&
      pack.original_unsigned_research_merkle_root===CAPSULE_ROOT,"SOURCE_ROOTS");
 flag(pack.observed_reporting_day==="2026-12-02","REPORT_DAY");
 flag(JSON.stringify(pack.source_capsule_ids)===JSON.stringify(capsules.capsules.map(c=>c.capsule_id)),
      "CAPSULE_PROOF_LINK");
 flag(pack.known_unsignable_authority==="NOT_AUTHENTICATED_NOT_ENROLLED" &&
      pack.legacy_him_rwa_framework_supported===false,"HIM_ENTITLEMENT_OVERCLAIM");
 for(const [key,expected] of Object.entries({
   cases_submitted_to_him:0,qualified_human_decisions:0,
   cross_source_reconciliation_accepted:false,
   production_authority:false,
   signed_or_scitt_registered:false,
   gspc_board_updated:false,
   asset_trade_or_customer_redemption_performed:false,
   corrected_historical_capsules:false
 }))flag(pack[key]===expected,"AUTHORITY_OR_EFFECT_OVERCLAIM:"+key);
 flag(pack.privacy_scope==="PUBLIC_NONPERSONAL_RESEARCH_SOURCES_ONLY","PRIVACY_BYPASS");
 flag(Array.isArray(pack.monitoring)&&pack.monitoring.length===2,"MONITOR_COUNT");
 if(Array.isArray(pack.monitoring)&&pack.monitoring.length===2){
   const [ledger,terms]=pack.monitoring;
   flag(ledger.topic==="ledger_index_progress" &&
        ledger.from===108708008 &&ledger.to===108708024 &&
        ledger.new_professional_review_tasks===0,"ROUTINE_LEDGER_FALSE_ESCALATION");
   flag(terms.topic==="current_published_terms_identity" &&
        terms.state==="NO_TYPED_SOURCE_CHANGE" &&
        terms.document_last_updated==="2026-11-16" &&
        terms.new_professional_review_tasks===0,"TERMS_UNCHANGED_FALSE_ESCALATION");
 }
 flag(Array.isArray(pack.regulatory_future)&&pack.regulatory_future.length===2 &&
      pack.regulatory_future.every(x=>x.state==="FUTURE_EFFECTIVE_MONITOR_ONLY"&&
        x.human_review_request_now===false&&x.institution_applicability==="NOT_ESTABLISHED") &&
      pack.regulatory_future.map(x=>x.effective_date).join(",")==="2027-01-18,2027-10-25",
      "FUTURE_LAW_INCORRECTLY_OPERATIVE");
 flag(Array.isArray(pack.review_candidates) &&
      pack.review_candidates.length === (pack.mode==="PUBLIC_RESEARCH_ONLY"?2:4),"REVIEW_COUNT");
 flag(Array.isArray(pack.source_recoveries)&&pack.source_recoveries.length===1,"SOURCE_RECOVERY_COUNT");
 const ids=new Set(graph.events.map(x=>x.event_id));
 const cases=[...(pack.review_candidates??[]),...(pack.source_recoveries??[])];
 const keys=new Set();
 for(const c of cases){
   if(!c||typeof c!=="object"||Array.isArray(c)){errors.push("BAD_CASE_OBJECT");continue;}
   flag(sameKeys(c,ALLOWED_CASE_KEYS),"CASE_KEYS:"+c.topic);
   flag(c.schema===CASE_SCHEMA && c.subject===SUBJECT &&
        typeof c.case_id==="string" && CASE_ID.test(c.case_id) &&
        c.case_id===caseId(c) && !keys.has(c.case_id),
        "CASE_ID_UNQUALIFIED:"+c.topic);
   keys.add(c.case_id);
   flag(GRADES.has(c.routing_class),"UNKNOWN_REVIEW_ROLE:"+c.topic);
   flag(/^[a-z0-9_-]{3,65}$/.test(c.topic)&&
        typeof c.reason==="string"&&c.reason.length>12 &&
        typeof c.proposed_next_check==="string"&&c.proposed_next_check.length>12,
        "CASE_DETAILS");
   flag((c.source_bytes_sha256===null && c.source_bytes_verified_available===false) ||
        (HEX.test(c.source_bytes_sha256)&&c.source_bytes_verified_available===true),
        "SOURCE_DIGEST_OR_UNAVAILABLE_MISREPRESENTED:"+c.topic);
   flag(Array.isArray(c.source_evidence_event_ids)&&
        c.source_evidence_event_ids.length>0&&
        c.source_evidence_event_ids.every(e=>ids.has(e)),
        "BAD_EVIDENCE_REFERENCE:"+c.topic);
   flag(c.assigned_reviewer_identity===null &&
        c.authenticated_institutional_mandate===false &&
        c.professional_competence_evaluated===false &&
        c.real_HIM_case_created===false &&
        c.correction_published===false &&
        c.actual_asset_or_money_effect===false &&
        c.formal_signing_or_transparency_receipt===false,
        "FABRICATED_AUTHORITY:"+c.topic);
 }
 flag(pack.review_candidates?.filter(c=>c.routing_class==="PROPOSED_SOURCE_NORMALISER_TRIAGE").length===2,
     "DRIFT_TRIAGE_COUNT");
 flag(pack.source_recoveries?.[0]?.routing_class==="SOURCE_RECOVERY_NOT_LEGAL_CLEARANCE" &&
      pack.source_recoveries?.[0]?.source_bytes_sha256===null,
      "UNREACHABLE_RULE_LAUNDERED_INTO_LAW");
 const humanCount=pack.review_candidates?.filter(c=>c.routing_class===
    "PROPOSED_FINANCIAL_DATA_REVIEW"||c.routing_class==="PROPOSED_LEGAL_AND_ENTITLEMENT_REVIEW").length;
 flag(pack.human_candidate_count===humanCount&&
      humanCount===(pack.mode==="PUBLIC_RESEARCH_ONLY"?0:2),
      "HUMAN_CANDIDATES_UNBOUNDED_OR_WRONG");
 flag(pack.technical_source_triage_count===2,"TECHNICAL_TRIAGE_COUNT");
 return {
   schema:"csoai.rwa-exception-handoff-readonly-verifier/0.1",
   state:errors.length?"REJECT_OR_HOLD_FALSE_CASE_HANDOFF":"SOURCE_BOUND_CANDIDATES_REPLAYED_NOT_SUBMITTED",
   errors,
   canonical_evidence_verified:true,
   original_graph_sha256:GRAPH,
   original_capsule_root:CAPSULE_ROOT,
   inferred_human_assignment:false,
   actual_him_case_created:false,
   institution_mandate_qualified:false,
   legal_effect_decided:false,
   correction_published:false,
   financial_effect:false,
 };
}
const main=process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url);
if(main){
 const a=process.argv.slice(2),at=a.indexOf("--pack"),read=(flag)=>{
  const x=a.indexOf(flag);if(x<0||!a[x+1])throw Error("missing "+flag);return JSON.parse(readFileSync(a[x+1],"utf8"));
 };
 try{
  if(at<0)throw Error("Usage: node rwa_exception_receiver.mjs --pack pack.json --thread thread.json --capsules batch.json");
  const r=inspectCasePack(read("--pack"),read("--thread"),read("--capsules"));
  console.log(JSON.stringify(r,null,2));if(r.errors.length)process.exitCode=2;
 }catch(e){console.error(e.stack||String(e));process.exitCode=2;}
}
