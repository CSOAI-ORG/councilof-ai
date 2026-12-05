/** Historical portable-receipt experiment, not a new wire standard or production authority.
 * The sender constructs paths from the published leaf lists; the receiver uses only the
 * verified signed index and each receipt, not the lists or any network request.
 */
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {performance} from 'node:perf_hooks';
import {verifySidecar,verifyInclusionReceipt,sidesFor,readCapsuleInput,recomputeCapsuleId} from './verified-receipt.mjs';
const sha=b=>createHash('sha256').update(b).digest();
const hx=b=>sha(b).toString('hex');
const fixtureRaw=readFileSync(new URL('./fixture.json',import.meta.url));
assert.equal(hx(fixtureRaw),'4217d1a07056e0cde5c8a4464bbdc8ee69bfd3fd3128ded901f898ce2237b143');
const f=JSON.parse(fixtureRaw),sig=JSON.parse(f.signature_text);
const coldBytes=Buffer.byteLength(f.index_text)+Buffer.byteLength(f.signature_text);
const pinned='6e70e0d1157f77ac6b1ef300e73dbcf3a3886481810024aa8deae51c543afa7e';
async function trust(indexText,signatureText,expected){
 assert.equal(hx(Buffer.from(indexText)),expected,'CHECKPOINT_PIN');
 const index=JSON.parse(indexText),s=JSON.parse(signatureText);
 const verdict=await verifySidecar({state:'OK',url:'offline-fixture',text:signatureText,json:s},indexText);
 assert.equal(verdict.state,'VERIFIES');
 assert.equal(index.index_root,s.payload.index_root);
 assert.equal(index.n_capsules_total,s.payload.n_capsules_total);
 assert.equal(index.batches.length,s.payload.n_batches);
 assert.deepEqual(index.batches.map(b=>[b.adapter,b.n_capsules,b.merkle_root,b.record_sha256]),s.payload.batches);
 return Object.freeze({hash:expected,batches:Object.freeze(index.batches.map(b=>Object.freeze({merkle_root:b.merkle_root,n_capsules:b.n_capsules,kind:b.kind}))),date:index.date});
}
const start=performance.now();
const checkpoint=await trust(f.index_text,f.signature_text,pinned);
const coldFirstMs=performance.now()-start;
assert.equal(checkpoint.date,'2026-12-04');
function pack(batch,i,n,id,path){
 const b=Buffer.alloc(80+32*path.length);
 b.write('MCR1',0,4,'ascii');Buffer.from(pinned,'hex').copy(b,4);
 b.writeUInt16BE(batch,36);b.writeUInt32BE(i,38);b.writeUInt32BE(n,42);
 Buffer.from(id,'hex').copy(b,46);b.writeUInt16BE(path.length,78);
 path.forEach((v,k)=>Buffer.from(v.hash,'hex').copy(b,80+32*k));return b;
}
async function receive(b,cp,expectedId){
 if(!Buffer.isBuffer(b)||b.length<80||b.length>80+32*32||b.subarray(0,4).toString()!=='MCR1')return false;
 if(b.subarray(4,36).toString('hex')!==cp.hash)return false;
 const j=b.readUInt16BE(36),i=b.readUInt32BE(38),n=b.readUInt32BE(42),id=b.subarray(46,78).toString('hex'),count=b.readUInt16BE(78);
 if(id!==expectedId||j>=cp.batches.length||n!==cp.batches[j].n_capsules||count>32||b.length!==80+32*count)return false;
 const sides=sidesFor(i,n);if(!sides||sides.length!==count)return false;
 const path=sides.map((side,k)=>({side,hash:b.subarray(80+k*32,112+k*32).toString('hex')}));
 return (await verifyInclusionReceipt('0.2',id,{leaf_index:i,tree_size:n,path},cp.batches[j])).state==='VERIFIES';
}
// Independent sender construction. Strictly ascending real leaf IDs, promoted odd node.
const node=(a,b)=>sha(Buffer.concat([Buffer.from([1]),a,b]));
function build(ids){
 assert(ids.length&&ids.every((id,i)=>/^[0-9a-f]{64}$/.test(id)&&(!i||ids[i-1]<id)));
 const levels=[ids.map(id=>sha(Buffer.concat([Buffer.from([0]),Buffer.from(id,'hex')])))];
 while(levels.at(-1).length>1){
  const last=levels.at(-1),next=[];
  for(let i=0;i<last.length;i+=2)next.push(i+1<last.length?node(last[i],last[i+1]):last[i]);
  levels.push(next);
 }
 return {root:levels.at(-1)[0].toString('hex'),path(i){const p=[];for(const l of levels.slice(0,-1)){const k=i^1;if(k<l.length)p.push({side:i%2?'L':'R',hash:l[k].toString('hex')});i=Math.floor(i/2)}return p;}};
}
const sizes=[],jsonSizes=[],batchResults=[],controls={};let valid=0,wrongPosition=0,wrongSize=0,sampleBodies=0,sampleMixedKinds=0,totalProofBytes=0,fullBodyBundleBytes=0,first=null;
const proofStart=performance.now();
for(const [j,g] of f.groups.entries()){
 const batch=checkpoint.batches[j],ids=g.leaves,tree=build(ids);
 assert.equal(ids.length,batch.n_capsules);assert.equal(tree.root,batch.merkle_root);
 let max=0,sum=0;
 for(let i=0;i<ids.length;i++){
  const id=ids[i],path=tree.path(i),b=pack(j,i,ids.length,id,path);
  if(!first&&ids.length>1)first={b,id};
  assert(await receive(b,checkpoint,id),'VALID_PROOF:'+j+':'+i);valid++;sizes.push(b.length);max=Math.max(max,b.length);sum+=b.length;
  const json={index_sha256:pinned,batch:j,capsule_id:id,leaf_index:i,tree_size:ids.length,path};
  jsonSizes.push(Buffer.byteLength(JSON.stringify(json)));
  if(ids.length>1){const bad=Buffer.from(b);bad.writeUInt32BE((i+1)%ids.length,38);assert.equal(await receive(bad,checkpoint,id),false,'WRONG_POSITION');wrongPosition++;}
  const bad=Buffer.from(b);bad.writeUInt32BE(ids.length+1,42);assert.equal(await receive(bad,checkpoint,id),false,'WRONG_COUNT');wrongSize++;
  if(Object.hasOwn(g.samples,String(i))){
   const text=g.samples[String(i)],read=readCapsuleInput(text);assert(read.lex&&read.exact);
   assert.equal(await recomputeCapsuleId(read.lex),id);
   const c=JSON.parse(text);
   // Signed batch kind is a category, not a claim about every capsule's exact kind.
   // This historical operations batch has four known subtypes; do not change the capsule.
   if(c.kind!==batch.kind){assert.equal(batch.kind,'operations');assert(['operations.anchor','operations.deploy','operations.landing','operations.publication'].includes(c.kind));sampleMixedKinds++;}
   assert.equal(c.authority_state,'NONE: measurement only; this capsule grants and records no execution authority');
   fullBodyBundleBytes+=Buffer.byteLength(text)+b.length;sampleBodies++;
  }
 }
 totalProofBytes+=sum;batchResults.push({slug:g.slug,leaves:ids.length,max_binary_receipt_bytes:max,aggregate_binary_receipt_bytes:sum});
}
assert.equal(valid,10629);assert.equal(wrongPosition,10628);assert.equal(wrongSize,10629);assert.equal(sampleBodies,34);
const proofMs=performance.now()-proofStart;
const {b,id}=first;
async function reject(label,fn){try{if(await fn())throw Error('ACCEPTED:'+label);controls[label]='REJECTED';}catch(e){if(String(e).includes('ACCEPTED:'))throw e;controls[label]='REJECTED';}}
await reject('checkpoint_substitution',()=>{const x=Buffer.from(b);x[4]^=1;return receive(x,checkpoint,id)});
await reject('capsule_identity_substitution',()=>{const x=Buffer.from(b);x[46]^=1;return receive(x,checkpoint,id)});
await reject('bad_batch',()=>{const x=Buffer.from(b);x.writeUInt16BE(65535,36);return receive(x,checkpoint,id)});
await reject('tampered_sibling',()=>{const x=Buffer.from(b);x[80]^=1;return receive(x,checkpoint,id)});
await reject('trailing_bytes',()=>receive(Buffer.concat([b,Buffer.from([0])]),checkpoint,id));
await reject('truncated_path',()=>receive(b.subarray(0,b.length-1),checkpoint,id));
await reject('wrong_expected_capsule_id',()=>receive(b,checkpoint,'0'.repeat(64)));
await reject('untrusted_index_bytes',async()=>{await trust(f.index_text+' ',f.signature_text,pinned);return true});
await reject('forged_index_signature',async()=>{const q=structuredClone(sig);q.signature.sig_ed25519=(q.signature.sig_ed25519[0]==='0'?'1':'0')+q.signature.sig_ed25519.slice(1);await trust(f.index_text,JSON.stringify(q),pinned);return true});
const median=x=>{const a=[...x].sort((a,b)=>a-b);return a[Math.floor(a.length/2)]};
const summary={schema:'csoai.offline-capsule-receiver-study/0.1',source_revision:'af92b0471bca77f785177db239062804d351d12b',index_sha256:pinned,fixture_sha256:hx(fixtureRaw),batch_count:batchResults.length,valid_receipts:valid,wrong_position_rejected:wrongPosition,wrong_count_rejected:wrongSize,exact_capsule_bodies_recomputed:sampleBodies,exact_sample_kind_differs_from_batch_category:sampleMixedKinds,controls,binary_receipt:{min:Math.min(...sizes),median:median(sizes),max:Math.max(...sizes),total:totalProofBytes},json_receipt:{median:median(jsonSizes),max:Math.max(...jsonSizes),total:jsonSizes.reduce((a,b)=>a+b,0)},cold_checkpoint_bytes:coldBytes,amortized_checkpoint_bytes_per_receipt:coldBytes/valid,shared_checkpoint_plus_binary_receipts_bytes:coldBytes+totalProofBytes,per_receipt_checkpoint_plus_binary_receipts_bytes:coldBytes*valid+totalProofBytes,sampled_capsule_plus_binary_receipts_bytes:fullBodyBundleBytes,batches:batchResults,production_authority:false,scope:'HISTORICAL_SIGNED_INDEX_MEMBERSHIP_ONLY_NOT_FRESHNESS_OR_SCITT_CONFORMANCE'};
console.log(JSON.stringify({summary,result_sha256:hx(Buffer.from(JSON.stringify(summary))),runtime:{node:process.version,cold_first_checkpoint_ms:Math.round(coldFirstMs*1000)/1000,full_proof_and_mutation_loop_ms:Math.round(proofMs),no_network_calls_in_test:true}},null,2));
