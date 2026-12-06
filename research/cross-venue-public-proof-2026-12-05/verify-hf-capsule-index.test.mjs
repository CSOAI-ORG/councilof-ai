import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {verifyIndex} from "./verify-hf-capsule-index.mjs";

const here=new URL("./",import.meta.url);
const bytes=f=>readFileSync(new URL(f,here));
const current=bytes("hf-measurement-index-v0.2-2026-12-04.json");
const previous=bytes("hf-measurement-index-v0.2-2026-12-03.json");
const signed=JSON.parse(bytes("hf-measurement-index-v0.2-2026-12-04.signed.json"));
const did=JSON.parse(bytes("hf-board-public-did-key.json"));
const readback=JSON.parse(bytes("local-readback.json"));
const clone=x=>structuredClone(x);
const check=(c=current,p=previous,s=signed,d=did,r=readback)=>verifyIndex(c,p,s,d,r);
test("the real 4 Dec capsule index has an independently verified Ed25519 DID signature",()=>{
 const r=check();
 assert.equal(r.state,"PUBLISHER_SIGNATURE_AND_CHAIN_VERIFIED_WITH_PENDING_SOURCE_GAPS");
 assert.equal(r.errors.length,0);
 assert.equal(r.signature_verifies_against_publisher_did_assertion_key,true);
 assert.equal(r.tampered_payload_rejected,true);
 assert.equal(r.index_sha256,"6e70e0d1157f77ac6b1ef300e73dbcf3a3886481810024aa8deae51c543afa7e");
 assert.equal(r.chain_seq,40);
 assert.equal(r.predecessor_chain_link_verified,true);
});
test("staged signed HF Dec4 index is not the served Nov30 Cloudflare index",()=>{
 const r=check();
 assert.equal(r.mirror_state_at_captured_public_readback,"SIGNED_HF_INDEX_NOT_YET_SERVING_FROM_PUBLIC_MIRROR_AT_READBACK");
 assert.equal(r.source_adapters_not_updated.length,10);
 assert.equal(r.underlying_measurements_re_run_by_this_check,false);
 assert.equal(r.independent_external_institution_verification,false);
});
test("altered current index bytes fail the publisher signature artifact hash",()=>{
 const changed=JSON.parse(current);changed.n_capsules_total+=1;
 const r=check(Buffer.from(JSON.stringify(changed)));
 assert.equal(r.state,"REJECT_UNQUALIFIED_PUBLISHER_INDEX");
 assert.ok(r.errors.includes("ARTIFACT_SHA256_MISMATCH"));
});
test("different predecessor cannot pass the signed chain link",()=>{
 const changed=JSON.parse(previous);changed.as_of="2026-12-03T00:00:00Z";
 const r=check(current,Buffer.from(JSON.stringify(changed)));
 assert.equal(r.state,"REJECT_UNQUALIFIED_PUBLISHER_INDEX");
 assert.ok(r.errors.includes("PREDECESSOR_RAW_BYTES_MISMATCH"));
});
test("editing the signer payload while retaining signature fails",()=>{
 const s=clone(signed);s.payload.n_capsules_total=10630;
 const r=check(current,previous,s);
 assert.equal(r.state,"REJECT_UNQUALIFIED_PUBLISHER_INDEX");
 assert.ok(r.errors.includes("COUNT_MISMATCH"));
 assert.ok(r.errors.includes("ED25519_SIGNATURE_INVALID"));
});
test("revoking assertionMethod from public DID prevents signer qualification",()=>{
 const d=clone(did);d.assertionMethod=[];
 const r=check(current,previous,signed,d);
 assert.ok(r.errors.includes("DID_ASSERTION_AUTHORITY_NOT_PUBLISHED"));
});
test("fake public JWK does not validate signed bytes",()=>{
 const d=clone(did);
 d.verificationMethod[0].publicKeyJwk.x="A".repeat(43);
 const r=check(current,previous,signed,d);
 assert.ok(r.errors.includes("ED25519_SIGNATURE_INVALID"));
});
test("the signature is not an external SCITT receipt or confirmed OTS proof",()=>{
 const r=check();
 assert.equal(r.issued_receipt_by_external_scitt_transparency_service,undefined);
 assert.equal(r.independently_confirmed_ots_bitcoin_timestamp,false);
 assert.equal(r.accountant_or_legal_authority_established,false);
 assert.equal(r.this_is_not_the_separate_public_root_json,true);
});
test("null mirror evidence does not invent a matching production index",()=>{
 const r=check(current,previous,signed,did,null);
 assert.equal(r.mirror_state_at_captured_public_readback,"NO_PUBLIC_MIRROR_OBSERVATION");
 assert.equal(r.state,"PUBLISHER_SIGNATURE_AND_CHAIN_VERIFIED_WITH_PENDING_SOURCE_GAPS");
});
