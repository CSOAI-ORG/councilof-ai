#!/usr/bin/env node
/* Independent JS verifier for the Council Evidence Fabric's JCS event identity.
 * Does not sign, mint a measurement, issue SCITT receipt or approve any asset.
 */
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";

const SHA=/^sha256:[a-f0-9]{64}$/;
const SOURCE="https://docs.ripple.com/products/stablecoin/developer-resources/rlusd-on-the-xrpl";
const KEYS=["event_id","signature","anchors"];
const ACCOUNT="rMxCKbEDwqr76QuheSUMdEGf4B9xJ8m5De";
export function jcs(value){
  if(Array.isArray(value))return "["+value.map(jcs).join(",")+"]";
  if(value&&typeof value==="object"){
    const keys=Object.keys(value).sort();
    return "{"+keys.map(k=>JSON.stringify(k)+":"+jcs(value[k])).join(",")+"}";
  }
  if(value===undefined)throw Error("NON_JSON_UNDEFINED");
  if(typeof value==="number"&&!Number.isFinite(value))throw Error("NON_JSON_NAN_INFINITY");
  return JSON.stringify(value);
}
export function eventIdentity(event){
 if(!event||typeof event!=="object"||Array.isArray(event))throw Error("BAD_EVENT");
 const payload=Object.fromEntries(Object.entries(event).filter(([k])=>!KEYS.includes(k)));
 return "sha256:"+createHash("sha256").update(Buffer.from(jcs(payload),"utf8")).digest("hex");
}
export function checkBoundedEvent(event){
 const errors=[],flag=(condition,error)=>{if(!condition)errors.push(error)};
 if(!event||typeof event!=="object"||Array.isArray(event))
   return {state:"REJECT_BAD_EVENT",errors:["BAD_EVENT"]};
 flag(event.schema==="csoai.evidence-event/0.1","EVENT_SCHEMA");
 flag(typeof event.event_id==="string"&&SHA.test(event.event_id),"EVENT_ID_SHAPE");
 if(typeof event.event_id==="string"&&SHA.test(event.event_id)){
   try{flag(event.event_id===eventIdentity(event),"JCS_DIGEST_MISMATCH");}
   catch{errors.push("JCS_RECOMPUTATION_FAILED");}
 }
 flag(event.subject?.kind==="web_page"&&event.subject?.locator===SOURCE,
      "WRONG_ISSUER_SUBJECT");
 flag(event.method?.holder==="csoai"&&event.method?.version==="0.1"&&
      event.method?.id==="csoai.rwa-rlusd-issuer-accountroot/0.1" &&
      /^[a-f0-9]{64}$/.test(event.method?.code_sha256||""),
      "UNQUALIFIED_METHOD");
 flag(event.declared?.issuer_account===ACCOUNT&&
      event.declared?.issuer_statement_cryptographically_signed===false,
      "ISSUER_CREDENTIAL_OVERCLAIM");
 flag(event.state==="PARTIAL"&&event.value===null,"UNWARRANTED_MEASUREMENT");
 flag(event.negative_control?.got==="NOT_RUN","NEGATIVE_CONTROL_OVERCLAIM");
 flag(event.signature===null&&event.anchors?.ots==="none"&&
      event.anchors?.rekor?.log_index===null,"SIGNING_OR_ANCHOR_OVERCLAIM");
 flag(event.supersedes===null,"UNKNOWN_CORRECTION_REPLACED");
 flag(event.observed?.actual_token_supply==="UNMEASURED"&&
      event.observed?.beneficial_ownership==="UNMEASURED"&&
      event.observed?.cash_settlement==="UNMEASURED",
      "RWA_ENTITLEMENT_OVERCLAIM");
 flag(event.observed?.rpc_read_state==="TWO_ENDPOINT_ACCOUNTROOT_METADATA_AGREEMENT_ONLY",
      "LEDGER_SCOPE_OVERCLAIM");
 return {
   state:errors.length?"REJECT_OR_HOLD_INVALID_EVIDENCE_EVENT":"CANONICAL_EVENT_ID_AND_SCOPED_PARTIAL_EVIDENCE_REPRODUCED",
   errors,
   truly_independent_institutional_reviewer:false,
   human_authority:false,accountant_reserve_report_qualified:false,
   issued_scitt_receipt:false,issued_canonical_capsule:false,
   legal_entitlement_verified:false,actual_financial_settlement:false
 };
}
const main=process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url);
if(main){
 const args=process.argv.slice(2);
 const i=args.indexOf("--event");
 if(i<0||!args[i+1]){console.error("Usage: node rlusd_spine_receiver.mjs --event event.json");process.exit(2)}
 const ev=JSON.parse(readFileSync(args[i+1],"utf8"));
 const r=checkBoundedEvent(ev);
 console.log(JSON.stringify(r,null,2));if(r.errors.length)process.exitCode=2;
}
