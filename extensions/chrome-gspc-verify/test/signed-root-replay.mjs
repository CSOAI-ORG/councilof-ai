import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {checkInclusion,merkleRootFromProof} from '../lib/gspcVerify.mjs';
import {verifyPublicRoot} from '../lib/publicRootVerify.mjs';
const root=JSON.parse(readFileSync(new URL('./replay/live-root.json',import.meta.url))),L=root.card_sha256;
const H=(a,b)=>createHash('sha256').update(Buffer.from(a+b,'hex')).digest('hex');
const levels=[L];while(levels.at(-1).length>1){const r=levels.at(-1),n=[];for(let i=0;i<r.length;i+=2)n.push(H(r[i],r[i+1]??r[i]));levels.push(n)}
assert.equal(levels.at(-1)[0],root.merkle_root);
assert.equal((await verifyPublicRoot(root)).state,'VALID');
const proofFor=i=>{let pos=i;const p=[];for(const row of levels.slice(0,-1)){p.push(row[pos^1]??row[pos]);pos=Math.floor(pos/2)}return {schema:'csoai.public-root-proof/0.1',kind:'inclusion',index:i,sha256:L[i],card_count:L.length,as_of:root.as_of,merkle_root:root.merkle_root,proof:p}};
const read=(p,r=root,status=200,id=p.sha256)=>checkInclusion(id,async u=>u.endsWith('/root.json')?{status:200,body:r}:{status,body:p});
let valid=0,wrongIndex=0,wrongSize=0;
for(let start=0;start<L.length;start+=16){
 await Promise.all(L.slice(start,start+16).map(async(_,j)=>{
  const i=start+j,p=proofFor(i);
  assert.equal((await read(p)).state,'VALID');valid++;
  assert.equal((await read({...p,index:(i+1)%L.length})).state,'INVALID');wrongIndex++;
  assert.equal((await read({...p,card_count:L.length+4})).state,'INVALID');wrongSize++;
 }));
}
const p=proofFor(451),checks=[];
async function control(label,expected,fn){assert.equal((await fn()).state,expected,label);checks.push({label,expected})}
await control('wrong root snapshot','UNCHECKABLE',()=>read({...p,merkle_root:'0'.repeat(64)}));
await control('changed signed count','INVALID',()=>read(p,{...root,card_count:root.card_count+1}));
await control('unsigned root','UNCHECKABLE',()=>read(p,{...root,sig_ed25519:null}));
await control('malformed signature','INVALID',()=>read(p,{...root,sig_ed25519:'00'}));
await control('unknown key','UNCHECKABLE',()=>read(p,{...root,did_intended:'did:example:unknown#1'}));
await control('truncated path','INVALID',()=>read({...p,proof:p.proof.slice(0,-1)}));
await control('extra path','INVALID',()=>read({...p,proof:[...p.proof,'0'.repeat(64)]}));
await control('malformed hash','INVALID',()=>read({...p,proof:['bad',...p.proof.slice(1)]}));
await control('wrong leaf identity','INVALID',()=>read({...p,sha256:L[0]},root,200,L[451]));
await control('odd-tail wrong sibling','INVALID',()=>{const q=structuredClone(p);let n=L.length,j=p.index;for(let k=0;n>1;k++,j=Math.floor(j/2),n=Math.ceil(n/2)){if(j%2===0&&j+1===n){q.proof[k]='0'.repeat(64);return read(q)}}throw Error('no tail')});
await control('proof missing but leaf present','UNCHECKABLE',()=>read({error:'not_found'},root,404,L[0]));
await control('authenticated absence','INVALID',()=>read({error:'not_found'},root,404,'0'.repeat(64)));
await control('absence with unsigned root','UNCHECKABLE',()=>read({error:'not_found'},{...root,sig_ed25519:null},404,'0'.repeat(64)));
await control('duplicated tail','UNCHECKABLE',()=>read(p,{...root,card_sha256:[...L,...L.slice(-4)]}));
await control('unknown root HTTP','UNCHECKABLE',()=>checkInclusion(L[0],async u=>u.endsWith('/root.json')?{status:503,body:null}:{status:200,body:proofFor(0)}));
await control('fabricated one-leaf proof','UNCHECKABLE',()=>read({...p,sha256:L[451],index:0,card_count:1,merkle_root:L[451],proof:[]}));
let live=0;
for(let i=0;i<3;i++){const q=JSON.parse(readFileSync(new URL('./replay/live-proof-'+i+'.json',import.meta.url)));assert.equal((await read(q)).state,'VALID');live++}
const report={schema:'csoai.extension-signed-root-replay/0.1',source_revision:'1c7119a2f339863c32639b90aa8aaca54213270a',observed_at:new Date().toISOString(),root_as_of:root.as_of,root_sha256:createHash('sha256').update(readFileSync(new URL('./replay/live-root.json',import.meta.url))).digest('hex'),signed_card_count:L.length,valid_generated_proofs:valid,wrong_position_rejected:wrongIndex,wrong_count_rejected:wrongSize,additional_controls:checks,actual_api_receipts_replayed:live,scope:'SIGNED_PUBLIC_CARD_ROOT_NOT_CAPSULE_RFC9162_OR_LIVE_EXTENSION_RELEASE',production_authority:false};
console.log(JSON.stringify(report,null,2));
