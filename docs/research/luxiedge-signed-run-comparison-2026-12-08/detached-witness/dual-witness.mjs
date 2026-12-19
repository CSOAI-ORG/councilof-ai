// Research-only detached witness appraisal of an existing W16 checkpoint.
// Uses standard Node crypto algorithms; not a new cipher, signing root, or execution authority.
import {createHash,generateKeyPairSync,createPublicKey,sign,verify} from 'node:crypto';
import {readFileSync,writeFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import {check} from './verify-witness.mjs';
const H=b=>createHash('sha256').update(b).digest('hex');
const bytes=x=>Buffer.from(JSON.stringify(x)+'\n','utf8');
const file=readFileSync('result.json');
const sourcePin='898e9d42eb21942d4994eb6be20fa02359dae040d1d13390b016a2db341333a2';
assert.equal(H(file),sourcePin);
assert.deepEqual(file,readFileSync('reproduced.json'));
const result=JSON.parse(file), cp=result.checkpoint;
assert.equal(cp.size,96);assert.equal(cp.authority,'NONE_RESEARCH_ONLY');
const algs=['ed25519','ml-dsa-65'];
const keys=Object.fromEntries(algs.map(a=>[a,generateKeyPairSync(a)]));
const publicDER=a=>keys[a].publicKey.export({format:'der',type:'spki'});
const policy=Object.freeze({profile:'csoai.research.detached-dual-witness/0.1',required_algs:algs,keys:Object.fromEntries(algs.map(a=>[a,H(publicDER(a))])),source_sha256:sourcePin,checkpoint_sha256:result.checkpoint_sha256,epoch:cp.epoch,size:cp.size});
const claim={profile:policy.profile,scope:'W16 archived list reconstruction only',source_sha256:sourcePin,checkpoint_sha256:result.checkpoint_sha256,epoch:cp.epoch,size:cp.size,roots:{combined:cp.combined_root,observation:cp.lanes.observation,appraisal:cp.lanes.appraisal,admission:cp.lanes.admission},status:'FIRST_PARTY_RESEARCH',authority:'NONE',execution_occurrences:'NOT_ESTABLISHED',required_algs:algs,key_pins:policy.keys};
const msg=bytes(claim);
const detached=Object.fromEntries(algs.map(a=>[a,{algorithm:a,public_key_der_base64:publicDER(a).toString('base64'),signature_base64:sign(null,msg,keys[a].privateKey).toString('base64')}]));
const proofBytes=bytes(detached);
const manifest={profile:policy.profile,claim,claim_sha256:H(msg),detached_sha256:H(proofBytes),required_algs:algs};
const manifestBytes=bytes(manifest);
const expectedManifestPin=H(manifestBytes);
assert(check(manifestBytes,proofBytes,file,policy));
const tests=[];
function reject(name,fn){try{fn();assert.fail('accepted '+name)}catch(e){if(e.code==='ERR_ASSERTION')throw e;tests.push({name,rejected:true,reason:e.message})}}
const clone=x=>JSON.parse(JSON.stringify(x));
function mutateManifest(fn){let m=clone(manifest);fn(m);m.claim_sha256=H(bytes(m.claim));return bytes(m)}
function mutateProof(fn){let p=clone(detached);fn(p);let b=bytes(p),m=clone(manifest);m.detached_sha256=H(b);return [bytes(m),b]}
reject('source_byte_mutation',()=>check(manifestBytes,proofBytes,Buffer.concat([file,Buffer.from(' ')]),policy));
reject('wrong_root',()=>check(mutateManifest(m=>m.claim.roots.observation='0'.repeat(64)),proofBytes,file,policy));
reject('older_epoch',()=>check(mutateManifest(m=>m.claim.epoch--),proofBytes,file,policy));
reject('different_size',()=>check(mutateManifest(m=>m.claim.size--),proofBytes,file,policy));
reject('escalated_authority',()=>check(mutateManifest(m=>m.claim.authority='APPROVED'),proofBytes,file,policy));
reject('false_execution_occurrences',()=>check(mutateManifest(m=>m.claim.execution_occurrences='96'),proofBytes,file,policy));
reject('strip_PQ',()=>check(...mutateProof(p=>delete p['ml-dsa-65']),file,policy));
reject('strip_classical',()=>check(...mutateProof(p=>delete p.ed25519),file,policy));
reject('downgrade_policy',()=>check(mutateManifest(m=>{m.required_algs=['ed25519'];m.claim.required_algs=['ed25519']}),proofBytes,file,policy));
reject('wrong_PQ_key',()=>check(...mutateProof(p=>p['ml-dsa-65'].public_key_der_base64=generateKeyPairSync('ml-dsa-65').publicKey.export({format:'der',type:'spki'}).toString('base64')),file,policy));
reject('changed_ed_signature',()=>check(...mutateProof(p=>{let b=Buffer.from(p.ed25519.signature_base64,'base64');b[0]^=1;p.ed25519.signature_base64=b.toString('base64')}),file,policy));
reject('changed_pq_signature',()=>check(...mutateProof(p=>{let b=Buffer.from(p['ml-dsa-65'].signature_base64,'base64');b[0]^=1;p['ml-dsa-65'].signature_base64=b.toString('base64')}),file,policy));
reject('changed_algorithm',()=>check(...mutateProof(p=>p['ml-dsa-65'].algorithm='ed25519'),file,policy));
let lat={};for(const a of algs){const sig=Buffer.from(detached[a].signature_base64,'base64');const start=performance.now();for(let i=0;i<100;i++)assert(verify(null,msg,keys[a].publicKey,sig));lat[a]={n:100,mean_verify_ms:(performance.now()-start)/100,signature_bytes:sig.length,spki_bytes:publicDER(a).length}}
assert(manifestBytes.length<=3072);
writeFileSync('manifest.json',manifestBytes);writeFileSync('detached.json',proofBytes);writeFileSync('test-policy.json',bytes(policy));
// Private keys are ephemeral process memory only, never exported; this is not separated custody.
const out={source_revision:'fbb6ef1615679c9afbc7964c130e8f7c6509c86b',source_sha256:sourcePin,original_replay:result.controls,archive_entries:96,distinct_envelopes:64,position_bound_leaves:96,manifest_bytes:manifestBytes.length,manifest_sha256:expectedManifestPin,detached_bytes:proofBytes.length,inline_total_bytes:manifestBytes.length+proofBytes.length,signature_algorithms:lat,verified:true,negative_controls:tests,trust_boundary:'Both disposable keys generated by same process; no independent custody, BFT, production signer, proof of fresh execution or new cryptographic primitive. Timing is a local microbenchmark, not independent verification.'};
writeFileSync('dual-witness-result.json',bytes(out));console.log(JSON.stringify(out,null,2));
