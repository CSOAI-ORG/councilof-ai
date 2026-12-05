import fs from 'node:fs';
import crypto from 'node:crypto';
import {evaluateGspcRead} from './aura.mjs';
import {measurementBoard} from './folio.mjs';
const url='https://councilof.ai/api/gspc';
const bytes=fs.readFileSync('board.json');
const board=JSON.parse(bytes);

const response=b=>new Response(JSON.stringify(b),{status:200});
globalThis.fetch=async u=>{if(String(u)!==url)throw Error('unexpected URL');return response(board)};
const counts={folio:{},aura:{}};
const rows=[];
for(const r of board.axes){
 const {model}=await measurementBoard({axis:r.axis});

 const wire=fs.readFileSync('axis-'+r.axis+'.json','utf8');
 const payload=JSON.parse(wire);
 const {body}=await evaluateGspcRead({axis:r.axis,fetchImpl:async()=>response(payload)});
 const row=model.axes[0];
 const incoming=payload.axis || payload.axes?.find(v=>v.axis===r.axis);
 const received=body.data?.axis || body.data?.axes?.find(v=>v.axis===r.axis);
 function stats(name,actual,src,link){
  const c=counts[name];const add=k=>c[k]=(c[k]||0)+1;
  if(actual?.axis===src?.axis&&src)add('id');
  if(actual&&src&&actual.status===src.status)add('status');
  if(link)add('board_source');
  for(const k of ['dataset_url','limit']){
   if(src?.[k]){add(k+'_available');if(actual?.[k]===src[k])add(k+'_preserved')}
  }
 }
 stats('folio',row,r,model.source===url);
 stats('aura',received,incoming,body.source?.endpoint===url);
 rows.push({axis:r.axis,upstream:incoming?.axis,upstream_status:incoming?.status,aura_state:body.state,aura_axis:received?.axis??null,folio_axis:row?.axis,folio_status:row?.status,sha256:crypto.createHash('sha256').update(wire).digest('hex')});
}
fs.writeFileSync('rows.json',JSON.stringify(rows,null,2)+'\n');
console.log(JSON.stringify({board_sha256:crypto.createHash('sha256').update(bytes).digest('hex'),requested:rows.length,upstream_matching:rows.filter(v=>v.axis===v.upstream).length,aura_verified:rows.filter(v=>v.aura_state==='read_verified').length,counts},null,2));
