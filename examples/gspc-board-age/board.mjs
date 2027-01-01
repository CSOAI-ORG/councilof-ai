import {writeFileSync,readFileSync} from 'node:fs';
import assert from 'node:assert/strict';

function summary(raw) {
  const frames = raw.trim().startsWith('{') ? [raw] :
    raw.split(/\r?\n/).filter(line=>line.startsWith('data:')).map(line=>line.slice(5));
  if(frames.length!==1) throw Error('Expected one JSON or single-line SSE result');
  const msg=JSON.parse(frames[0]);
  const b=msg.result?.structuredContent;
  if(msg.jsonrpc!=='2.0'||msg.id!==1||'error' in msg||msg.result?.isError!==false||
     b?.state!=='LIVE'||b.kind!=='live-board-totals'||b.reachable!==true||
     b.source!=='https://councilof.ai/api/gspc'||b.not_a_certification!==true)
    throw Error('Unexpected board response');
  function count(value) {
    if(!Number.isSafeInteger(value)||value<0) throw Error('Invalid count');
    return value;
  }
  function get(name) {
    const matches=b.counts.filter(x=>x.name===name);
    if(matches.length!==1) throw Error('Missing or duplicate count');
    return count(matches[0].value);
  }
  const slots=get('axis_slots'), measured=get('measured'), missing=get('unmeasured');
  const s=b.separation, a=b.measurement_age, ages=a.axes_by_age_days;
  const compared=count(s.comparison_axes), leaders=count(s.separated_leads);
  const old=count(ages['91+']), undated=count(a.no_evidence_date);
  if(slots!==measured+missing||compared>slots||compared!==leaders+count(s.ties)+count(s.untested)||
     measured!==count(ages['0-30'])+count(ages['31-90'])+old+undated||
     !Number.isFinite(Date.parse(b.as_of.fetched_at))) throw Error('Inconsistent summary');
  return {source:b.source,fetched:b.as_of.fetched_at,slots,measured,missing,compared,
    leaders,ties:s.ties,untested:s.untested,over90days:old,undated,
    review:old+undated+missing>0?'Review coverage and dates':'Review underlying evidence',
    scope:'Read-only counts. No signature check, model ranking or certification.'};
}

const url='https://councilof.ai/mcp/free';
const headers={'Content-Type':'application/json',Accept:'application/json, text/event-stream'};
const body=JSON.stringify({jsonrpc:'2.0',id:1,method:'tools/call',params:{name:'board_totals',arguments:{}}});
const code=summary.toString();
const nodes=[
  ['Start','manualTrigger',1,{}],
  ['Read GSPC','httpRequest',4.2,{method:'POST',url,sendHeaders:true,
    headerParameters:{parameters:[{name:'Accept',value:headers.Accept}]},sendBody:true,
    contentType:'raw',rawContentType:'application/json',body,
    options:{timeout:15000,response:{response:{responseFormat:'text',outputPropertyName:'data'}}}}],
  ['Check counts','code',2,{jsCode:code+'\nreturn [{json:summary($input.first().json.data)}];'}]
].map(([name,type,typeVersion,parameters],i)=>({name,type:'n8n-nodes-base.'+type,typeVersion,
  parameters,position:[240*i,0],id:'ea21ddc3-f057-43c9-9c17-6291c4f6cbf'+i}));
const workflow={name:'Council of AI | Read GSPC measurement age',active:false,nodes,
  connections:Object.fromEntries(nodes.slice(0,-1).map((n,i)=>[n.name,{main:[[{node:nodes[i+1].name,type:'main',index:0}]]}])),
  settings:{executionOrder:'v1'}};
const collection={info:{name:'Council of AI | GSPC measurement age',
  schema:'https://schema.getpostman.com/json/collection/v2.1.0/collection.json'},
  item:[{name:'Read board totals',request:{method:'POST',url,
    header:Object.entries(headers).map(([key,value])=>({key,value})),body:{mode:'raw',raw:body}},
    event:[{listen:'test',script:{type:'text/javascript',exec:[...code.split('\n'),
      "pm.test('Board fields reconcile', function () {",
      "  pm.response.to.have.status(200);",
      "  console.log(summary(pm.response.text()));",
      "});"]}}]}]};
const files={'GSPC.n8n.json':workflow,'GSPC.postman_collection.json':collection};
const mode=process.argv[2];
if(mode==='build'||mode==='test'){
  for(const [name,value] of Object.entries(files)){
    const data=JSON.stringify(value,null,2)+'\n';
    if(mode==='build') writeFileSync(name,data);
    else assert.equal(readFileSync(name,'utf8'),data);
  }
}
if(mode==='live'||mode==='test'){
  let raw;
  if(mode==='live'){
    const response=await fetch(url,{method:'POST',headers,body,redirect:'error',signal:AbortSignal.timeout(15000)});
    assert.equal(response.status,200);
    raw=await response.text();
  } else raw=readFileSync(process.argv[3]||'fixture.json','utf8');
  const report=summary(raw);
  const runN8n=new Function('$input',nodes[2].parameters.jsCode);
  const runPM=new Function('pm',collection.item[0].event[0].script.exec.join('\n'));
  function check(input){
    assert.deepEqual(runN8n({first:()=>({json:{data:input}})})[0].json,report);
    runPM({test:(_,fn)=>fn(),response:{to:{have:{status:n=>assert.equal(n,200)}},text:()=>input}});
  }
  check(raw);
  if(mode==='test'){
    check('event: message\ndata: '+JSON.stringify(JSON.parse(raw))+'\n\n');
    for(const mutate of [(m,b)=>m.id=2,(m,b)=>m.error={},(m,b)=>m.result.isError=true,
      (m,b)=>b.counts.push(b.counts[0]),(m,b)=>b.counts[1].value++,
      (m,b)=>b.separation.ties++,(m,b)=>b.measurement_age.axes_by_age_days['91+']=-1,
      (m,b)=>b.not_a_certification=false,(m,b)=>b.as_of.fetched_at='invalid']){
      const m=JSON.parse(raw); mutate(m,m.result.structuredContent);
      assert.throws(()=>summary(JSON.stringify(m)));
    }
    assert.throws(()=>summary('data: {}\ndata: {}'));
    console.log('Two formats and ten rejection checks passed');
  }
  console.log(JSON.stringify(report));
} else if(mode!=='build') throw Error('Use build, test or live');

