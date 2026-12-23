#!/usr/bin/env node
/* SPDX-License-Identifier: Apache-2.0
 * Independent JS receiver of existing Council csoai.evidence-event/0.1
 * cross-object RWA source graph. An unsigned JCS hash is not a Merkle root,
 * official GSPC grade, SCITT receipt or institution-owned action.
 */
import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";
import {fileURLToPath} from "node:url";
import path from "node:path";
import {jcs,eventIdentity} from "./rlusd_spine_receiver.mjs";

const SHA=s=>createHash("sha256").update(Buffer.from(s,"utf8")).digest("hex");
const GRAPH_SCHEMA="csoai.rwa-evidence-thread/0.1";
const ACCOUNT_ID="sha256:ea83c3eca9923ad0b3c114acc143a4b7b35bdca2e87d292d062cdaeaf42f1c11";
const REPORT_SHA="68f1d59b65a2c3d93e6bcf8c1c5c3731451d3854d25588f09384be7bd6d9fcc3";
const AMOUNTS={"us_treasury_bills":"1791207637","government_money_market_funds":"379268055",
    "cash_usd_deposits":"393335074"};
const has=(x,k)=>x&&Object.prototype.hasOwnProperty.call(x,k);

export function verifyThread(packet) {
 const errs=[],fail=(cond,code)=>{if(!cond)errs.push(code)};
 if(!packet||typeof packet!=="object"||Array.isArray(packet))
   return {state:"REJECT_NON_OBJECT",errors:["TYPE"]};
 const events=packet.events,graph=packet.thread,report=packet.report_join,legality=packet.source_legality;
 if(!Array.isArray(events)||events.length!==3)
   return {state:"REJECT_BAD_EVENT_SET",errors:["THREE_EVENTS_REQUIRED"]};
 const [account,reserve,join]=events;
 fail([account.state,reserve.state,join.state].join(",")==="PARTIAL,PARTIAL,UNCHECKABLE","EVENT_SCOPE_STATES");
 for(const [i,e] of events.entries()){
   fail(e.schema==="csoai.evidence-event/0.1","EVENT_SCHEMA:"+i);
   fail(e.event_id===eventIdentity(e),"JCS_EVENT_ID:"+i);
   fail(e.signature===null&&e.anchors?.ots==="none"&&e.value===null &&
        e.negative_control?.got==="NOT_RUN",
        "UNSUPPORTED_SIGNED_OR_MEASURED:"+i);
   fail(e.supersedes===null,"UNQUALIFIED_SUPERSESSION:"+i);
 }
 fail(account.event_id===ACCOUNT_ID,"ACCOUNTROOT_ORIGINAL_EVENT");
 fail(reserve.claim?.source_sha256===REPORT_SHA,"ORIGINAL_REPORT_SHA");
 fail(reserve.declared?.as_of==="2026-10-30" &&
      reserve.declared?.reported_reserve_usd==="2563810766" &&
      reserve.declared?.liabilities_reported_units==="2431297558" &&
      reserve.declared?.network_scope==="ALL_APPROVED_NETWORKS_AS_REPORTED",
      "RESERVE_SCOPE_OR_ASOF");
 let sum=0n;
 for(const [key,val] of Object.entries(AMOUNTS)){
   fail(reserve.observed?.source_total_reserve_by_class?.[key]===val,
        "RESERVE_COMPOSITION:"+key);
   sum+=BigInt(val);
 }
 fail(String(sum)==="2563810766"&&
    reserve.observed?.calculated_report_date_surplus_usd==="132513208"&&
    reserve.observed?.calculated_report_date_coverage_percent==="105.4503",
    "REPORTED_COVERAGE_MATH");
 fail(reserve.observed?.accountant_signing_key_authenticated==="NOT_OBTAINED" &&
     reserve.observed?.underlying_custodian_bank_accounts_read==="NOT_OBTAINED",
     "ACCOUNTS_AND_SIGNATURE_OVERCLAIM");
 fail(join.observed?.reserve_event_id===reserve.event_id &&
      join.observed?.accountroot_event_id===account.event_id &&
      join.observed?.comparison_state==="HOLD_SCOPE_AND_TIME_NOT_COMPARABLE"&&
      join.observed?.network_total_supply_from_rpc==="UNMEASURED"&&
      join.observed?.source_age_days===33,
      "JOIN_SCOPE_TIME_OR_ACCOUNT_CLAIM");
 fail(report?.temporal_join?.state==="HOLD_SCOPE_AND_TIME_NOT_COMPARABLE" &&
      report?.temporal_join?.liability_vs_xrpl_accountroot_reconciled===false &&
      report?.issuer_source_report?.network_scope==="AGGREGATE_APPROVED_NETWORKS" &&
      report?.xrpl_observation?.network==="XRPL_ONLY",
      "REPORT_TEMPORAL_SCOPE_OVERCLAIM");
 fail(legality?.all_global_regulation_covered===false &&
      legality?.individual_issuer_applicability_established===false &&
      legality?.legal_compliance_issued===false &&
      legality?.source_count===4,
      "REGULATORY_COVERAGE_OVERCLAIM");
 if(!graph||typeof graph!=="object")
   return {state:"REJECT_BAD_GRAPH",errors:[...errs,"GRAPH_TYPE"]};
 fail(graph.schema===GRAPH_SCHEMA,"GRAPH_SCHEMA");
 fail(graph.issuer_subject==="RLUSD::XRPL::Ripple-public-doc","ASSET_BINDING");
 fail(Array.isArray(graph.events)&&graph.events.length===3 &&
    graph.events.every((node,i)=>node.event_id===events[i].event_id),
    "GRAPH_NODE_BINDINGS");
 fail(Array.isArray(graph.dependencies)&&graph.dependencies.length===2 &&
    graph.dependencies.every((edge,i)=>edge.from===events[i].event_id &&
      edge.to===join.event_id&&edge.relation==="COMPARE_AS_INCOMPARABLE_SCOPE_NOT_SUPERSEDE"),
    "DEPENDENCY_DIRECTION");
 fail(graph.global_legal_coverage==="NOT_ESTABLISHED"&&
    graph.actual_regulatory_applicability==="HUMAN_REVIEW_REQUIRED"&&
    Array.isArray(graph.regulatory_versions)&&graph.regulatory_versions.length===4&&
    graph.regulatory_versions.every(x=>x.legal_applicability==="HUMAN_REVIEW_REQUIRED"),
    "REGULATORY_SCOPE");
 fail(graph.human_decision_receipt===null &&
    graph.institutional_effect_receipt===null && graph.signed_root===null &&
    graph.scitt_receipt===null && graph.ots_receipt===null &&
    graph.asset_transfer===false&&graph.customer_payment===false,
    "HUMAN_SCITT_OR_FINANCE_OVERCLAIM");
 const x={...graph};
 delete x.graph_plain_jcs_sha256_not_merkle;
 fail(graph.graph_plain_jcs_sha256_not_merkle===SHA(jcs(x)),"GRAPH_PLAIN_JCS_HASH");
 return {
   schema:"csoai.rwa-temporal-graph-receiver/0.1",
   state:errs.length?"REJECT_OR_HOLD_UNQUALIFIED_THREAD":"CANONICAL_THREE_EVENT_SOURCE_GRAPH_REPLAYED_ONLY",
   errors:errs,
   event_ids:events.map(e=>e.event_id),
   hash_is_merkle:false,
   scitt_receipt_authenticated:false,
   legal_entitlement_established:false,
   financial_cash_leg_reconciled:false,
   independently_verified_bank_reserves:false,
   human_effect_performed:false,
   official_gspc_admission:false
 };
}
const main=process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url);
if(main){
 const args=process.argv.slice(2),i=args.indexOf("--thread");
 if(i<0||!args[i+1]){console.error("Usage: node rwa_temporal_graph_receiver.mjs --thread thread.json");process.exitCode=2;}
 else{
  const r=verifyThread(JSON.parse(readFileSync(args[i+1],"utf8")));
  console.log(JSON.stringify(r,null,2));if(r.errors.length)process.exitCode=2;
 }
}
