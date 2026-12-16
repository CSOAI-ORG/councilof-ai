#!/usr/bin/env node
/* Independent JS proof of Council Venturi 0.2 capsule identifiers and
 * RFC6962 unsig research Merkle list. No official board admission, 33-vote
 * quorum, SCITT receipt, right to redeem, collateral or settlement.
 */
import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {jcs} from "./rlusd_spine_receiver.mjs";

const HASH=b=>createHash("sha256").update(b).digest();
const HEX=b=>HASH(b).toString("hex");
const SCHEMA="csoai.measurement-capsule/0.2";
const BATCH="csoai.rwa-research-capsule-list/0.1";
const STATES=["PARTIAL","PARTIAL","UNCHECKABLE"];
const KINDS=["measurement.rwa-issuer-accountroot-source",
             "measurement.rwa-reported-reserve-source",
             "measurement.rwa-cross-network-temporal-join"];
const AUTH="NONE: measurement only; this capsule grants and records no execution authority";
const SOURCE_GRAPH="d9085520eb383f6ef6b1fd0fb923cf91e399f825eb6dea1eadf0c1b800361555";
const SOURCE_PDF="68f1d59b65a2c3d93e6bcf8c1c5c3731451d3854d25588f09384be7bd6d9fcc3";
const IDS=[
 "d8f0057e74e1933176fd50b3804bd402da36f5fa31ace6cd4d3f371470892d2c",
 "5c6ae32706631a1106215a618accdfe5889a6a5384081ec67e3a4c132d3109be",
 "e480f8ae6f93800e576fcff8b4894303d23a81a10808527b17fc44c272fba611"
];
const ROOT="1b9c775b00ad34d9d76d3bc7d5ec5c0d7e54db18529e5552a4c3c614d1bc3c0e";

export function capsuleId(c){
 const value={...c};
 delete value.capsule_id;
 return HEX(Buffer.from(jcs(value),"utf8"));
}
export function merkle(ids){
 const sorted=[...ids].sort();
 const leaves=sorted.map(h=>{
  if(!/^[0-9a-f]{64}$/.test(h))throw Error("WRONG_CAPSULE_ID_SHAPE");
  return Buffer.from(h,"hex");
 });
 function tree(items){
  if(items.length===0)return HASH(Buffer.alloc(0));
  if(items.length===1)return HASH(Buffer.concat([Buffer.from([0]),items[0]]));
  let k=1;while(k*2<items.length)k*=2;
  return HASH(Buffer.concat([Buffer.from([1]),tree(items.slice(0,k)),tree(items.slice(k))]));
 }
 return tree(leaves).toString("hex");
}
export function validateBatch(o){
 const errors=[],chk=(v,msg)=>{if(!v)errors.push(msg)};
 if(!o||typeof o!=="object"||Array.isArray(o))return {state:"REJECT_BAD_BATCH",errors:["TYPE"]};
 chk(o.schema===BATCH,"BATCH_SCHEMA");
 chk(o.capsule_count===3&&Array.isArray(o.capsules)&&o.capsules.length===3,"COUNT");
 if(!Array.isArray(o.capsules)||o.capsules.length!==3)return {state:"REJECT_BAD_BATCH",errors};
 const ids=[];
 for(let i=0;i<3;i++){
  const c=o.capsules[i];
  chk(c.schema===SCHEMA,"CAPSULE_SCHEMA:"+i);
  chk(c.kind===KINDS[i],"CAPSULE_KIND:"+i);
  chk(c.measurement_state===STATES[i],"CAPSULE_STATE:"+i);
  chk(c.authority_state===AUTH&&c.effect_reference===null&&c.correction_pointer===null,
       "AUTHORITY_OR_EFFECT:"+i);
  chk(c.sources?.evidence_fabric_graph_jcs_sha256===SOURCE_GRAPH,"EVIDENCE_GRAPH_JOIN:"+i);
  const canon=Buffer.from(jcs(c),"utf8");
  chk(canon.length<=3072,"NOT_THREE_KB_PORTABLE:"+i);
  const calculated=capsuleId(c);
  chk(c.capsule_id===calculated,"CAPSULE_JCS_ID:"+i);
  chk(c.capsule_id===IDS[i],"CHANGED_ORIGINAL_RESEARCH_CAPSULE:"+i);
  ids.push(calculated);
 }
 chk(o.capsules[1].sources.official_issuer_pdf_sha256===SOURCE_PDF,
     "REPORT_PDF_SOURCE_DRIFT");
 chk(o.capsules[2].observed?.comparison_state==="HOLD_SCOPE_AND_TIME_NOT_COMPARABLE" &&
     o.capsules[2].differential?.network_and_date_equivalence===false &&
     o.capsules[2].observed?.qualifying_ledger_supply==="UNMEASURED",
     "CROSS_NETWORK_OR_ASOF_FALSE_CLEAR");
 chk(o.capsules[2].declared?.issuer_user_terms_last_updated==="2026-11-16" &&
     o.capsules[2].differential?.issuer_to_trustee_rights_asof_report==="NOT_ESTABLISHED",
     "ISSUER_TRUSTEE_LEGAL_TIMELINE_OVERCLAIM");
 chk(o.capsules[2].observed?.source_time_gap_days===33,"WRONG_ASOF_GAP");
 const actual=merkle(ids);
 chk(actual===o.batch_unsigned_rfc6962_merkle_root,"RFC6962_ROOT");
 chk(actual===ROOT,"ORIGINAL_RESEARCH_ROOT_CHANGED");
 chk(o.receipt===null&&o.signer===null&&o.ots===null&&o.scitt===null,
      "FORGED_SIGNATURE_OR_TS");
 chk(o.admitted_to_gspc===false&&o.official_measurement===false&&
      o.published_signed_index===false&&o.execution_authority===false,
      "FALSE_GSPC_AUTHORITY");
 chk(o.historic_a2a_33_batch_unchanged===true &&
      o.historic_bft_33_roles_unrelated===true&&
      o.gspc_34_axes_not_an_asset_score===true,
      "33_AND_34_MISATTRIBUTION");
 chk(o.provision_binding===null &&
      o.provision_binding_omission==="FROZEN_EU_CELEX_417_NOT_JURISDICTIONAL_PROOF_FOR_US_ISSUER",
      "FALSE_EU_REGULATORY_BINDING");
 return {
   state:errors.length?"REJECT_OR_HOLD_NONPORTABLE_RESEARCH_CAPSULE":"THREE_UNSIGNED_VENTURI_CAPSULES_AND_RFC6962_REPLAYED",
   errors,root:actual,ids,
   official_gspc_measurement:false,
   signed_root_ceremony:false,
   actual_human_reviewer:false,
   authentic_scitt_receipt:false,
   legal_title_or_finance_settlement:false
 };
}
const main=process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url);
if(main){
 const args=process.argv.slice(2),i=args.indexOf("--batch");
 if(i<0||!args[i+1]){console.error("Usage: node rwa_venturi_research_receiver.mjs --batch research.json");process.exitCode=2;}
 else{
  const r=validateBatch(JSON.parse(readFileSync(args[i+1],"utf8")));
  console.log(JSON.stringify(r,null,2));
  if(r.errors.length)process.exitCode=2;
 }
}
