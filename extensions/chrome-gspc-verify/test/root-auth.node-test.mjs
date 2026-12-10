// Independent Node.js 22 cryptographic regression for the extension's published-root path.
// Zero network calls, no signatures minted, no API keys and no production changes.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import {
  STATES, verifyPublicRootEnvelope, checkInclusion, boundedMerkleRootFromProof,
  merkleRootFromLeaves,
} from "../lib/gspcVerify.mjs";
const root=JSON.parse(readFileSync(new URL("../../../public/root.json",import.meta.url)));
const sha=root.card_sha256[2];
const wrapped=JSON.parse(readFileSync(new URL("../../../public/cards/"+sha.slice(0,16)+".json",import.meta.url)));
const proof={
  schema:"csoai.public-root-proof/0.1",kind:"inclusion",free:true,
  as_of:root.as_of,sha256:sha,index:2,proof:wrapped.proof,
  merkle_root:root.merkle_root,card_count:root.card_count
};
const clone=(x)=>structuredClone(x);
const fetcher=(p=proof,r=root)=>(async url=>
  url.endsWith("/root.json")?{status:200,body:r}:{status:p.error==="not_found"?404:200,body:p});
test("historical 452-leaf root validates its real pinned Ed25519 signature and leaf tree",async()=>{
  const v=await verifyPublicRootEnvelope(root);
  assert.equal(v.state,STATES.VALID);
  assert.equal(await merkleRootFromLeaves(root.card_sha256),root.merkle_root);
});
test("original committed wrapper is cryptographically VERIFIED inclusion",async()=>{
  const v=await checkInclusion(sha,fetcher());
  assert.equal(v.state,STATES.VALID,v.reason);
  assert.equal(v.index,2);
  assert.match(v.reason,/freshness not assessed/);
});
test("changing the issuer-signed count fails before inclusion",async()=>{
  const r=clone(root);r.card_count++;
  assert.equal((await verifyPublicRootEnvelope(r)).state,STATES.INVALID);
  assert.equal((await checkInclusion(sha,fetcher(proof,r))).state,STATES.INVALID);
});
test("editing a leaf but not the envelope signature is rejected",async()=>{
  const r=clone(root);r.card_sha256[2]="ab".repeat(32);
  const v=await verifyPublicRootEnvelope(r);
  assert.equal(v.state,STATES.INVALID);
});
test("invalid root issuer signature cannot be bypassed by a valid-looking proof",async()=>{
  const r=clone(root);r.sig_ed25519="00".repeat(64);
  assert.equal((await checkInclusion(sha,fetcher(proof,r))).state,STATES.INVALID);
});
test("missing independently fetched root means UNCHECKABLE, never VALID",async()=>{
  const v=await checkInclusion(sha,async url=>url.endsWith("/root.json")?
    {status:503,body:null}:{status:200,body:proof});
  assert.equal(v.state,STATES.UNCHECKABLE);
});
test("forged count from the proof response is INVALID against signed root",async()=>{
  const v=await checkInclusion(sha,fetcher({...proof,card_count:root.card_count+1}));
  assert.equal(v.state,STATES.INVALID);
});
test("forged root hash from proof response is INVALID against signed root",async()=>{
  const v=await checkInclusion(sha,fetcher({...proof,merkle_root:"ab".repeat(32)}));
  assert.equal(v.state,STATES.INVALID);
});
test("forged leaf position is INVALID even if proof hash looks plausible",async()=>{
  const v=await checkInclusion(sha,fetcher({...proof,index:root.card_count}));
  assert.equal(v.state,STATES.INVALID);
});
test("wrong proof path cannot reproduce authenticated signed root",async()=>{
  const v=await checkInclusion(sha,fetcher({...proof,proof:["00".repeat(32),...wrapped.proof.slice(1)]}));
  assert.equal(v.state,STATES.INVALID);
});
test("extra Merkle sibling is invalid even when the path initially matches",async()=>{
  const v=await checkInclusion(sha,fetcher({...proof,proof:[...wrapped.proof,"00".repeat(32)]}));
  assert.equal(v.state,STATES.INVALID);
  assert.match(v.reason,/tree size|path rule/);
});
test("tree-size-dependent path refuses an impossible odd-tail sibling",async()=>{
  const leaf="aa".repeat(32);
  // Three leaves: leaf 2 must pair with itself at the bottom level.
  await assert.rejects(
    ()=>boundedMerkleRootFromProof(leaf,2,["bb".repeat(32),"cc".repeat(32)],3),
    /ODD_TAIL_NOT_DUPLICATED/
  );
});
test("verified absence from a signed root is not falsely called forgery",async()=>{
  const id="00".repeat(32);
  const v=await checkInclusion(id,fetcher({error:"not_found",reason:"not a leaf"}));
  assert.equal(v.state,STATES.INVALID);
  assert.match(v.reason,/not a finding of forgery/i);
});
test("not_found contradicting a signed leaf roster is UNCHECKABLE",async()=>{
  const v=await checkInclusion(sha,fetcher({error:"not_found",reason:"not a leaf"}));
  assert.equal(v.state,STATES.UNCHECKABLE);
});
test("malformed root cannot confer authority",async()=>{
  const r=clone(root);delete r.sig_ed25519;
  assert.equal((await checkInclusion(sha,fetcher(proof,r))).state,STATES.UNCHECKABLE);
});
test("missing ID does not issue any network call",async()=>{
  let called=0;
  const v=await checkInclusion(null,async()=>{called++;throw Error("unexpected")});
  assert.equal(v.state,STATES.UNCHECKABLE);
  assert.equal(called,0);
});
