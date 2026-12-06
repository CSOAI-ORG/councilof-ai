import assert from 'node:assert/strict';
import {readFileSync,writeFileSync,mkdirSync,mkdtempSync,copyFileSync,rmSync} from 'node:fs';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {createServer} from 'node:http';
import {HEAD,PRIOR,authenticate,receive} from './receiver.mjs';
import {loadJournal,appendCheckpoint,loopbackResolver} from './host-policy.mjs';
const base=process.argv[2]||'../hardening',rd=n=>new Uint8Array(readFileSync(join(base,n)));
const old=rd('prior-index.json'),olds=rd('prior-index.signed.json'),head=rd('index.json'),heads=rd('index.signed.json');
const t=mkdtempSync(join(tmpdir(),'mcd1-journal-')),controls={};
async function reject(name,fn){await assert.rejects(async()=>fn());controls[name]='REJECTED'}
try{
 const a=await appendCheckpoint(t,old,olds,PRIOR);assert.equal(a.pin,PRIOR);
 const b=await appendCheckpoint(t,head,heads,PRIOR);assert.equal(b.pin,HEAD);
 assert.equal((await loadJournal(t,HEAD)).pin,HEAD);
 assert.equal((await appendCheckpoint(t,head,heads,HEAD)).pin,HEAD);
 await reject('restart_rollback',()=>appendCheckpoint(t,old,olds,HEAD));
 const q=join(t,'truncated');mkdirSync(q);copyFileSync(join(t,'checkpoint-40.json'),join(q,'checkpoint-40.json'));
 await reject('truncated_journal_with_external_floor',()=>loadJournal(q,HEAD));
 const z=join(t,'bad');mkdirSync(z);copyFileSync(join(t,'checkpoint-40.json'),join(z,'checkpoint-40.json'));writeFileSync(join(z,'checkpoint-41.json'),'{}');
 await reject('corrupt_journal',()=>loadJournal(z,HEAD));
 writeFileSync(join(t,'.writer.lock'),'busy',{flag:'wx'});await reject('concurrent_writer',()=>appendCheckpoint(t,head,heads,HEAD));
}finally{rmSync(t,{recursive:true,force:true})}
const cat=JSON.parse(readFileSync(join(base,'catalog.json'))),row=cat.reduce((a,b)=>a.length>b.length?a:b),body=rd('objects/'+row.digest+'.json'),env=rd('envelopes/'+row.id+'.mcd'),cp=await authenticate(head,heads);
let mode='ok',requests=0;
const server=createServer((req,res)=>{
 requests++;if(req.url!=='/objects/'+row.digest||req.method!=='GET'){res.writeHead(404).end();return}
 if(mode==='redirect'){res.writeHead(302,{Location:'/objects/'+row.digest}).end();return}
 if(mode==='missing'){res.writeHead(404).end();return}
 if(mode==='too-large'){res.writeHead(200);res.write(body);res.end(Buffer.from([0]));return}
 if(mode==='short'){res.writeHead(200);res.end(body.slice(0,-1));return}
 if(mode==='stall'){res.writeHead(200);res.write(body.slice(0,1));return}
 if(mode==='mutated'){const b=body.slice();b[0]^=1;res.writeHead(200,{'Content-Length':b.length});res.end(b);return}
 res.writeHead(200,{'Content-Length':body.length});res.end(body)
});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
try{
 const get=loopbackResolver(server.address().port,600);
 const r=await receive(env,cp,row.id,get);assert.equal(r.body_state,'ORIGINAL_BODY_VERIFIED');
 for(const m of ['redirect','missing','too-large','short','stall','mutated']){
  mode=m;const before=Date.now();const x=await receive(env,cp,row.id,get);
  assert.equal(x.body_state??x.state,m==='mutated'?'REJECTED':'UNAVAILABLE',m);
  if(m==='stall')assert(Date.now()-before<2500);
  controls['http_'+m]=x.body_state??x.state;
 }
 await reject('arbitrary_object_url',()=>get('https://example.invalid/',10));
 const bad=env.slice();bad[4]^=1;const before=requests;assert.equal((await receive(bad,cp,row.id,get)).state,'REJECTED');assert.equal(requests,before);controls.invalid_proof_no_http='REJECTED';
}finally{server.closeAllConnections();await new Promise(r=>server.close(r))}
console.log(JSON.stringify({schema:'csoai.detached-host-policy-study/0.1',checkpoint_restart:'RECOVERED_HEAD_41',actual_body_bytes:body.length,loopback_verified:true,controls,scope:'LOCAL_JOURNAL_WITH_EXTERNALLY_CONFIGURED_TRUSTED_FLOOR_AND_BOUNDED_LOOPBACK_TRANSPORT_NOT_DISTRIBUTED_NON_EQUIVOCATION',production_authority:false},null,2));
