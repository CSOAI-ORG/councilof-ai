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
const raw=' \nTEST exact artifact café 雪\n',digest=crypto.createHash('sha256').update(raw).digest('hex');
const opt=kv=>({kv,confirmedPaid:true,successfulOutput:true,resource:'https://example.test/research?case=1',transaction:'test-transaction',paymentResponse:'test-settlement-echo'});
const input=()=>new Response(raw,{status:200,headers:{'content-type':'text/plain','x-payment-response':'test-settlement-echo'}});
const allow=(expected,over={})=>({...expected,scope:'RELEASE_PAID_ARTIFACT_V1',decision:'ALLOW',observedAtMs:Date.now(),expiresAtMs:Date.now()+3000,revision:'test-epoch',...over});
let count=0;
async function hold(name,reader,modify={},res=input()){
 const kv=new KV(),opts={...opt(kv),...modify};const r=await gate(res,opts,reader);
 assert.equal(r.status,opts.confirmedPaid?503:402,name);
 assert.equal(kv.puts,0,name);assert.equal(kv.map.size,0,name);
 assert.equal(r.headers.get('x-payment-response'),opts.confirmedPaid?'test-settlement-echo':null,name);
 assert.equal((await r.json()).retryPayment,false,name);
 count++;console.log('PASS '+name)
}
await hold('reader missing',undefined);
await hold('payment unconfirmed',async e=>allow(e),{confirmedPaid:false});
await hold('unsuccessful output',async e=>allow(e),{successfulOutput:false});
await hold('authority unavailable',async()=>null);
await hold('authority denied',async e=>allow(e,{decision:'DENY'}));
await hold('authority held',async e=>allow(e,{decision:'HOLD'}));
await hold('wrong transaction',async e=>allow(e,{transaction:'other'}));
await hold('wrong resource',async e=>allow(e,{resource:'other'}));
await hold('wrong digest',async e=>allow(e,{responseSha256:'0'.repeat(64)}));
await hold('wrong scope',async e=>allow(e,{scope:'TEST_ONLY'}));
await hold('stale observation',async e=>allow(e,{observedAtMs:Date.now()-3000}));
await hold('expired',async e=>allow(e,{expiresAtMs:Date.now()-1}));
await hold('future observation',async e=>allow(e,{observedAtMs:Date.now()+2000}));
await hold('missing revision',async e=>allow(e,{revision:''}));
await hold('reader exception',async()=>{throw Error('offline')});
let aborted=false;
await hold('reader deadline abort',async(e,signal)=>new Promise(resolve=>signal.addEventListener('abort',()=>{aborted=true;resolve(null)})));
assert.equal(aborted,true);
const kv=new KV();const r=await gate(input(),opt(kv),async(e)=>{assert.equal(e.responseSha256,digest);return allow(e)});
assert.equal(r.status,200);assert.equal(await r.text(),raw);assert.equal(kv.puts,2);
assert.equal(r.headers.get('x-payment-response'),'test-settlement-echo');
assert.equal(r.headers.get('x-csoai-output-retention-state'),'RETAINED');
const row=JSON.parse(kv.map.get(delivery.namespace.deliveryTxKey('test-transaction')));
assert.equal(row.response_sha256,digest);assert.equal(row.response_bytes,Buffer.byteLength(raw));
console.log('PASS authorized prepared bytes retained by actual shared delivery helper');
console.log(JSON.stringify({scope:'isolated source-level candidate; synthetic authority decisions; actual delivery helper',negativeControls:count,positiveControls:1,providerOrSettlementCalls:0}));
