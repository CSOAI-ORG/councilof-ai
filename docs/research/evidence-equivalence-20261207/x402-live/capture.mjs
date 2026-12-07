import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {createHash} from 'node:crypto';
const hash=b=>createHash('sha256').update(b).digest('hex');
const catalogRaw=await readFile('catalog.json'),catalog=JSON.parse(catalogRaw);
const population=['https://councilof.ai/api/evidence-bundle?obligation=article-50&bundle=1','https://councilof.ai/api/signed-data-feed?feed=1','https://councilof.ai/api/proof?bundle=1'];
for(const url of population)if(!catalog.resources.some(x=>x.url===url&&x.method==='GET'&&x.paid_for==='assembly'))throw Error('resource no longer listed');
const captures=[],meta=[];await mkdir('raw',{recursive:true});
for(const [i,url] of population.entries()){
 const started=new Date().toISOString();
 let capture;
 try{
 const r=await fetch(url,{method:'GET',redirect:'manual',headers:{Accept:'application/json','User-Agent':'CSOAI-research-readback/0.1'},signal:AbortSignal.timeout(15000)});
 const header=r.headers.get('payment-required');let body=null,observed=false,body_hash=null,raw_size=null;
 const reader=r.body?.getReader();
 if(reader){let parts=[],total=0;try{while(true){const z=await reader.read();if(z.done){const bytes=Buffer.concat(parts);body_hash=hash(bytes);raw_size=bytes.length;await writeFile('raw/response-'+i+'.body',bytes);body=new TextDecoder('utf-8',{fatal:true}).decode(bytes);observed=true;break;}total+=z.value.length;if(total>262144)break;parts.push(Buffer.from(z.value));}}catch(e){observed=false;body=null}finally{await reader.cancel().catch(()=>{})}}
 else observed=true;
 capture={url,outcome:'response',status:r.status,header:{observed:true,value:header},body:{observed,value:body}};
 meta.push({url,started,finished:new Date().toISOString(),status:r.status,body_sha256:body_hash,body_bytes:raw_size,payment_required_sha256:header===null?null:hash(header)});
 }catch(e){capture={url,outcome:'no_response',status:null,header:{observed:false,value:null},body:{observed:false,value:null},error:e.name};meta.push({url,started,finished:new Date().toISOString(),error:e.name})}
 captures.push(capture);
}
const dataset={fixture_kind:'observed_public_http',method:{id:'x402-http-envelope/draft-2',request_method:'GET',timeout_ms:15000,redirects:'manual',retries:0,payment_expected:true},population,captures};
await writeFile('live-captures.json',JSON.stringify(dataset,null,2)+'\n');
await writeFile('capture-meta.json',JSON.stringify({catalog_sha256:hash(catalogRaw),population_size:population.length,metadata:meta,payments_initiated:0,scope:'Unauthenticated one-time GET only; no purchase, payment, issuance, settlement or fulfillment.'},null,2)+'\n');
console.log(meta);
