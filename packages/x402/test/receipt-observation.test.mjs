import test from "node:test";
import assert from "node:assert/strict";
import {classifyPaidResponse} from "../src/receipt-observation.mjs";
test("HTTP 200 with a commissioned response remains observation, not settlement",()=>{
 const a=classifyPaidResponse({status:"COMMISSIONED",delivery_state:"DELIVERED",sig_ed25519:"aa"});
 assert.equal(a.state,"HTTP_200_DELIVERY_RESPONSE_OBSERVED");
 assert.equal(a.receipt_state,"COMMISSIONED");
 assert.equal(a.receipt_signature_present,true);
 assert.equal(a.receipt_signature_cryptographically_verified,false);
 assert.equal(a.settlement_cryptographically_verified,false);
 assert.equal(a.delivered_artifact_bytes_verified,false);
 assert.equal(a.recipient_acceptance_verified,false);
});
test("fake signed-looking bytes are not verified",()=>{
 const a=classifyPaidResponse({status:"DELIVERED",sig_ed25519:"not-an-ed25519-signature"});
 assert.equal(a.receipt_signature_present,true);
 assert.equal(a.receipt_signature_cryptographically_verified,false);
});
test("a 200 empty object cannot become a completed purchase",()=>{
 const a=classifyPaidResponse({});
 assert.equal(a.state,"DELIVERY_UNKNOWN");
 assert.equal(a.receipt_state,null);
 assert.match(a.reason,/reconcile/);
});
test("a 200 error disguised as delivery is held",()=>{
 for(const s of ["ERROR","FAILED","REFUSED","PENDING","WAITING","UNKNOWN"]){
  const a=classifyPaidResponse({status:s});
  assert.equal(a.state,"DELIVERY_UNKNOWN",s);
 }
});
test("malformed body and arrays never imply delivery",()=>{
 for(const x of [null,undefined,"signed",[],true,1,{"status":{}}]){
  assert.equal(classifyPaidResponse(x).state,"DELIVERY_UNKNOWN");
 }
});
test("settled self-claim is still not settlement proof",()=>{
 const a=classifyPaidResponse({status:"SETTLED"});
 assert.equal(a.state,"HTTP_200_DELIVERY_RESPONSE_OBSERVED");
 assert.equal(a.settlement_cryptographically_verified,false);
});
test("declared delivery state may qualify response but no receiver acceptance",()=>{
 const a=classifyPaidResponse({delivery_state:"DELIVERED"});
 assert.equal(a.state,"HTTP_200_DELIVERY_RESPONSE_OBSERVED");
 assert.equal(a.recipient_acceptance_verified,false);
});
test("a response-only arbitrary object with schema cannot settle payment",()=>{
 const a=classifyPaidResponse({schema:"csoai.evidence-bundle/0.1",result:{"abc":1}});
 assert.equal(a.state,"DELIVERY_UNKNOWN");
});

test("contradictory response status and delivery label fail closed",()=>{
 for(const body of [{status:"PENDING",delivery_state:"DELIVERED"},
                    {status:"COMMISSIONED",delivery_state:"FAILED"},
                    {status:"ERROR",delivery_state:"SETTLED"}]){
  const r=classifyPaidResponse(body);
  assert.equal(r.state,"DELIVERY_UNKNOWN");
  assert.equal(r.receipt_state,null);
  assert.equal(r.settlement_cryptographically_verified,false);
 }
});


test("explicitly failed or pending settlement cannot be labelled BOUGHT transport",()=>{
 const inconsistent=[
  {status:"COMMISSIONED",delivery_state:"DELIVERED",settlement_state:"FAILED"},
  {status:"SUCCESS",delivery_state:"READY",settlement_state:"PENDING"},
  {status:"DELIVERED",settlement_state:"REJECTED"},
  {status:"DELIVERED",settlement_state:"UNKNOWN"},
  {status:"DELIVERED",settlement_state:null},
  {status:"DELIVERED",settlement_state:{state:"SETTLED"}},
 ];
 for(const body of inconsistent){
  const r=classifyPaidResponse(body);
  assert.equal(r.state,"DELIVERY_UNKNOWN",JSON.stringify(body));
  assert.equal(r.receipt_state,null);
  assert.match(r.reason,/inconsistent settlement claim/);
  assert.equal(r.receipt_signature_cryptographically_verified,false);
  assert.equal(r.settlement_cryptographically_verified,false);
  assert.equal(r.delivered_artifact_bytes_verified,false);
  assert.equal(r.recipient_acceptance_verified,false);
 }
});

test("a consistent settlement claim is still unverified transport only",()=>{
 const response=classifyPaidResponse({status:"COMMISSIONED",delivery_state:"DELIVERED",
   settlement_state:"SETTLED",sig_ed25519:"not-proof"});
 assert.equal(response.state,"HTTP_200_DELIVERY_RESPONSE_OBSERVED");
 assert.equal(response.receipt_signature_present,true);
 assert.equal(response.receipt_signature_cryptographically_verified,false);
 assert.equal(response.settlement_cryptographically_verified,false);
 assert.equal(response.delivered_artifact_bytes_verified,false);
 assert.equal(response.recipient_acceptance_verified,false);
});

test("settlement alone never establishes delivery",()=>{
 const response=classifyPaidResponse({settlement_state:"SETTLED"});
 assert.equal(response.state,"DELIVERY_UNKNOWN");
});
