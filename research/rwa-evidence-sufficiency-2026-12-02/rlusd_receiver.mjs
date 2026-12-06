#!/usr/bin/env node
/* SPDX-License-Identifier: Apache-2.0
 * Independently authored JS receiver for official Ripple doc + two fixed XRPL
 * AccountRoot observations. No funds, tokens, tx, keys, issuer endorsement,
 * private data, trusted legal proof, SCITT registration or regulator clearance.
 */
import { readFileSync, writeFileSync } from "node:fs";
import { createHash } from "node:crypto";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const ISSUER = "rMxCKbEDwqr76QuheSUMdEGf4B9xJ8m5De";
export const CURRENCY_HEX = "524C555344000000000000000000000000000000";
const SCHEMA="csoai.rwa-rlusd-public-issuer-ledger-observation/0.1";
const DOC="https://docs.ripple.com/products/stablecoin/developer-resources/rlusd-on-the-xrpl";
const RESERVES="https://ripple.com/products/stablecoin/transparency/";
const TERMS="https://ripple.com/legal/stablecoin/";
const RPC1="https://xrplcluster.com/";
const RPC2="https://s1.ripple.com:51234/";
const DOC_PATHS={
  ripple_developer_document:DOC,
  ripple_reserve_transparency:RESERVES,
  ripple_rlusd_legal_terms:TERMS
};
const DATA_KEYS=["Account","Flags","Sequence","OwnerCount","Domain",
 "TransferRate","TickSize","RegularKey"];
const HEX64=/^[a-f0-9]{64}$/;
const digest=b=>createHash("sha256").update(b).digest("hex");
const stable=o=>JSON.stringify(Object.fromEntries(
  Object.entries(o).sort(([a],[b])=>a < b?-1:a>b?1:0)));
const isObject=x=>x!==null&&typeof x==="object"&&!Array.isArray(x);
const own=(o,k)=>Object.prototype.hasOwnProperty.call(o,k);

export function checkReport(report){
 const errors=[];
 const need=(test,code)=>{if(!test)errors.push(code);};
 if(!isObject(report))return {state:"REJECT_NOT_OBJECT",errors:["REPORT_TYPE"]};
 need(report.schema===SCHEMA,"REPORT_SCHEMA");
 need(report.network==="XRPL Mainnet","WRONG_NETWORK");
 need(report.issuer_product==="Ripple USD (RLUSD)","WRONG_ASSET");
 const declared=report.published_declared_identity;
 need(declared?.state==="ISSUER_DOC_ACCOUNT_AND_CURRENCY_OBSERVED" &&
 declared?.declared_mainnet_account===ISSUER &&
 declared?.declared_currency_hex===CURRENCY_HEX,"ISSUER_DECLARATION_CHANGED");
 const sources=report.public_sources;
 need(isObject(sources)&&Object.keys(sources).length===3,"SOURCE_COUNT");
 for(const [id,url] of Object.entries(DOC_PATHS)){
   const src=sources?.[id];
   need(src?.url===url && src?.read_state==="SOURCE_BYTES_FETCHED" &&
        HEX64.test(String(src?.source_sha256)) &&
        Number.isSafeInteger(src?.bytes) && src.bytes>0,
        "SOURCE_UNQUALIFIED:"+id);
 }
 const op=report.rpc_operators;
 need(isObject(op)&&Object.keys(op).length===2,"OPERATOR_COUNT");
 const operators=[["xrplcluster",RPC1],["ripple_s1",RPC2]];
 for(const [id,url] of operators){
   const c=op?.[id];
   need(c?.source===url && c?.state==="VALIDATED_ACCOUNTROOT_OPERATOR_REPORT" &&
        Number.isSafeInteger(c?.ledger_index) && c.ledger_index>0 &&
        HEX64.test(String(c?.ledger_hash)) && c?.account_data_selected?.Account===ISSUER &&
        HEX64.test(String(c?.account_data_sha256)),
        "OPERATOR_UNQUALIFIED:"+id);
   if(c?.state==="VALIDATED_ACCOUNTROOT_OPERATOR_REPORT" &&
      isObject(c.account_data_selected)){
     const picked={};
     for(const k of DATA_KEYS)if(own(c.account_data_selected,k))picked[k]=c.account_data_selected[k];
     need(digest(Buffer.from(stable(picked)))===c.account_data_sha256,
          "ACCOUNT_DATA_DIGEST_MISMATCH:"+id);
   }
 }
 const a=op?.xrplcluster,b=op?.ripple_s1;
 need(a?.ledger_index===b?.ledger_index,"LEDGER_INDEX_DIFFER");
 need(a?.ledger_hash===b?.ledger_hash,"LEDGER_HASH_DIFFER");
 need(a?.account_data_sha256===b?.account_data_sha256,"ACCOUNT_DATA_DIFFER");
 need(report.two_endpoint_comparison?.state==="TWO_ENDPOINT_ACCOUNTROOT_METADATA_AGREEMENT_ONLY" &&
      report.two_endpoint_comparison?.ledger_index===a?.ledger_index &&
      report.two_endpoint_comparison?.ledger_hash===a?.ledger_hash,
      "TWO_ENDPOINT_AGREEMENT_OVERCLAIM");
 need(report.observation_state==="OBSERVED_ISSUER_ACCOUNTROOT_WITH_LIMITATIONS",
      "MEASUREMENT_SCOPE_OVERCLAIM");
 need(report.measured_by_gspc===false &&
      report.is_canonical_measurement_capsule===false &&
      report.signed_statement===null && report.scitt_registration===null &&
      report.scitt_receipt===null && report.ots_anchor===null,
      "SIGNED_MEASUREMENT_FABRICATED");
 need(report.regulatory_as_of_applicability==="UNASSESSED_REVIEW_REQUIRED" &&
      report.rwa_asset_rights==="NOT_DETERMINED" &&
      report.beneficial_ownership==="NOT_DETERMINED" &&
      report.bank_cash_leg_or_redemption==="NOT_OBSERVED" &&
      report.reserve_claim==="SOURCE_PAGE_READ_NOT_ACCOUNTANT_REPORT_VERIFIED",
      "REGULATORY_OR_ASSET_RIGHTS_OVERCLAIM");
 need(report.meok_human?.identity_verified===false &&
      report.meok_human?.mandate_verified===false &&
      report.meok_human?.qualified_review_record===null &&
      report.may_transfer===false &&
      report.may_settle===false &&
      report.may_certify===false,
      "HUMAN_OR_FINANCIAL_AUTHORITY_OVERCLAIM");
 return {
   state:errors.length?"REJECT_INVALID_PUBLIC_EVIDENCE_PROFILE":"PUBLIC_SOURCE_METADATA_REPLAY_PROFILE_VALID_ONLY",
   errors, independent_consensus_proof:false, accredited_certification:false,
   issued_scitt_receipt:false, legal_rights_verified:false,
   actual_human_approval:false, actual_cash_settlement:false
 };
}

export async function replaySources(report,fetcher=fetch){
 const initial=checkReport(report);
 if(initial.errors.length)return {...initial,source_checks:[]};
 const checks=[],errors=[];
 for(const [id,url] of Object.entries(DOC_PATHS)){
   try{
     const res=await fetcher(url,{method:"GET",redirect:"manual",credentials:"omit",
       headers:{accept:"text/html","user-agent":"CSOAI-readonly-rlusd-two-language/0.1"}});
     if(res.status!==200 || res.url&&res.url!==url)throw Error("FETCH_OR_REDIRECT");
     const raw=Buffer.from(await res.arrayBuffer());
     if(raw.length>900000)throw Error("SOURCE_TOO_LARGE");
     const observed=digest(raw), reference=report.public_sources[id].source_sha256;
     if(observed!==reference)errors.push(id+":DIFF_SOURCE_BYTES_NOT_MATERIALITY");
     checks.push({id,source:url,sha256:observed,bytes:raw.length,
       state:observed===reference?"SOURCE_BYTES_REPRODUCED":"SOURCE_BYTES_DIFF_REQUIRES_TYPED_REVIEW"});
   }catch(e){
     errors.push(id+":SOURCE_UNCHECKABLE");
     checks.push({id,source:url,state:"UNCHECKABLE",error_type:e instanceof Error?e.name:"UNKNOWN"});
   }
 }
 const index=report.two_endpoint_comparison.ledger_index;
 for(const [id,url] of [["xrplcluster",RPC1],["ripple_s1",RPC2]]){
   try{
     const req=JSON.stringify({method:"account_info",params:[{
       account:ISSUER,ledger_index:index,strict:true
     }]});
     const res=await fetcher(url,{method:"POST",redirect:"manual",credentials:"omit",
       headers:{"content-type":"application/json","user-agent":"CSOAI-readonly-rlusd-two-language/0.1"},
       body:req});
     if(res.status!==200 || res.url&&res.url!==url)throw Error("RPC_FETCH_OR_REDIRECT");
     const buf=Buffer.from(await res.arrayBuffer());
     if(buf.length>240000)throw Error("RPC_TOO_LARGE");
     const raw=JSON.parse(buf.toString("utf8")).result;
     if(raw?.status!=="success" || raw?.validated!==true ||
        raw?.ledger_index!==index || raw?.account_data?.Account!==ISSUER)
        throw Error("RPC_NOT_VALIDATED_OR_ISSUER_MISMATCH");
     const fields={};
     for(const k of DATA_KEYS)if(own(raw.account_data,k))fields[k]=raw.account_data[k];
     const h=digest(Buffer.from(stable(fields)));
     const expected=report.rpc_operators[id];
     if(h!==expected.account_data_sha256 ||
        String(raw.ledger_hash).toLowerCase()!==expected.ledger_hash)
       errors.push(id+":ACCOUNTROOT_OR_BLOCK_MISMATCH");
     checks.push({id,ledger_index:index,account:ISSUER,
       selected_account_sha256:h,ledger_hash:raw.ledger_hash,
       state:h===expected.account_data_sha256?"SAME_PINNED_ACCOUNTROOT_FIELDS":"ACCOUNTROOT_FIELDS_DIFF_REVIEW"});
   }catch(e){
     errors.push(id+":LEDGER_REPLAY_UNCHECKABLE");
     checks.push({id,ledger_index:index,state:"UNCHECKABLE",error_type:e instanceof Error?e.name:"UNKNOWN"});
   }
 }
 return {
   schema:"csoai.rwa-rlusd-external-receiver-replay/0.1",
   state:errors.length?"HOLD_SOURCE_OR_LEDGER_REPLAY_NOT_FULLY_REPRODUCED":
     "TWO_LANGUAGE_PUBLIC_SOURCE_AND_LEDGER_REPLAY_MATCHED",
   errors,source_checks:checks,
   observations_only:true, signed_capsule_issued:false,
   actual_scitt_receipt:false, actual_reserve_report_verified:false,
   actual_owner_or_entitlement_verified:false,
   legal_applicability_established:false,
   human_authority:false,
   cash_or_token_transfer_performed:false, action_or_payment_performed:false
 };
}

const main=process.argv[1] && path.resolve(process.argv[1])===fileURLToPath(import.meta.url);
if(main){
 const args=process.argv.slice(2),i=args.indexOf("--report");
 if(i<0||!args[i+1]){console.error("Usage: node rlusd_receiver.mjs --report report.json [--live]");process.exit(2)}
 const report=JSON.parse(readFileSync(args[i+1],"utf8"));
 const result=args.includes("--live")?await replaySources(report):checkReport(report);
 const j=args.indexOf("--out");if(j>=0&&args[j+1])writeFileSync(args[j+1],JSON.stringify(result,null,2)+"\n");
 console.log(JSON.stringify(result,null,2));
 if(result.errors.length)process.exitCode=2;
}
