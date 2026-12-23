import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {capsuleId,merkle,validateBatch} from "./rwa_venturi_research_receiver.mjs";

const base=JSON.parse(readFileSync(new URL("./rwa-venturi-capsule-research.json",import.meta.url),"utf8"));
const clone=()=>structuredClone(base);
function refuse(v,reason){
 const r=validateBatch(v);
 assert.equal(r.state,"REJECT_OR_HOLD_NONPORTABLE_RESEARCH_CAPSULE");
 assert.ok(r.errors.some(s=>s.includes(reason)),r.errors.join(", "));
}
test("3 real-source v0.2 research capsules and signed-state refusal",()=>{
 const x=validateBatch(base);
 assert.equal(x.state,"THREE_UNSIGNED_VENTURI_CAPSULES_AND_RFC6962_REPLAYED");
 assert.equal(x.errors.length,0);
 assert.equal(x.ids.length,3);
 assert.equal(x.official_gspc_measurement,false);
 assert.equal(x.authentic_scitt_receipt,false);
});
test("Python and independent JavaScript JCS capsule IDs are byte equal",()=>{
 for(const c of base.capsules)assert.equal(capsuleId(c),c.capsule_id);
});
test("RFC6962 over three 32-byte IDs matches existing Venturi root",()=>{
 assert.equal(merkle(base.capsules.map(c=>c.capsule_id)),base.batch_unsigned_rfc6962_merkle_root);
});
test("sorted Merkle leaves are independent of authored order",()=>{
 assert.equal(merkle([...base.capsules].reverse().map(c=>c.capsule_id)),
              base.batch_unsigned_rfc6962_merkle_root);
});
test("single RFC6962 leaf is domain-separated",()=>{
 const id=base.capsules[0].capsule_id;
 assert.match(merkle([id]),/^[a-f0-9]{64}$/);
 assert.notEqual(merkle([id]),id);
});
test("invalid Merkle leaf length rejected",()=>{
 assert.throws(()=>merkle(["no"]),/WRONG_CAPSULE_ID_SHAPE/);
});
test("changed source bytes invalidate capsule ID",()=>{
 const x=clone();x.capsules[1].sources.official_issuer_pdf_sha256="f".repeat(64);
 refuse(x,"CAPSULE_JCS_ID");
});
test("issuer report source pin cannot be substituted even if re-hashed",()=>{
 const x=clone();x.capsules[1].sources.official_issuer_pdf_sha256="f".repeat(64);
 x.capsules[1].capsule_id=capsuleId(x.capsules[1]);
 refuse(x,"REPORT_PDF_SOURCE_DRIFT");
});
test("changing uncheckable to compliant or consistent is refused",()=>{
 const x=clone();x.capsules[2].measurement_state="CONSISTENT";
 x.capsules[2].capsule_id=capsuleId(x.capsules[2]);
 refuse(x,"CAPSULE_STATE");
});
test("fake issuer-to-trustee legal interest denied",()=>{
 const x=clone();x.capsules[2].differential.issuer_to_trustee_rights_asof_report="CONFIRMED";
 x.capsules[2].capsule_id=capsuleId(x.capsules[2]);
 refuse(x,"ISSUER_TRUSTEE_LEGAL_TIMELINE_OVERCLAIM");
});
test("real source cross-network misjoin denied",()=>{
 const x=clone();x.capsules[2].differential.network_and_date_equivalence=true;
 x.capsules[2].capsule_id=capsuleId(x.capsules[2]);
 refuse(x,"CROSS_NETWORK_OR_ASOF_FALSE_CLEAR");
});
test("inventing an EU 417 law binding to NY US issuer denied",()=>{
 const x=clone();x.provision_binding=[{provision_id:"fake-eu"}];
 refuse(x,"FALSE_EU_REGULATORY_BINDING");
});
test("inventing signed Transparency Service receipt denied",()=>{
 const x=clone();x.scitt={receipt:"imaginary"};
 refuse(x,"FORGED_SIGNATURE_OR_TS");
});
test("inventing a signer and root ceremony denied",()=>{
 const x=clone();x.signer={kid:"did:fake"};x.ots="confirmed";
 refuse(x,"FORGED_SIGNATURE_OR_TS");
});
test("reporting research source as official GSPC grade denied",()=>{
 const x=clone();x.official_measurement=true;
 refuse(x,"FALSE_GSPC_AUTHORITY");
});
test("33 historical A2A capsules and 33 BFT roles cannot be conflated",()=>{
 const x=clone();x.historic_a2a_33_batch_unchanged=false;
 refuse(x,"33_AND_34_MISATTRIBUTION");
});
test("invented operational effect denied",()=>{
 const x=clone();x.capsules[0].effect_reference={asset_transfer:"SETTLED"};
 x.capsules[0].capsule_id=capsuleId(x.capsules[0]);
 refuse(x,"AUTHORITY_OR_EFFECT");
});
test("source graph dependency pin cannot be fabricated",()=>{
 const x=clone();x.capsules[0].sources.evidence_fabric_graph_jcs_sha256="f".repeat(64);
 x.capsules[0].capsule_id=capsuleId(x.capsules[0]);
 refuse(x,"EVIDENCE_GRAPH_JOIN");
});
test("false 4th capsule cannot be included in historic root",()=>{
 const x=clone();x.capsules.push({...x.capsules[0]});x.capsule_count=4;
 assert.equal(validateBatch(x).state,"REJECT_BAD_BATCH");
});
test("simple no-signature success never implies legal ownership",()=>{
 const r=validateBatch(base);
 assert.equal(r.legal_title_or_finance_settlement,false);
 assert.equal(r.actual_human_reviewer,false);
 assert.equal(r.signed_root_ceremony,false);
});
