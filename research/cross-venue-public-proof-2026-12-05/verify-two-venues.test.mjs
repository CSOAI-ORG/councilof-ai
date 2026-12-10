import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {verifyPair} from "./verify-two-venues.mjs";
const local=JSON.parse(readFileSync(new URL("./local-readback.json",import.meta.url),"utf8"));
const remote=JSON.parse(readFileSync(new URL("./openshift-readback.json",import.meta.url),"utf8"));
const copy=x=>structuredClone(x);
test("genuine recorded local and OpenShift readbacks agree on six source SHA256s",()=>{
 const r=verifyPair(local,remote);
 assert.equal(r.state,"SAME_SIX_PUBLIC_SOURCE_BYTES_HISTORICAL_FEED_AGE_ONLY_UNQUALIFIED");
 assert.equal(r.failures.length,0);
 assert.equal(Object.keys(r.source_sha256).length,6);
 assert.equal(r.publisher_independence,false);
 assert.equal(r.historical_feed_HOLD_STALE_claim_is_age_only_NOT_source_qualified,true);
 assert.equal(r.signature_verified,false);
});
test("a changed source in one venue cannot become same evidence",()=>{
 const r=copy(remote);r.source_status.capsules.sha256="a".repeat(64);
 assert.ok(verifyPair(local,r).failures.includes("SOURCE_HASH_MISMATCH:capsules"));
});
test("a falsely green root or feed from one venue is rejected",()=>{
 const r=copy(remote);r.failures=[];r.verdict="NO_BREACH_OF_THESE_TWO_PUBLISHED_AGE_POLICIES";
 assert.ok(verifyPair(local,r).failures.includes("REMOTE_HOLD"));
});
test("OpenShift completed job does not confer signatures or qualified human",()=>{
 const r=copy(remote);r.qualified_human_decision_performed=true;
 assert.ok(verifyPair(local,r).failures.includes("FALSE_REAL_HUMAN"));
});
test("same declared result cannot be source-authenticated by a plain fingerprint",()=>{
 const r=verifyPair(local,remote);
 assert.equal(r.external_institution_validated,false);
 assert.equal(r.financial_action,false);
 assert.equal(r.fingerprint_NOT_SIGNED,"0a6918c18f47a2b6b8dcb164ff38166635369b8e7baab048ec0aa68bab0eae08");
});
