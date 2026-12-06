/** Host-owned bounded local transport + recoverable checkpoint journal.
 * Lab only. No external target selection, no live service integration.
 */
import {readFileSync,writeFileSync,openSync,closeSync,fsyncSync,mkdirSync,readdirSync,linkSync,unlinkSync} from 'node:fs';
import {join} from 'node:path';
import {authenticate,transition,HEAD,PRIOR,readBounded} from './receiver.mjs';
const need=(v,s)=>{if(!v)throw Error(s)};
const bytes=s=>new Uint8Array(Buffer.from(s,'base64'));
export async function loadJournal(dir,externallyConfiguredFloor){
 need([HEAD,PRIOR].includes(externallyConfiguredFloor),'TRUSTED_FLOOR_REQUIRED');
 const names=readdirSync(dir).filter(n=>/^checkpoint-(40|41)\.json$/.test(n)).sort();
 need(names.length>0,'JOURNAL_EMPTY');let cp=null;
 for(const name of names){
  const x=JSON.parse(readFileSync(join(dir,name)));
  const next=await authenticate(bytes(x.index),bytes(x.signature));
  need(name==='checkpoint-'+next.sequence+'.json','JOURNAL_FILENAME');
  if(cp)transition(cp,next);else need(next.pin===PRIOR,'JOURNAL_GENESIS');
  cp=next;
 }
 // A truncated local journal cannot silently restore an older head if the relying
 // party configured a later trusted floor. External durable floor management is separate.
 need(externallyConfiguredFloor===PRIOR||cp.pin===HEAD,'JOURNAL_BELOW_TRUSTED_FLOOR');
 return cp;
}
export async function appendCheckpoint(dir,raw,sig,floor){
 const cp=await authenticate(raw,sig);
 const lock=join(dir,'.writer.lock');let fd=openSync(lock,'wx',0o600);
 try{
  const names=readdirSync(dir).filter(n=>/^checkpoint-(40|41)\.json$/.test(n));
  if(names.length){
   const prior=await loadJournal(dir,floor);
   transition(prior,cp);
   if(prior.pin===cp.pin)return cp;
  }else need(floor===PRIOR&&cp.pin===PRIOR,'JOURNAL_GENESIS');
  const stage=join(dir,'.stage-'+cp.sequence),out=join(dir,'checkpoint-'+cp.sequence+'.json');
  const f=openSync(stage,'wx',0o600);
  try{writeFileSync(f,JSON.stringify({index:Buffer.from(raw).toString('base64'),signature:Buffer.from(sig).toString('base64')})+'\n');fsyncSync(f)}finally{closeSync(f)}
  try{linkSync(stage,out);const d=openSync(dir,'r');try{fsyncSync(d)}finally{closeSync(d)}}finally{unlinkSync(stage)}
  return cp;
 }finally{closeSync(fd);unlinkSync(lock)}
}
// Deliberately only loopback for this experiment. The trusted host chooses the port.
// No per-envelope URL, credentials, redirects or automatic fallback.
export function loopbackResolver(port,timeoutMs=1500){
 need(Number.isInteger(port)&&port>1024&&port<=65535&&Number.isInteger(timeoutMs)&&timeoutMs>=50&&timeoutMs<=5000,'RESOLVER_CONFIG');
 const origin='http://127.0.0.1:'+port;
 return async(digest,n)=>{
  need(/^[0-9a-f]{64}$/.test(digest)&&Number.isInteger(n)&&n>0&&n<=1048576,'OBJECT_REF');
  const ac=new AbortController();const timer=setTimeout(()=>ac.abort(),timeoutMs);
  try{
   const response=await fetch(origin+'/objects/'+digest,{redirect:'error',credentials:'omit',signal:ac.signal,headers:{Accept:'application/json','Accept-Encoding':'identity'}});
   need(response.url===origin+'/objects/'+digest,'URL_BINDING');return await readBounded(response,n);
  }finally{clearTimeout(timer)}
 };
}
