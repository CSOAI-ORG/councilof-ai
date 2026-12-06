import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import {join} from 'node:path';
import {trust,inspect,receive,hex} from './detached.mjs';
const dir=process.argv[2]||'hardening',read=n=>readFileSync(join(dir,n));
const OLD='6e70e0d1157f77ac6b1ef300e73dbcf3a3886481810024aa8deae51c543afa7e';
const a=trust(read('prior-index.json'),read('prior-index.signed.json'),OLD),b=trust(read('index.json'),read('index.signed.json'));
const prior=JSON.parse(read('prior-index.json')),next=JSON.parse(read('index.json'));
assert.equal(next.prev_index_sha256,a.pin);assert.equal(next.prev_index_root,a.root);assert.equal(next.chain_seq,prior.chain_seq+1);assert.equal(a.root,b.root);
assert.deepEqual(a.batches.map(x=>[x.adapter,x.n_capsules,x.record_sha256,x.merkle_root]),b.batches.map(x=>[x.adapter,x.n_capsules,x.record_sha256,x.merkle_root]));
const roster=JSON.parse(read('catalog.json'));let unchanged=0,rebound=0,stale=0,objectReads=0;
for(const row of roster){
 const n=read('envelopes/'+row.id+'.mcd'),o=Buffer.from(n);Buffer.from(a.pin,'hex').copy(o,4);
 const x=inspect(o,a,row.id),y=inspect(n,b,row.id);assert.equal(x.digest,y.digest);assert.equal(x.length,y.length);assert.equal(x.id,y.id);unchanged++;
 const fail=await receive(o,b,row.id,()=>{objectReads++;throw Error('must not retrieve')});assert.equal(fail.state,'REJECTED');stale++;
 const expected=await receive(n,b,row.id,(digest,len)=>{assert.equal(digest,row.digest);assert.equal(len,row.length);return read('objects/'+digest+'.json')});
 assert.equal(expected.body_state,'ORIGINAL_BODY_VERIFIED');assert.equal(expected.current_applicability,'NOT_ASSESSED');assert.equal(expected.production_authority,false);rebound++;
}
assert.equal(objectReads,0);
const sources=['safe-review-outcome.schema.json','charter-profile.json','harness-convergence.json'];
const sourceHashes=Object.fromEntries(sources.map(n=>[n,hex(readFileSync('policy/'+n))]));
const flow=JSON.parse(readFileSync('policy/harness-convergence.json'));assert.equal(flow.action_policy.completion_rule,'No completed state without executor evidence.');assert.equal(flow.authority_map['Harness X'],'distribution and format rendering');assert.equal(flow.authority_map['GSPC'],'measurement and admission');
const charter=JSON.parse(readFileSync('policy/charter-profile.json'));assert.equal(charter.release_id,'2026-11-29');
const r={schema:'csoai.detached-fluid-bridge/0.1',prior_checkpoint:a.pin,current_checkpoint:b.pin,prior_seq:prior.chain_seq,current_seq:next.chain_seq,root_unchanged:true,unchanged_original_object_identities:unchanged,old_envelopes_rejected_under_new_checkpoint:stale,current_envelopes_verified_from_cached_bytes:rebound,old_wrong_checkpoint_attempts_resolver_calls:objectReads,fresh_adapters:Object.values(next.freshness.adapters).filter(x=>x.state==='FRESH').length,policy_source_sha256:sourceHashes,harness_work_packets:['adapter/tool_drift','index/capsules','summary'].map(report_id=>({report_id,state:'PROPOSED_PENDING_QUALIFIED_REVIEW',authority:'NONE',can_execute:false,reason:'Historical detached body and checkpoint retrieval verified; current producer evidence, regulatory appraisal and human disposition not obtained.'})),scope:'ACTUAL_SIGNED_INDEX_TRANSITION_AND_EXISTING_HARNESS_CONTRACT_READBACK_NOT_LIVE_LEDGER_WRITE',production_authority:false};
writeFileSync('fluid-result.json',JSON.stringify(r,null,2)+'\n',{flag:'wx'});console.log(JSON.stringify(r,null,2))
