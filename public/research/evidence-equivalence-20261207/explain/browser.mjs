import {verify,explain,subjects,MAX_BYTES} from './explain.mjs';
const q=id=>document.getElementById(id),subject=q('subject'),status=q('explanation-status'),output=q('explanation-output'),digest=q('explanation-digest'),link=q('explanation-source'),button=q('read-explanation');
const allowed=['replay-audit.json','pdf-change-report.json','router-report.json','reaction-report.json'];
async function get(relative,cap){
 const url=new URL(relative,import.meta.url);
 const r=await fetch(url,{cache:'no-store',redirect:'error'});
 if(!r.ok)throw Error('Source unavailable');
 const reader=r.body.getReader();let total=0,parts=[];
 try{while(true){let x=await reader.read();if(x.done)break;total+=x.value.length;if(total>cap)throw Error('Source exceeds bound');parts.push(x.value)}}finally{await reader.cancel().catch(()=>{})}
 let b=new Uint8Array(total),off=0;for(const part of parts){b.set(part,off);off+=part.length}return b;
}
async function load(){
 const id=subject.value;
 button.disabled=true;subject.disabled=true;status.textContent='Checking pinned report and derived view…';output.textContent='';digest.textContent='';link.hidden=true;
 try{
  if(!subjects.includes(id))throw Error('Unknown subject');
  const v=await verify(id,async f=>{if(!allowed.includes(f))throw Error('Unknown report');return get('evidence/'+f,262144)},await get('cards/'+id+'.json',MAX_BYTES));
  status.textContent='Local projection match — not independent acceptance';
  status.dataset.state='LOCAL_PROJECTION_MATCH';
  output.textContent=explain(v.card);
  digest.textContent=v.bytes+' bytes · SHA-256 '+v.sha256;
  link.href='https://github.com/CSOAI-ORG/councilof-ai/blob/'+v.card.source.commit+'/'+v.card.source.path;link.hidden=false;
 }catch(e){status.textContent='HOLD — '+e.message;status.dataset.state='HOLD'}
 finally{button.disabled=false;subject.disabled=false}
}
button.addEventListener('click',load);subject.addEventListener('change',load);load();
