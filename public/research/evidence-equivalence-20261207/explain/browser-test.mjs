import {createServer} from 'node:http';
import {readFile,mkdtemp,rm} from 'node:fs/promises';
import {join,resolve,extname,sep} from 'node:path';
import {tmpdir} from 'node:os';
import {spawn} from 'node:child_process';
import assert from 'node:assert/strict';
const root=resolve('preview');
const server=createServer(async(req,res)=>{try{let p=resolve(root,'.'+new URL(req.url,'http://localhost').pathname);if(p===root)p=join(root,'index.html');if(!p.startsWith(root+sep))throw Error('outside');const mime={'.mjs':'text/javascript','.html':'text/html','.json':'application/json','.md':'text/plain'}[extname(p)]||'application/octet-stream';const data=await readFile(p);res.writeHead(200,{'Content-Type':mime});res.end(data)}catch{res.writeHead(404);res.end('not found')}});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
const profile=await mkdtemp(join(tmpdir(),'csoai-explanation-browser-'));
try{
 const url='http://127.0.0.1:'+server.address().port+'/';
 const chrome='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
 const proc=spawn(chrome,['--headless','--disable-gpu','--no-first-run','--disable-background-networking','--user-data-dir='+profile,'--dump-dom','--virtual-time-budget=8000',url],{stdio:['ignore','pipe','pipe']});
 let html='',err='';proc.stdout.on('data',b=>html+=b);proc.stderr.on('data',b=>err+=b);
 const timer=setTimeout(()=>proc.kill(),25000);const rc=await new Promise((res,rej)=>{proc.on('exit',res);proc.on('error',rej)});clearTimeout(timer);
 assert.equal(rc,0,err.slice(-2000));assert(html.includes('data-state="LOCAL_PROJECTION_MATCH"'),html.slice(-1500));assert(html.includes('Model responses — 28'));assert(html.includes('No execution authority. No GSPC admission.'));console.log(JSON.stringify({browser:'Chrome headless, isolated profile',http:'loopback',default_subject:'model-replay',state:'LOCAL_PROJECTION_MATCH',no_production_deployment:true}));
}finally{server.close();await rm(profile,{recursive:true,force:true})}
