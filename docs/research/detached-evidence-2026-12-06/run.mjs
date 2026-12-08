import assert from 'node:assert/strict';
import {readFileSync,writeFileSync,mkdirSync,existsSync} from 'node:fs';
import {join} from 'node:path';
import {gunzipSync} from 'node:zlib';
import {createServer} from 'node:http';
import {performance} from 'node:perf_hooks';
import {trust,sidecar,originalBody,tree,pack,inspect,verifyBody,receive,hex,INDEX_PIN,FIXED,MAX_BODY} from './detached.mjs';
const read=n=>readFileSync(n),json=n=>JSON.parse(read(n)),cp=trust(read('index.json'),read('index.signed.json'));
assert(cp.n===10629&&cp.batches.length===12);
mkdirSync('objects',{mode:0o700});mkdirSync('envelopes',{mode:0o700});
const start=performance.now(),rows=[],allids=[],catalog=[],oversized=[];
let count=0,valid=0,bodyMutations=0,countMutations=0,positionMutations=0,bodyTotal=0,descTotal=0,toolTotal=0,toolDesc=0,fit=0,fitCombined=0,above=0,allGzip=0;
const refuse=(fn)=>{let e=false;try{fn()}catch{e=true}assert(e)};
for(const [j,b] of cp.batches.entries()){
 const slug=b.adapter+(cp.batches.filter(z=>z.adapter===b.adapter).length>1?'-'+b.merkle_root.slice(0,12):''),d=join('inputs',slug);
 const rawRec=read(join(d,'record.json')),r=JSON.parse(rawRec),p=sidecar(rawRec,read(join(d,'record.signed.json')));
 assert.equal(hex(rawRec),b.record_sha256);
 for(const k of ['adapter','kind','n_capsules','merkle_root','states'])assert.deepEqual(p[k],b[k]);
 const gz=read(join(d,'capsules.jsonl.gz'));assert.equal(hex(gz),b.capsules_sha256);assert.equal(p.capsules_sha256,b.capsules_sha256);assert.equal(r.capsules_file.sha256,b.capsules_sha256);
 allGzip+=gz.length;
 const stream=gunzipSync(gz,{maxOutputLength:64*1024*1024});const decoded=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(stream);assert(decoded.endsWith('\n'));const lines=decoded.slice(0,-1).split('\n');
 const ids=json(join(d,'leaves.json')).leaves,t=tree(ids);assert.equal(t.root,b.merkle_root);assert.equal(lines.length,ids.length);assert.equal(ids.length,b.n_capsules);
 let stats={batch:slug,count:ids.length,body_bytes:0,envelope_bytes:0,max_body:0,max_envelope:0,body_over_3000:0,body_plus_envelope_under_3000:0};
 for(let i=0;i<ids.length;i++){
  const id=ids[i],body=Buffer.from(lines[i]),o=originalBody(body,id);assert.equal(o.capsule_id,id);
  const env=pack(cp,j,i,ids.length,id,body,t.proof(i));const meta=inspect(env,cp,id);
  assert.equal(verifyBody(meta,body).body_state,'ORIGINAL_BODY_VERIFIED');valid++;
  const obj=join('objects',meta.digest+'.json');writeFileSync(obj,body,{flag:'wx',mode:0o600});
  const path=join('envelopes',id+'.mcd');writeFileSync(path,env,{flag:'wx',mode:0o600});
  const changed=Buffer.from(body);changed[changed.length-1]^=1;refuse(()=>verifyBody(meta,changed));bodyMutations++;
  const wrong=Buffer.from(env);wrong.writeUInt32BE(ids.length+1,42);refuse(()=>inspect(wrong,cp,id));countMutations++;
  if(ids.length>1){const wrongPos=Buffer.from(env);wrongPos.writeUInt32BE((i+1)%ids.length,38);refuse(()=>inspect(wrongPos,cp,id));positionMutations++}
  const item={id,digest:meta.digest,length:meta.length,bytes:env.length,batch:slug,position:i};catalog.push(item);
  if(body.length>3000){oversized.push(item);above++;stats.body_over_3000++}
  count++;allids.push(id);bodyTotal+=body.length;descTotal+=env.length;fit+=env.length<=3000;fitCombined+=body.length+env.length<=3000;
  stats.body_bytes+=body.length;stats.envelope_bytes+=env.length;stats.max_body=Math.max(stats.max_body,body.length);stats.max_envelope=Math.max(stats.max_envelope,env.length);stats.body_plus_envelope_under_3000+=body.length+env.length<=3000;
  if(slug==='tool_drift'){toolTotal+=body.length;toolDesc+=env.length}
 }
 rows.push(stats);
}
assert.equal(count,10629);assert.equal(new Set(allids).size,count);assert.equal(tree(allids.slice().sort()).root,cp.root);
assert.equal(above,772);assert.equal(rows.find(x=>x.batch==='tool_drift').body_over_3000,496);
const byHash=new Map(catalog.map(x=>[x.digest,x])),fsResolver=(digest,length)=>{const item=byHash.get(digest);if(!item||item.length!==length)return null;return read(join('objects',digest+'.json'))};
let restored=0;
for(const x of catalog){const y=await receive(read(join('envelopes',x.id+'.mcd')),cp,x.id,fsResolver);assert.equal(y.body_state,'ORIGINAL_BODY_VERIFIED');restored++}
const x=oversized[0],b=read(join('envelopes',x.id+'.mcd')),meta=inspect(b,cp,x.id),raw=fsResolver(x.digest,x.length);
const controls={};
async function control(label,env,resolver,expected){const r=await receive(env,cp,x.id,resolver);assert.equal(r.body_state??r.state,expected,label);assert.equal(r.production_authority,false);controls[label]=expected}
await control('missing_body',b,()=>null,'UNAVAILABLE');
await control('failed_resolver',b,()=>{throw Error('offline')},'UNAVAILABLE');
await control('trailing_descriptor_byte',Buffer.concat([b,Buffer.from([0])]),fsResolver,'REJECTED');
let bad=Buffer.from(b);bad[4]^=1;await control('wrong_checkpoint',bad,fsResolver,'REJECTED');
bad=Buffer.from(b);bad[0]^=1;await control('unknown_version',bad,fsResolver,'REJECTED');
bad=Buffer.from(b);bad.writeUInt32BE(MAX_BODY+1,110);await control('overlimit_body',bad,fsResolver,'REJECTED');
bad=Buffer.from(b);bad[78]^=1;await control('wrong_retrieval_digest',bad,()=>raw,'REJECTED');
const changed=Buffer.from(raw);changed[changed.length-1]^=1;bad=Buffer.from(b);Buffer.from(hex(changed),'hex').copy(bad,78);await control('attacker_rehashes_modified_body',bad,()=>changed,'REJECTED');
const extra=Buffer.from(raw.toString().replace('{','{"capsule_id":"'+x.id+'",'));bad=Buffer.from(b);Buffer.from(hex(extra),'hex').copy(bad,78);bad.writeUInt32BE(extra.length,110);await control('duplicate_key_with_matching_transport_hash',bad,()=>extra,'REJECTED');
const bom=Buffer.concat([Buffer.from([0xef,0xbb,0xbf]),raw]);bad=Buffer.from(b);Buffer.from(hex(bom),'hex').copy(bad,78);bad.writeUInt32BE(bom.length,110);await control('bom_with_matching_transport_hash',bad,()=>bom,'REJECTED');
const altered=JSON.parse(raw);altered.subject_id='mutated-lab-fixture';const {canonical}=await import('./detached.mjs');const alteredRaw=Buffer.from(canonical(altered));bad=Buffer.from(b);Buffer.from(hex(alteredRaw),'hex').copy(bad,78);bad.writeUInt32BE(alteredRaw.length,110);await control('canonical_body_with_changed_claim_and_rehashed_transport',bad,()=>alteredRaw,'REJECTED');
// Actual loopback read-only delivery with fixed content-addressed keys; no external
// server, arbitrary URL resolver, payment, authorization or change to existing services.
const server=createServer((req,res)=>{
 const match=/^\/objects\/([a-f0-9]{64})$/.exec(req.url??'');
 if(req.method!=='GET'){res.writeHead(405).end();return}
 if(!match||!byHash.has(match[1])){res.writeHead(404).end();return}
 const item=byHash.get(match[1]),bytes=fsResolver(item.digest,item.length);
 res.writeHead(200,{'Content-Type':'application/json','Content-Length':bytes.length,'Cache-Control':'no-store'});res.end(bytes);
});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
const base='http://127.0.0.1:'+server.address().port;
let httpVerified=0,httpBytes=0;
try{
 for(let i=0;i<oversized.length;i+=8)await Promise.all(oversized.slice(i,i+8).map(async x=>{
  const y=await receive(read(join('envelopes',x.id+'.mcd')),cp,x.id,async (digest,len)=>{
   const r=await fetch(base+'/objects/'+digest,{redirect:'error',signal:AbortSignal.timeout(3000)});assert.equal(r.status,200);assert.equal(Number(r.headers.get('content-length')),len);const bytes=Buffer.from(await r.arrayBuffer());httpBytes+=bytes.length;return bytes});
  assert.equal(y.body_state,'ORIGINAL_BODY_VERIFIED');httpVerified++;
 }));
 assert.equal((await fetch(base+'/objects/'+x.digest,{method:'POST'})).status,405);
 assert.equal((await fetch(base+'/objects/'+x.digest+'?q=x')).status,404);
 controls.http_write='REJECTED';controls.http_query='REJECTED';
}finally{await new Promise(resolve=>server.close(resolve))}
const sorted=catalog.map(x=>x.bytes).sort((a,b)=>a-b);
const checkpointBytes=read('index.json').length+read('index.signed.json').length;
const result={schema:'csoai.detached-evidence-study/0.1',source_revision:'a1e41afcf39abed35cc53ecfee18994fb4fcd709',index_sha256:INDEX_PIN,root:cp.root,capsules:count,source_batch_signatures:12,original_ids_and_bytes_verified:valid,body_byte_mutations_rejected:bodyMutations,wrong_counts_rejected:countMutations,wrong_positions_rejected:positionMutations,offline_cas_retrievals_verified:restored,oversized_loopback_http_retrievals_verified:httpVerified,oversized_http_bytes:httpBytes,original_body_bytes:bodyTotal,existing_compressed_stream_bytes:allGzip,detached_envelope_total_bytes:descTotal,detached_envelope_min:sorted[0],detached_envelope_median:sorted[Math.floor(count/2)],detached_envelope_max:sorted.at(-1),envelopes_within_3000:fit,body_plus_envelope_within_3000:fitCombined,original_bodies_over_3000:above,tool_drift_original_bytes:toolTotal,tool_drift_envelope_bytes:toolDesc,shared_checkpoint_bytes:checkpointBytes,checkpoint_overhead_per_capsule:checkpointBytes/count,controls,rows,scope:'HISTORICAL_SIGNED_INDEX_MEMBERSHIP_AND_EXACT_BODY_RETRIEVAL_NOT_FRESHNESS_OR_EXTERNAL_ACCEPTANCE',production_authority:false};
writeFileSync('catalog.json',JSON.stringify(catalog)+'\n',{flag:'wx'});writeFileSync('result.json',JSON.stringify(result,null,2)+'\n',{flag:'wx'});
console.log(JSON.stringify({...result,rows:rows.filter(x=>x.batch==='tool_drift'),elapsed_ms:Math.round(performance.now()-start)},null,2));
