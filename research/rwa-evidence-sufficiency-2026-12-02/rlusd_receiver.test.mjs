import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { checkReport, replaySources, ISSUER, CURRENCY_HEX } from "./rlusd_receiver.mjs";

const base=JSON.parse(readFileSync(new URL("./rlusd-actual-issuer-accountroot.json",import.meta.url),"utf8"));
const changed=modify=>{const v=structuredClone(base);modify(v);return v};
function errorCode(data,expected){
  const x=checkReport(data);
  assert.equal(x.state,"REJECT_INVALID_PUBLIC_EVIDENCE_PROFILE");
  assert.ok(x.errors.some(y=>y.includes(expected)),x.errors.join(", "));
}
test("true bounded public issuer and two-endpoint record validated offline",()=>{
  const x=checkReport(base);
  assert.equal(x.state,"PUBLIC_SOURCE_METADATA_REPLAY_PROFILE_VALID_ONLY");
  assert.equal(x.errors.length,0);
  assert.equal(x.legal_rights_verified,false);
  assert.equal(x.actual_cash_settlement,false);
});
test("bad report type refused",()=>{assert.deepEqual(checkReport(null).errors,["REPORT_TYPE"])});
test("wrong asset refused",()=>errorCode(changed(x=>x.issuer_product="BlackRock BUIDL"),"WRONG_ASSET"));
test("wrong network refused",()=>errorCode(changed(x=>x.network="Devnet"),"WRONG_NETWORK"));
test("wrong schema refused",()=>errorCode(changed(x=>x.schema="csoai.fake/1"),"REPORT_SCHEMA"));
test("forged issuer ID refused",()=>errorCode(changed(x=>x.published_declared_identity.declared_mainnet_account="fake"),"ISSUER_DECLARATION_CHANGED"));
test("forged RLUSD currency refused",()=>errorCode(changed(x=>x.published_declared_identity.declared_currency_hex="000"),"ISSUER_DECLARATION_CHANGED"));
test("missing source refused",()=>errorCode(changed(x=>delete x.public_sources.ripple_reserve_transparency),"SOURCE_COUNT"));
test("source host substitution refused",()=>errorCode(changed(x=>x.public_sources.ripple_developer_document.url="https://evil.example"),"SOURCE_UNQUALIFIED"));
test("missing source SHA refused",()=>errorCode(changed(x=>x.public_sources.ripple_rlusd_legal_terms.source_sha256=null),"SOURCE_UNQUALIFIED"));
test("stale issuer source state refused",()=>errorCode(changed(x=>x.public_sources.ripple_developer_document.read_state="UNCHECKABLE"),"SOURCE_UNQUALIFIED"));
test("forged validated AccountRoot source refused",()=>errorCode(changed(x=>x.rpc_operators.xrplcluster.source="https://unknown.example"),"OPERATOR_UNQUALIFIED"));
test("extra unqualified operator refused",()=>errorCode(changed(x=>x.rpc_operators.fake={}),"OPERATOR_COUNT"));
test("wrong account in selected fields refused",()=>errorCode(changed(x=>x.rpc_operators.ripple_s1.account_data_selected.Account="other"),"OPERATOR_UNQUALIFIED"));
test("selected fields modified without rehash refused",()=>errorCode(changed(x=>x.rpc_operators.ripple_s1.account_data_selected.Flags+=2),"ACCOUNT_DATA_DIGEST_MISMATCH"));
test("ledger index mismatch refused",()=>errorCode(changed(x=>x.rpc_operators.ripple_s1.ledger_index+=1),"LEDGER_INDEX_DIFFER"));
test("ledger hash mismatch refused",()=>errorCode(changed(x=>x.rpc_operators.ripple_s1.ledger_hash="f".repeat(64)),"LEDGER_HASH_DIFFER"));
test("issuer accounts must be identical at pinned ledger",()=>errorCode(changed(x=>x.rpc_operators.ripple_s1.account_data_sha256="f".repeat(64)),"ACCOUNT_DATA_DIFFER"));
test("false consensus or broader proof refused",()=>errorCode(changed(x=>x.observation_state="PROVES_RLUSD_RESERVES"),"MEASUREMENT_SCOPE_OVERCLAIM"));
test("unsigned historical observation cannot be passed as SCITT receipt",()=>errorCode(changed(x=>x.scitt_receipt={proof:"forged"}),"SIGNED_MEASUREMENT_FABRICATED"));
test("no canonical GSPC certificate invented",()=>errorCode(changed(x=>x.is_canonical_measurement_capsule=true),"SIGNED_MEASUREMENT_FABRICATED"));
test("no source report implies bank/legal entitlement",()=>errorCode(changed(x=>x.beneficial_ownership="YES"),"REGULATORY_OR_ASSET_RIGHTS_OVERCLAIM"));
test("no source report proves reserve accountant statements",()=>errorCode(changed(x=>x.reserve_claim="ACCOUNTANT_VERIFIED"),"REGULATORY_OR_ASSET_RIGHTS_OVERCLAIM"));
test("no source report qualifies a human authorisation",()=>errorCode(changed(x=>x.meok_human.mandate_verified=true),"HUMAN_OR_FINANCIAL_AUTHORITY_OVERCLAIM"));
test("no source report authorises a transfer",()=>errorCode(changed(x=>x.may_transfer=true),"HUMAN_OR_FINANCIAL_AUTHORITY_OVERCLAIM"));
test("no source report authorises settlement",()=>errorCode(changed(x=>x.may_settle=true),"HUMAN_OR_FINANCIAL_AUTHORITY_OVERCLAIM"));
test("exact report cannot accept changed currency or issuer",()=>{
 const x=checkReport(base);
 assert.equal(base.published_declared_identity.declared_mainnet_account,ISSUER);
 assert.equal(base.published_declared_identity.declared_currency_hex,CURRENCY_HEX);
 assert.equal(x.accredited_certification,false);
});
test("mutated public source bytes are HOLD not a legal change finding",async()=>{
 const seen=[];
 const fake=async(url,init)=>{
   seen.push([url,init.method,init?.body?JSON.parse(init.body):null]);
   if(init.method==="GET")return new Response("<html>some changed page</html>",{status:200});
   return new Response("{}",{status:200});
 };
 const r=await replaySources(base,fake);
 assert.equal(r.state,"HOLD_SOURCE_OR_LEDGER_REPLAY_NOT_FULLY_REPRODUCED");
 assert.ok(r.errors.includes("ripple_developer_document:DIFF_SOURCE_BYTES_NOT_MATERIALITY"));
 assert.equal(r.legal_applicability_established,false);
 assert.equal(seen.filter(x=>x[1]==="GET").length,3);
 assert.equal(seen.filter(x=>x[1]==="POST").length,2);
 for(const [url,method,body] of seen.filter(x=>x[1]==="POST")){
   assert.equal(body.method,"account_info");
   assert.equal(body.params[0].account,ISSUER);
   assert.equal(body.params[0].ledger_index,base.two_endpoint_comparison.ledger_index);
   assert.ok(url.startsWith("https://"));
 }
});
test("unexpected network failure never returns CLEAR",async()=>{
 const r=await replaySources(base,async()=>{throw Error("network down")});
 assert.equal(r.state,"HOLD_SOURCE_OR_LEDGER_REPLAY_NOT_FULLY_REPRODUCED");
 assert.equal(r.source_checks.length,5);
 assert.equal(r.action_or_payment_performed,false);
 assert.equal(r.actual_scitt_receipt,false);
});
test("bad input rejected before any remote lookup",async()=>{
 let queries=0;
 const r=await replaySources(changed(x=>x.may_certify=true),async()=>{queries+=1;throw Error("should not fetch")});
 assert.equal(queries,0);
 assert.ok(r.errors.length>0);
});
