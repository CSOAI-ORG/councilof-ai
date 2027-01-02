import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import crypto from 'node:crypto';
import {stripTypeScriptTypes} from 'node:module';
const cx=vm.createContext({Response,Request,Headers,URL,URLSearchParams,DOMException,AbortController,TextEncoder,TextDecoder,Uint8Array,ArrayBuffer,crypto:crypto.webcrypto,fetch:async()=>{throw Error('network disabled')},console,setTimeout,clearTimeout,performance,btoa,atob});
async function mod(path,imports={}){
  const m=new vm.SourceTextModule(stripTypeScriptTypes(fs.readFileSync(path,'utf8'),{mode:'transform'}),{context:cx});
  await m.link(async spec=>{if(!(spec in imports))throw Error('unexpected import '+spec);return imports[spec]});
  await m.evaluate();return m;
}
const pure=await mod('shared/buyerPurchase.ts'),auth=await mod('functions/api/_authCrypto.ts'),budget=await mod('functions/api/_bookkeeping_budget.ts');
const buyer=await mod('functions/api/_buyer_purchase.ts',{'./_authCrypto':auth,'../../shared/buyerPurchase':pure,'./_bookkeeping_budget':budget});
const delivery=await mod('functions/api/_x402_delivery_record.ts',{'./_buyer_purchase':buyer});
const {recordAuthorityBoundPaidResponse:gate}=(await mod('functions/api/_x402_authority_gate.ts',{'./_x402_delivery_record':delivery})).namespace;
class KV{constructor(){this.map=new Map();this.puts=0}async get(k){return this.map.get(k)??null}async put(k,v){this.puts++;this.map.set(k,v)}}
import {createQuorumReader} from './reader.ts';
import {promisify} from 'node:util';
import {execFile} from 'node:child_process';
const order=process.argv[2]; assert.ok(['sale26','cancel26'].includes(order));
const bytes=fs.readFileSync('../report26.json'),source=fs.readFileSync(order+'.json'),b=JSON.parse(source);
const hash=x=>crypto.createHash('sha256').update(x).digest('hex');
assert.equal(b.responseSha256,hash(bytes));assert.equal(b.order,order);
assert.equal(b.resource,'https://example.invalid/experiment/'+order+'/'+hash(bytes));
const settled=JSON.parse(fs.readFileSync('../'+order+'.settlement'));
assert.equal(settled.success,true);assert.equal(settled.network,'eip155:84532');assert.equal(b.transaction,settled.transaction);
const pins=JSON.parse(fs.readFileSync('pins.json')).map((key,i)=>({key,node:'127.0.0.1:'+String(38910+i)}));
const observed=[];
const query=async(v,r,c,signal)=>{
 const i=pins.findIndex(x=>x.key===v.key);
 const {stdout}=await promisify(execFile)('python3',['relay.py',String(i),JSON.stringify(r),c],{signal,timeout:4500});
 const proof=JSON.parse(stdout);observed.push(proof);return proof;
};
const reader=createQuorumReader(pins,async()=>({...b,packet:hash(source),expiresAtMs:Date.now()+2000}),query);
const kv=new KV(),opts={kv,confirmedPaid:true,successfulOutput:true,resource:b.resource,transaction:b.transaction,paymentResponse:Buffer.from(JSON.stringify(settled)).toString('base64')};
const r=await gate(new Response(bytes,{headers:{'content-type':'application/json'}}),opts,reader);
console.log({status:r.status,proofs:observed.length,puts:kv.puts});
if(r.status!==200){console.log(await r.text());assert.equal(r.status,503);assert.equal(kv.puts,0);assert.equal(order,'cancel26');}
else{
 assert.equal(order,'sale26');assert.equal(hash(Buffer.from(await r.arrayBuffer())),hash(bytes));assert.equal(kv.puts,2);
 fs.writeFileSync('approved.json',JSON.stringify(observed),{flag:'wx'});
}
