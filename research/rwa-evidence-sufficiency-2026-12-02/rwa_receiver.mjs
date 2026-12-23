#!/usr/bin/env node
/* SPDX-License-Identifier: Apache-2.0
 * Independent Node.js receiver for the SOURCE-PINNED Python RWA RESEARCH SIDE-CAR.
 * No signing, settlement, wallet, private data, upload or institutional authority.
 */
import { readFileSync, writeFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { fileURLToPath } from "node:url";
import path from "node:path";

const REV = "a85ec1b00948a20729d829c662a78632403668e0";
const ROOT = "https://raw.githubusercontent.com/CSOAI-ORG/councilof-ai/" + REV + "/";
export const PATHS = Object.freeze({
  rwa_reconciliation: "public/interop/rwa-reconciliation-2026-09/reconciliation.json",
  buidl_reader: "public/interop/cross-ledger-buidl-2026-09-25.json",
  cobol_parity: "public/interop/cobol-bridge-iso20022-parity-evidence-v1.json",
  gspc_axes: "council-os/axis-specialists/registry.json"
});
export const DIGESTS = Object.freeze({
  rwa_reconciliation: "f1338dc22715314943765acbe4dd0b518197e103829e9d0658115096b357b864",
  buidl_reader: "cf280c0b6c99359e86767c0f646a287835b33ee6c34bc2a46164c2c23034db56",
  cobol_parity: "4e0bf8296a2f35e6d2e78116e24e3332944f5389151b51fe9cee99e1803ff739",
  gspc_axes: "fc915e79716acf0fb5df638838e0bfcb47114920d0f0cdf5b6a7784257dbb8bc"
});
const SCHEMAS = Object.freeze({
  rwa_reconciliation:"csoai.rwa-reconciliation-table/0.1",
  buidl_reader:"csoai.cross-ledger-supply/0.2",
  cobol_parity:"csoai.cobol-bridge-iso20022-parity-evidence/1.0",
  gspc_axes:"csoai.axis-specialist-registry/1.0"
});
const AXES=[
  "provenance-controls","reserve-attestation","custody-disclosure",
  "regulatory-framework","interop-conformance","continuity",
  "claim-maintenance","effect-binding","measurer-integrity"
];
const METRICS=new Set(["xrpl_distributed_usd","xrpl_represented_usd",
  "jmwh_represented_usd","benji_asset_usd","fobxx_fund_usd","platform_usd"]);
const STATES=new Set(["OBSERVED","STALE","UNMEASURED","UNCHECKABLE"]);
const isObj=x=>x!==null&&typeof x==="object"&&!Array.isArray(x);
const digest=b=>createHash("sha256").update(b).digest("hex");
const sortDeep=x=>Array.isArray(x)?x.map(sortDeep):isObj(x)?
  Object.fromEntries(Object.entries(x).sort(([a],[b])=>a.localeCompare(b,"en")).map(([k,v])=>[k,sortDeep(v)])):x;
export function reportDigest(report){
 const clone=structuredClone(report);
 delete clone.report_sha256_plain_json_not_jcs;
 return digest(Buffer.from(JSON.stringify(sortDeep(clone)),"utf8"));
}
export function checkReport(report) {
 const errors=[];
 const fail=(cond,code)=>{if(!cond)errors.push(code);};
 fail(isObj(report),"REPORT_OBJECT");
 if(!isObj(report)) return {state:"REJECT_BAD_REPORT",errors};
 fail(report.schema==="csoai.rwa-evidence-sufficiency-sidecar/0.1","REPORT_SCHEMA");
 fail(report.source_commit===REV,"SOURCE_REVISION");
 fail(/^[0-9a-f]{64}$/.test(report.report_sha256_plain_json_not_jcs||""),"REPORT_SHA_FORMAT");
 if(/^[0-9a-f]{64}$/.test(report.report_sha256_plain_json_not_jcs||""))
   fail(report.report_sha256_plain_json_not_jcs===reportDigest(report),"REPORT_HASH_MISMATCH");
 const sources=report.input_sources;
 fail(isObj(sources)&&Object.keys(sources).sort().join(",")===Object.keys(PATHS).sort().join(","),"SOURCE_SET");
 if(isObj(sources)){
   for(const [name,p] of Object.entries(PATHS)){
     const x=sources[name];
     fail(isObj(x)&&x.url===ROOT+p&&x.raw_sha256===DIGESTS[name]&&
       Number.isInteger(x.bytes)&&x.bytes>0,"SOURCE_PIN:"+name);
   }
 }
 fail(report.subject?.asset_key==="buidl","ASSET_ID");
 fail(report.subject?.token_deployment_id===null,"UNVERIFIED_DEPLOYMENT_ID");
 fail(report.subject?.representation_kind==="UNQUALIFIED_FROM_THIS_READER","REPRESENTATION_OVERCLAIM");
 fail(report.gspc?.axis_roster_count===34,"GSPC_ROSTER");
 fail(report.gspc?.new_board_measurement===false,"BOARD_WRITE_OVERCLAIM");
 fail(JSON.stringify(report.gspc?.proposed_applicable_axes)===JSON.stringify(AXES),"APPLICABILITY_MAP");
 const facts=report.research_reconciliations;
 fail(facts?.buidl?.issuer_addresses==="UNKNOWN","ISSUER_LIST_OVERCLAIM");
 fail(facts?.buidl?.controlling_register_match==="NOT_OBSERVED","REGISTER_OVERCLAIM");
 fail(facts?.buidl?.onchain_ledger_reads===0,"LEDGER_READ_OVERCLAIM");
 fail(facts?.buidl_candidate?.state==="HOLD_INSTITUTIONAL_EVIDENCE_INCOMPLETE" &&
   facts?.buidl_candidate?.may_transfer===false &&
   facts?.buidl_candidate?.may_reuse_collateral===false,"ASSET_AUTHORITY_OVERCLAIM");
 const rows=facts?.rwa_xyz_metrics;
 fail(Array.isArray(rows)&&rows.length===6,"RWA_METRIC_COUNT");
 if(Array.isArray(rows)){
   const ids=new Set(rows.map(x=>x.metric));
   fail(ids.size===6&&[...ids].every(x=>METRICS.has(x)),"METRIC_SCOPE_OR_DUPLICATE");
   for(const x of rows){
     fail(STATES.has(x.source_state),"UNKNOWN_METRIC_STATUS");
     fail(x.may_sum_with_other_metric===false&&x.effective_current_value===null,
       "IMPROPER_CURRENT_PRICE_OR_SUM");
     if(x.source_state!=="OBSERVED")
       fail(x.historical_value===null,"STALE_OR_UNMEASURED_AMOUNT_PROMOTED");
   }
 }
 const c=facts?.cobol_iso20022;
 fail(c?.observed_sample_money_comparison==="VALUE_PARITY_ONLY_NO_SETTLEMENT" &&
     c?.bank_or_asset_settlement==="NOT_OBSERVED" &&
     c?.decimal_strings?.cobol===c?.decimal_strings?.iso &&
     c?.currency==="EUR","BANK_EFFECT_OVERCLAIM");
 const io=report.interoperability;
 fail(io?.new_capsule_id===null&&io?.canonical_jcs_envelope_issued===false,"CAPSULE_OVERCLAIM");
 fail(io?.finos_cdm_mapping==="RESEARCH_CANDIDATE_NOT_CDM_CONFORMANCE","CDM_OVERCLAIM");
 const sc=io?.scitt;
 fail(sc?.architecture==="RFC9943"&&sc?.receipt_format==="RFC9942"&&
   sc?.signed_statement===null&&sc?.transparency_service_registration===null&&
   sc?.transparency_service_receipt===null&&sc?.historical_ots_proof_for_this_sidecar===null,
   "SCITT_OR_OTS_OVERCLAIM");
 fail(report.temporal_regulation?.global_article_coverage==="NOT_ESTABLISHED"&&
     report.temporal_regulation?.legal_finding==="NONE"&&
     report.temporal_regulation?.country_provision_effective_at===null,"LEGAL_APPLICABILITY_OVERCLAIM");
 fail(report.meok_layer_o?.execution_authority===false&&
     report.meok_layer_o?.principal_credential_verified===false&&
     report.meok_layer_o?.effect_witness===null,"HUMAN_AUTHORITY_OVERCLAIM");
 return {state:errors.length?"REJECT_OR_HOLD_INVALID_REPORT":"REPORTED_PROFILE_INTEGRITY_CHECKED_ONLY",
         errors,independent_issuer_authentication:false,
         legal_title_established:false,
         human_review_completed:false,scitt_receipt_verified:false};
}
export async function checkPinnedSources(report,fetcher=fetch){
 const base=checkReport(report);
 if(base.errors.length)return {...base,source_qualifications:[]};
 const results=[],errors=[];
 for(const [id,rel] of Object.entries(PATHS)){
   const url=ROOT+rel;
   try{
     const res=await fetcher(url,{method:"GET",redirect:"manual",credentials:"omit",
       headers:{accept:"application/json"}});
     if(res.status!==200||res.url&&res.url!==url)throw Error("SOURCE_HTTP_OR_REDIRECT");
     const raw=Buffer.from(await res.arrayBuffer());
     if(raw.length>200000)throw Error("TOO_LARGE");
     if(digest(raw)!==DIGESTS[id]||raw.length!==report.input_sources[id].bytes)
       throw Error("SOURCE_DIGEST_DRIFT");
     const data=JSON.parse(raw.toString("utf8"));
     if(data.schema!==SCHEMAS[id])throw Error("SCHEMA_CHANGED");
     if(id==="buidl_reader"&&!(data.asset_key==="buidl" &&
        data.reconciliation_state==="UNRECONCILED_WITH_TRANSFER_AGENT" &&
        data.issuer_list_evidence?.state==="ISSUER_LIST_UNAVAILABLE" &&
        data.per_ledger?.length===0)) throw Error("BUIDL_FACTS_CHANGED");
     if(id==="rwa_reconciliation"&&!(data.rows?.length===6 &&
        data.rows.every(x=>STATES.has(x.state)&&METRICS.has(x.metric)))) throw Error("RWA_METRICS_CHANGED");
     if(id==="cobol_parity"&&!(data.summary?.n_valid===36&&
        data.sample_3kb_parity_capsule?.decimal_parity?.cobol_decimal==="1250000.50"&&
        data.sample_3kb_parity_capsule?.decimal_parity?.iso_decimal==="1250000.50"))
       throw Error("COBOL_FACTS_CHANGED");
     if(id==="gspc_axes"&&!(data.specialists?.length===34 &&
       AXES.every(axis=>data.specialists.some(x=>x.axis===axis))))throw Error("AXES_CHANGED");
     results.push({id,read_state:"PINNED_SOURCE_REPRODUCED",sha256:digest(raw),bytes:raw.length});
   }catch(e){
     errors.push(id+":"+(e instanceof Error?e.message:"UNREACHABLE"));
     results.push({id,read_state:"UNCHECKABLE"});
   }
 }
 return {
   state:errors.length?"HOLD_SOURCE_REPLAY_FAILURE":"PINNED_PUBLIC_SOURCE_REPLAYED",
   errors,source_qualifications:results,
   independent_issuer_authentication:false,
   legal_title_established:false,human_review_completed:false,
   scitt_receipt_verified:false,action_or_payment_performed:false
 };
}
async function main(){
 const argv=process.argv.slice(2);
 const idx=argv.indexOf("--report");
 if(idx<0||!argv[idx+1])throw Error("Usage: node rwa_receiver.mjs --report report.json [--live]");
 const report=JSON.parse(readFileSync(argv[idx+1],"utf8"));
 const result=argv.includes("--live")?await checkPinnedSources(report):checkReport(report);
 console.log(JSON.stringify(result,null,2));
 if(result.errors.length)process.exitCode=2;
}
const isMain=process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url);
if(isMain)main().catch(e=>{console.error(e.stack||String(e));process.exitCode=2});
