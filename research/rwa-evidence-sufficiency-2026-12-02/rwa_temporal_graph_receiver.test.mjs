import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";
import {verifyThread} from "./rwa_temporal_graph_receiver.mjs";
import {eventIdentity,jcs} from "./rlusd_spine_receiver.mjs";

const input=JSON.parse(readFileSync(new URL("./rwa-rlusd-evidence-thread.json",import.meta.url),"utf8"));
const deep=()=>structuredClone(input);
const rehashGraph=r=>{
 const g={...r.thread};
 delete g.graph_plain_jcs_sha256_not_merkle;
 r.thread.graph_plain_jcs_sha256_not_merkle=createHash("sha256").update(Buffer.from(jcs(g))).digest("hex");
 return r;
};
const rehashEvent=(r,i)=>{
 r.events[i].event_id=eventIdentity(r.events[i]);
 return r;
};
function expectHold(x,reason){
 const r=verifyThread(x);
 assert.equal(r.state,"REJECT_OR_HOLD_UNQUALIFIED_THREAD");
 assert.ok(r.errors.some(s=>s.includes(reason)),r.errors.join(","));
}
test("three source-bound historical Council events reproduce in JS",()=>{
 const r=verifyThread(input);
 assert.equal(r.state,"CANONICAL_THREE_EVENT_SOURCE_GRAPH_REPLAYED_ONLY");
 assert.equal(r.errors.length,0);
 assert.equal(r.event_ids.length,3);
 assert.equal(r.hash_is_merkle,false);
 assert.equal(r.official_gspc_admission,false);
});
test("signed root or SCITT cannot be invented, even with rehash",()=>{
 expectHold(rehashGraph(Object.assign(deep(),{thread:{...deep().thread,signed_root:"fake"}})),"HUMAN_SCITT_OR_FINANCE_OVERCLAIM");
});
test("wrong source report SHA refuses after event ID recomputation",()=>{
 const r=deep();r.events[1].claim.source_sha256="f".repeat(64);rehashEvent(r,1);
 expectHold(r,"ORIGINAL_REPORT_SHA");
});
test("changed report asof false after rehash",()=>{
 const r=deep();r.events[1].declared.as_of="2026-12-02";rehashEvent(r,1);
 expectHold(r,"RESERVE_SCOPE_OR_ASOF");
});
test("changed reported liability false after rehash",()=>{
 const r=deep();r.events[1].declared.liabilities_reported_units="3000000000";rehashEvent(r,1);
 expectHold(r,"RESERVE_SCOPE_OR_ASOF");
});
test("reserve composition subtotal must match exact published table",()=>{
 const r=deep();r.events[1].observed.source_total_reserve_by_class.cash_usd_deposits="393335075";rehashEvent(r,1);
 expectHold(r,"RESERVE_COMPOSITION");
});
test("coverage calculation cannot be inflated",()=>{
 const r=deep();r.events[1].observed.calculated_report_date_coverage_percent="150.0000";rehashEvent(r,1);
 expectHold(r,"REPORTED_COVERAGE_MATH");
});
test("bank accounts cannot be forged",()=>{
 const r=deep();r.events[1].observed.underlying_custodian_bank_accounts_read="VERIFIED";rehashEvent(r,1);
 expectHold(r,"ACCOUNTS_AND_SIGNATURE_OVERCLAIM");
});
test("report cannot change from PARTIAL to measured without a valid negative control",()=>{
 const r=deep();r.events[1].state="CONSISTENT";rehashEvent(r,1);
 expectHold(r,"EVENT_SCOPE_STATES");
});
test("quote from a single XRPL reader cannot establish cross-network supply",()=>{
 const r=deep();r.events[2].observed.network_total_supply_from_rpc="2431297558";rehashEvent(r,2);
 expectHold(r,"JOIN_SCOPE_TIME_OR_ACCOUNT_CLAIM");
});
test("same-index readback not a same-time financial reserve",()=>{
 const r=deep();r.report_join.temporal_join.liability_vs_xrpl_accountroot_reconciled=true;
 expectHold(r,"REPORT_TEMPORAL_SCOPE_OVERCLAIM");
});
test("future proposed NYDFS law cannot auto-qualify all global coverage",()=>{
 const r=deep();r.source_legality.all_global_regulation_covered=true;
 expectHold(r,"REGULATORY_COVERAGE_OVERCLAIM");
});
test("scope of counsel legal applicability cannot become silently approved",()=>{
 const r=deep();r.thread.actual_regulatory_applicability="FULLY_COMPLIANT";rehashGraph(r);
 expectHold(r,"REGULATORY_SCOPE");
});
test("human receipt cannot be forged in graph even with rehash",()=>{
 const r=deep();r.thread.human_decision_receipt={"name":"fake"};rehashGraph(r);
 expectHold(r,"HUMAN_SCITT_OR_FINANCE_OVERCLAIM");
});
test("customer settlement cannot become a graph property",()=>{
 const r=deep();r.thread.customer_payment=true;rehashGraph(r);
 expectHold(r,"HUMAN_SCITT_OR_FINANCE_OVERCLAIM");
});
test("same event count and no invented BFT votes",()=>{
 const r=deep();r.events.pop();
 assert.equal(verifyThread(r).state,"REJECT_BAD_EVENT_SET");
});
test("reversed edge direction is refused after rehash",()=>{
 const r=deep();r.thread.dependencies[0].from=r.events[2].event_id;rehashGraph(r);
 expectHold(r,"DEPENDENCY_DIRECTION");
});
test("new fake source attached cannot rewrite graph root silently",()=>{
 const r=deep();r.thread.issuer_subject="Another issuer";
 expectHold(r,"GRAPH_PLAIN_JCS_HASH");
});
test("new falsely superseding event refused",()=>{
 const r=deep();r.events[2].supersedes={"event_id":r.events[0].event_id};rehashEvent(r,2);
 expectHold(r,"UNQUALIFIED_SUPERSESSION");
});
test("invalid PDF signature receipt cannot become a signed event",()=>{
 const r=deep();r.events[1].signature={"alg":"EdDSA","sig":"invented"};
 expectHold(r,"UNSUPPORTED_SIGNED_OR_MEASURED");
});
test("graph hash is not a Merkle root, identity or SCITT receipt",()=>{
 const r=verifyThread(input);
 assert.equal(r.hash_is_merkle,false);
 assert.equal(r.scitt_receipt_authenticated,false);
 assert.equal(r.human_effect_performed,false);
 assert.equal(r.legal_entitlement_established,false);
});
