#!/usr/bin/env node
// SPDX-License-Identifier: MIT
/** Offline independent readback comparison: 2 executing platforms, 1 publisher.
 * This is NOT an independent publisher signature or external institution.
 */
import {readFileSync} from "node:fs";
import {fileURLToPath} from "node:url";
import path from "node:path";
const NAMES=["root","feed","capsules","gspc","regulation","hitl"];
export function verifyPair(local,remote){
 const failures=[];
 const check=(condition,code)=>{if(!condition)failures.push(code)};
 check(local?.schema==="csoai.public-evidence-cross-venue-readback/0.1","LOCAL_SCHEMA");
 check(remote?.schema===local?.schema,"REMOTE_SCHEMA");
 check(local?.execution_venue==="LOCAL_READ_ONLY","LOCAL_VENUE");
 check(remote?.execution_venue==="OPENSHIFT_DEV_SANDBOX","REMOTE_VENUE");
 check(local?.verdict==="HOLD_PUBLICATION_FRESHNESS_OR_SOURCE_SCOPE","LOCAL_HOLD");
 check(remote?.verdict===local?.verdict,"REMOTE_HOLD");
 check(JSON.stringify(local?.failures)===JSON.stringify(["root:HOLD_STALE","feed:HOLD_STALE"]),"EXACT_HOLD_REASONS");
 check(JSON.stringify(remote?.failures)===JSON.stringify(local?.failures),"COMMON_HOLD_REASONS");
 const sourceHashes={};
 for(const name of NAMES){
  const one=local?.source_status?.[name]?.sha256;
  const two=remote?.source_status?.[name]?.sha256;
  check(typeof one==="string"&&/^[a-f0-9]{64}$/.test(one)&&one===two,"SOURCE_HASH_MISMATCH:"+name);
  sourceHashes[name]=one||null;
 }
 check(local?.pinned_public_bytes_fingerprint_NOT_SIGNATURE===
       remote?.pinned_public_bytes_fingerprint_NOT_SIGNATURE,
       "SOURCE_FINGERPRINT_MISMATCH");
 for(const v of [local,remote]){
  check(v?.root_and_capsule_signature_verification_performed===false,"FALSE_CRYPTO_VERIFICATION");
  check(v?.qualified_human_decision_performed===false,"FALSE_REAL_HUMAN");
  check(v?.financial_effect_or_x402_payment_performed===false,"FALSE_FINANCIAL_EFFECT");
  check(v?.independent_model_evaluation_of_all_34_axes===false,"FALSE_34_AXIS_MEASUREMENT");
 }
 return {schema:"csoai.cross-venue-pinned-public-source-comparison/0.1",
   state:failures.length?"REJECT_MISMATCH":"SAME_SIX_PUBLIC_SOURCE_BYTES_HISTORICAL_FEED_AGE_ONLY_UNQUALIFIED",
   failures,source_count:NAMES.length,source_sha256:sourceHashes,
   fingerprint_NOT_SIGNED:local?.pinned_public_bytes_fingerprint_NOT_SIGNATURE??null,
   historical_feed_HOLD_STALE_claim_is_age_only_NOT_source_qualified:true,
   publisher_independence:false,external_institution_validated:false,
   signature_verified:false,financial_action:false};
}
const main=process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url);
if(main){
 const [a,b]=process.argv.slice(2);
 if(!a||!b)throw Error("Usage: node verify-two-venues.mjs local.json openshift.json");
 const result=verifyPair(JSON.parse(readFileSync(a)),JSON.parse(readFileSync(b)));
 console.log(JSON.stringify(result,null,2));
 if(result.failures.length)process.exitCode=2;
}
