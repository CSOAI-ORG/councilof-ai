import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { jcs,eventIdentity,checkBoundedEvent } from "./rlusd_spine_receiver.mjs";
const ev=JSON.parse(readFileSync(new URL("./rlusd-spine-partial-evidence-event.json",import.meta.url),"utf8"));
const mutate=fn=>{const x=structuredClone(ev);fn(x);return x};
function refuse(x,code){
 const z=checkBoundedEvent(x);
 assert.equal(z.state,"REJECT_OR_HOLD_INVALID_EVIDENCE_EVENT");
 assert.ok(z.errors.includes(code),z.errors.join(", "));
}
test("exact existing Council evidence event SHA256/JCS matches Python",()=>{
 const r=checkBoundedEvent(ev);
 assert.equal(r.state,"CANONICAL_EVENT_ID_AND_SCOPED_PARTIAL_EVIDENCE_REPRODUCED");
 assert.equal(eventIdentity(ev),ev.event_id);
 assert.equal(ev.event_id,"sha256:ea83c3eca9923ad0b3c114acc143a4b7b35bdca2e87d292d062cdaeaf42f1c11");
});
test("JCS utf16 key ordering and escaping works for this bounded vector",()=>{
 assert.equal(jcs({z:1,a:"alpha",b:null}), '{"a":"alpha","b":null,"z":1}');
 assert.equal(jcs({quote:"a\\nb"}), '{"quote":"a\\\\nb"}');
});
test("modifying issuer source invalidates event ID",()=>refuse(mutate(x=>x.claim.source_sha256="a".repeat(64)),"JCS_DIGEST_MISMATCH"));
test("modifying observed ledger height invalidates event ID",()=>refuse(mutate(x=>x.observed.ledger_index+=1),"JCS_DIGEST_MISMATCH"));
test("wrong subject cannot gain authority",()=>refuse(mutate(x=>{x.subject.locator="https://evil.example";x.event_id=eventIdentity(x)}),"WRONG_ISSUER_SUBJECT"));
test("new invented schema cannot pass",()=>refuse(mutate(x=>{x.schema="other";x.event_id=eventIdentity(x)}),"EVENT_SCHEMA"));
test("wrong principal/method ID refused",()=>refuse(mutate(x=>{x.method.id="fake";x.event_id=eventIdentity(x)}),"UNQUALIFIED_METHOD"));
test("a fake issuer signature refused",()=>refuse(mutate(x=>{x.declared.issuer_statement_cryptographically_signed=true;x.event_id=eventIdentity(x)}),"ISSUER_CREDENTIAL_OVERCLAIM"));
test("a numeric board score cannot be fabricated",()=>refuse(mutate(x=>{x.value=100;x.event_id=eventIdentity(x)}),"UNWARRANTED_MEASUREMENT"));
test("changing PARTIAL to CONSISTENT refused",()=>refuse(mutate(x=>{x.state="CONSISTENT";x.event_id=eventIdentity(x)}),"UNWARRANTED_MEASUREMENT"));
test("falsely claiming negative control run refused",()=>refuse(mutate(x=>{x.negative_control.got="MATCHED";x.event_id=eventIdentity(x)}),"NEGATIVE_CONTROL_OVERCLAIM"));
test("inventing SCITT-like signature refused",()=>refuse(mutate(x=>x.signature={"signature":"fake"}),"SIGNING_OR_ANCHOR_OVERCLAIM"));
test("inventing an OTS receipt refused",()=>refuse(mutate(x=>x.anchors.ots="confirmed"),"SIGNING_OR_ANCHOR_OVERCLAIM"));
test("self-superseding original event refused",()=>refuse(mutate(x=>{x.supersedes={"event_id":"sha256:"+"f".repeat(64)};x.event_id=eventIdentity(x)}),"UNKNOWN_CORRECTION_REPLACED"));
test("fabricating bank cash settlement refused",()=>refuse(mutate(x=>{x.observed.cash_settlement="COMPLETED";x.event_id=eventIdentity(x)}),"RWA_ENTITLEMENT_OVERCLAIM"));
test("fabricating token supply refused",()=>refuse(mutate(x=>{x.observed.actual_token_supply="123";x.event_id=eventIdentity(x)}),"RWA_ENTITLEMENT_OVERCLAIM"));
test("ledger observation cannot overclaim legal title",()=>refuse(mutate(x=>{x.observed.rpc_read_state="PROVES_ASSET_OWNERSHIP";x.event_id=eventIdentity(x)}),"LEDGER_SCOPE_OVERCLAIM"));
test("consistency event is still no institutional decision or SCITT receipt",()=>{
 const x=checkBoundedEvent(ev);
 assert.equal(x.human_authority,false);
 assert.equal(x.issued_scitt_receipt,false);
 assert.equal(x.legal_entitlement_verified,false);
 assert.equal(x.actual_financial_settlement,false);
});
