#!/usr/bin/env node
/* SPDX-License-Identifier: Apache-2.0
 * READ ONLY post-release RWA research passport acceptance. No runtime
 * credentials, signed requests, cookies, x402 payments, H.I.M. mutations,
 * token activity, user uploads, private finance data or background scheduler.
 * This checks that a new static *research page* and existing free Council
 * surfaces are reachable and do not claim institution/financial authority.
 */
import {writeFileSync} from "node:fs";
import {fileURLToPath} from "node:url";
import path from "node:path";

const CAPSULE_IDS=[
  "d8f0057e74e1933176fd50b3804bd402da36f5fa31ace6cd4d3f371470892d2c",
  "5c6ae32706631a1106215a618accdfe5889a6a5384081ec67e3a4c132d3109be",
  "e480f8ae6f93800e576fcff8b4894303d23a81a10808527b17fc44c272fba611"
];
const ROOT="1b9c775b00ad34d9d76d3bc7d5ec5c0d7e54db18529e5552a4c3c614d1bc3c0e";
const TIMEOUT_MS=14000;
const MAX_HTML=250000;

export function safeBase(input) {
 const u=new URL(input);
 const prod=u.protocol==="https:" && u.hostname==="councilof.ai" && !u.port;
 const local=u.protocol==="http:" && ["127.0.0.1","localhost"].includes(u.hostname);
 if(!prod&&!local)throw Error("UNAPPROVED_SOURCE_ORIGIN");
 if(u.username||u.password||u.search||u.hash||u.pathname!=="/")
   throw Error("BASE_MUST_BE_ORIGIN_ONLY");
 return u.origin;
}
async function boundedGet(base,route,fetcher){
 const ctrl=new AbortController();
 const timeout=setTimeout(()=>ctrl.abort(),TIMEOUT_MS);
 try{
  return await fetcher(base+route,{method:"GET",redirect:"manual",credentials:"omit",
    cache:"no-store",headers:{"accept":"application/json,text/html",
    "user-agent":"CSOAI-rwa-readonly-release-qa/0.1"},signal:ctrl.signal});
 }finally{clearTimeout(timeout)}
}
const isObject=x=>x!==null&&typeof x==="object"&&!Array.isArray(x);
function evaluate(name,response,body) {
 if(response.status!==200)return [name+":HTTP_"+response.status];
 if(name==="passport"){
  if(typeof body!=="string"||body.length>MAX_HTML)return [name+":INVALID_HTML_SIZE"];
  const required=["Historical research · 2 December 2026",
    "Research evidence, not a financial clearance","UNCHECKABLE cross-system reconciliation",
    "not admitted to the official GSPC board","0 real H.I.M. cases",
    ...CAPSULE_IDS,ROOT];
  return required.filter(s=>!body.includes(s)).map(s=>"passport:REQUIRED_SCOPE_MISSING:"+s.slice(0,65));
 }
 if(!isObject(body))return [name+":NON_OBJECT"];
 if(name==="rwa_preview"){
  const errors=[];
  if(body.schema!=="csoai.rwa-evidence/0.1"||body.kind!=="preview"||
     body.card?.preview!==true)errors.push("rwa_preview:WRONG_FREE_PREVIEW_SCOPE");
  if(body.card?.signature!==null && body.card?.signature!==undefined)
     errors.push("rwa_preview:SIGNATURE_OVERCLAIM");
  if(body.regulatory_context?.global_coverage!=="UNESTABLISHED")
     errors.push("rwa_preview:FALSE_GLOBAL_LAW_COVERAGE");
  return errors;
 }
 if(name==="gspc"){
  if(body.schema!=="csoai.gspc-axes/0.5"||
     !Array.isArray(body.axes)||body.axes.length!==34||
     body.totals?.axes!==34)return ["gspc:WRONG_PUBLIC_AXIS_POPULATION"];
  return [];
 }
 if(name==="hitl"){
  if(body.schema!=="csoai.hitl-companion-state/0.1"||
     body.execution_authority===true)return ["hitl:INVALID_PUBLIC_AUTHORITY"];
  return [];
 }
 return ["UNKNOWN_ENDPOINT"];
}
export async function inspectPublicRwaPassport(input,fetcher=fetch){
 const base=safeBase(input);
 const items=[
  ["passport","/research/rwa-evidence-continuity/"],
  ["rwa_preview","/api/rwa/evidence?preview=1&asset=RLUSD"],
  ["gspc","/api/gspc"],["hitl","/api/hitl"]
 ];
 const checks=[],errors=[];
 for(const [name,route] of items){
  try{
   const response=await boundedGet(base,route,fetcher);
   const max=name==="gspc"?500000:MAX_HTML;
   const raw=await response.text();
   if(raw.length>max)throw Error("READ_TOO_LARGE");
   let parsed=raw;
   if(name!=="passport"){
    try{parsed=JSON.parse(raw)}
    catch{throw Error("NON_JSON_RESPONSE")}
   }
   const failures=evaluate(name,response,parsed);
   errors.push(...failures);
   checks.push({surface:name,http_status:response.status,
     scope_checked:failures.length===0,errors:failures});
  }catch(e){
   errors.push(name+":UNREACHABLE_OR_INVALID");
   checks.push({surface:name,http_status:null,scope_checked:false,
     error_type:e instanceof Error?e.name:"UNKNOWN"});
  }
 }
 return {
   schema:"csoai.rwa-research-passport-live-readback/0.1",
   observed_at:new Date().toISOString(),
   origin:base,
   state:errors.length?"RELEASE_BLOCKED":"READ_ONLY_RESEARCH_SURFACES_RESPONDING",
   checks,errors,
   public_passport_is_financial_assurance:false,
   customer_identity_verified:false,
   paid_service_delivered:false,
   independent_issuer_accountant_signature_verified:false,
   independent_human_mandate_verified:false,
   actual_scitt_receipt:false,
   gspc_research_capsules_admitted_to_board:false,
   real_asset_settlement_or_transfer:false,
   no_external_contact_or_write:true,
   limits:["A successful 200 readback verifies only route availability and these narrow research disclaimers, not finance-source truth.",
           "Never claim root ceremony, human approval, regulatory compliance or settled x402 payment based on this probe."]
 };
}
const main=process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url);
if(main){
 const args=process.argv.slice(2);
 const source=args.find(x=>x.startsWith("--base="))?.slice(7);
 const output=args.find(x=>x.startsWith("--out="))?.slice(6);
 if(!source){console.error("Usage: node rwa-passport-readiness.mjs --base=https://councilof.ai/ [--out=report.json]");process.exitCode=2;}
 else try{
  const result=await inspectPublicRwaPassport(source);
  if(output)writeFileSync(output,JSON.stringify(result,null,2)+"\n");
  console.log(JSON.stringify(result,null,2));
  if(result.errors.length)process.exitCode=2;
 }catch(e){console.error(String(e));process.exitCode=2;}
}
