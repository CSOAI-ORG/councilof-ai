import fixture from './fixture.mjs';
import {authenticate,transition,receive,readBounded,appraisal,PRIOR,HEAD} from './receiver.mjs';
const b64=s=>Uint8Array.from(atob(s),x=>x.charCodeAt(0));
const hex=s=>Uint8Array.from(s.match(/../g),x=>parseInt(x,16));
export async function check(){
 const p=await authenticate(b64(fixture['prior-index.json']),b64(fixture['prior-index.signed.json']));
 const h=await authenticate(b64(fixture['index.json']),b64(fixture['index.signed.json']));
 transition(p,h);let full=0,blocked=0,wrongResolver=0;
 for(const x of fixture.samples){
  const e=hex(x.envelope_hex),body=b64(x.body_b64);
  const r=await receive(e,h,x.id,async(d,n)=>{if(d!==x.digest||n!==x.length)throw Error('CATALOG');return readBounded(new Response(body,{headers:{'Content-Length':String(n)}}),n)});
  if(r.body_state!=='ORIGINAL_BODY_VERIFIED')throw Error('BODY');full++;
  const old=e.slice();old.set(hex(PRIOR),4);
  const denied=await receive(old,h,x.id,()=>{wrongResolver++;return body});
  if(denied.state!=='REJECTED')throw Error('OLD');blocked++;
 }
 let rollback=false;try{transition(h,p)}catch{rollback=true}
 if(!rollback||wrongResolver)throw Error('POLICY');
 return {schema:'csoai.detached-worker-sample/0.1',checkpoint:HEAD,verified_samples:full,stale_proofs_rejected:blocked,stale_resolver_calls:wrongResolver,rollback_rejected:rollback,appraisal:appraisal(h,Date.parse('2026-12-09T00:00:00Z')),scope:'LOCAL_WORKER_RUNTIME_ACTUAL_ARCHIVED_SAMPLE_NOT_PUBLIC_DEPLOYMENT',production_authority:false};
}
export default {async fetch(req){
 const url=new URL(req.url);if(req.method!=='GET')return new Response('method',{status:405});
 if(url.pathname!=='/v1/research/detached-selftest'||url.search)return new Response('not found',{status:404});
 try{return Response.json(await check())}catch{return Response.json({state:'HOLD',production_authority:false},{status:503})}
}};
