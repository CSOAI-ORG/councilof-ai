#!/usr/bin/env node
// SPDX-License-Identifier: MIT
/** Independent verification of the historical 2026-12-04 Council capsule index.
 * Offline inputs; no issuer keys, remote writes, transactions or OTS claims.
 * This does not validate the truth/freshness of 10 carried NOT_UPDATED batches.
 */
import {createHash,createPublicKey,verify} from "node:crypto";
import {readFileSync} from "node:fs";
import {fileURLToPath} from "node:url";
import path from "node:path";

const ID="did:web:csoai.org#board-attestation-1";
const CODE="csoai.capsule-index-publisher-signature-and-predecessor/0.1";
const sha=b=>createHash("sha256").update(b).digest("hex");
const sortDeep=x=>Array.isArray(x)?x.map(sortDeep):
    x&&typeof x==="object"?Object.fromEntries(Object.keys(x).sort().map(k=>[k,sortDeep(x[k])])):x;
const canon=x=>Buffer.from(JSON.stringify(sortDeep(x)),"utf8");
export function verifyIndex(currentBytes,previousBytes,signedRecord,didDoc,publicMirror){
 const errors=[],check=(x,reason)=>{if(!x)errors.push(reason)};
 let current,previous;
 try{current=JSON.parse(currentBytes);previous=JSON.parse(previousBytes);}
 catch{return {schema:CODE,state:"REJECT_INVALID_INDEX_JSON",errors:["INVALID_INDEX_JSON"]};}
 const p=signedRecord?.payload, s=signedRecord?.signature;
 check(current?.schema==="csoai.measurement-capsule-index/0.3","CURRENT_SCHEMA");
 check(signedRecord?.schema==="csoai.signed-run/0.1","SIGNER_SCHEMA");
 check(p?.artifact?.sha256===sha(currentBytes),"ARTIFACT_SHA256_MISMATCH");
 check(p?.artifact?.as_of===current?.as_of,"ARTIFACT_ASOF_MISMATCH");
 check(p?.artifact?.schema===current?.schema,"ARTIFACT_SCHEMA_MISMATCH");
 check(p?.index_root===current?.index_root,"MERKLE_ROOT_FIELD_MISMATCH");
 check(p?.n_capsules_total===current?.n_capsules_total&&
       p?.n_batches===current?.batches?.length,"COUNT_MISMATCH");
 check(current?.prev_index_sha256===sha(previousBytes),"PREDECESSOR_RAW_BYTES_MISMATCH");
 check(current?.prev_date===previous?.date&&
       current?.chain_seq===previous?.chain_seq+1,"CHAIN_STEP_OR_DATE_MISMATCH");
 check(current?.chain_seq===40 && current?.date==="2026-12-04","OBSERVATION_DAY_NOT_FROZEN");
 check(Array.isArray(current?.pending_source)&&current.pending_source.length===10,"PENDING_ADAPTER_DENOMINATOR_CHANGED");
 const method=didDoc?.verificationMethod?.find?.(m=>m.id===ID);
 check(didDoc?.id==="did:web:csoai.org" && didDoc?.assertionMethod?.includes?.(ID)&&!!method,
       "DID_ASSERTION_AUTHORITY_NOT_PUBLISHED");
 check(s?.did===ID&&s?.alg==="Ed25519"&&
       typeof s?.sig_ed25519==="string"&&/^[a-f0-9]{128}$/.test(s.sig_ed25519),
       "WRONG_SIGNER_OR_SIGNATURE_ENCODING");
 let signatureVerified=false,controlRejected=false;
 if(method?.publicKeyJwk && typeof s?.sig_ed25519==="string"&&/^[a-f0-9]{128}$/.test(s.sig_ed25519)){
  try{
   const key=createPublicKey({key:method.publicKeyJwk,format:"jwk"});
   const sig=Buffer.from(s.sig_ed25519,"hex");
   signatureVerified=verify(null,canon(p),key,sig);
   const clone=structuredClone(p);clone.n_capsules_total=(clone.n_capsules_total??0)+1;
   controlRejected=!verify(null,canon(clone),key,sig);
  }catch{errors.push("CRYPTO_VERIFY_EXCEPTION");}
 }
 check(sha(canon(p))===s?.payload_sha256,"CANONICAL_PAYLOAD_DIGEST_MISMATCH");
 check(signatureVerified,"ED25519_SIGNATURE_INVALID");
 check(controlRejected,"NEGATIVE_CONTROL_SIGNATURE_NOT_REJECTED");
 const served=publicMirror?.source_status?.capsules;
 let mirrorState="NO_PUBLIC_MIRROR_OBSERVATION";
 if(served?.sha256){
  mirrorState=served.sha256===sha(currentBytes)?"PUBLIC_MIRROR_SAME_BYTES":
    "SIGNED_HF_INDEX_NOT_YET_SERVING_FROM_PUBLIC_MIRROR_AT_READBACK";
 }
 return {
  schema:CODE,
  state:errors.length?"REJECT_UNQUALIFIED_PUBLISHER_INDEX":
   "PUBLISHER_SIGNATURE_AND_CHAIN_VERIFIED_WITH_PENDING_SOURCE_GAPS",
  errors,
  signed_at:s?.signed_at??null,as_of:current?.as_of??null,
  index_sha256:sha(currentBytes),previous_index_sha256:sha(previousBytes),
  chain_seq:current?.chain_seq??null,index_root:current?.index_root??null,
  n_capsules_total:current?.n_capsules_total??null,batch_count:current?.batches?.length??null,
  source_adapters_not_updated:current?.pending_source?.map?.(x=>x.adapter)??[],
  signature_verifies_against_publisher_did_assertion_key:signatureVerified,
  tampered_payload_rejected:controlRejected,
  predecessor_chain_link_verified:current?.prev_index_sha256===sha(previousBytes),
  mirror_state_at_captured_public_readback:mirrorState,
  underlying_measurements_re_run_by_this_check:false,
  accountant_or_legal_authority_established:false,
  independently_confirmed_ots_bitcoin_timestamp:false,
  independent_external_institution_verification:false,
  this_is_not_the_separate_public_root_json:true
 };
}
const self=process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url);
if(self){
 const [cur,prev,signed,did,publicSnapshot]=process.argv.slice(2);
 if(!cur||!prev||!signed||!did||!publicSnapshot)throw Error("Usage: node verify-hf-capsule-index.mjs current.json previous.json signed.json did.json public-readback.json");
 const out=verifyIndex(readFileSync(cur),readFileSync(prev),JSON.parse(readFileSync(signed)),
    JSON.parse(readFileSync(did)),JSON.parse(readFileSync(publicSnapshot)));
 console.log(JSON.stringify(out,null,2));if(out.errors.length)process.exitCode=2;
}
