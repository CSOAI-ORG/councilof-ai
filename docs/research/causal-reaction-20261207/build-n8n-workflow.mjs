import {writeFile} from 'node:fs/promises';
import assert from 'node:assert/strict';
const body=JSON.stringify({jsonrpc:'2.0',id:1,method:'tools/call',params:{name:'board_totals',arguments:{detail:'summary'}}});
const code=`const value=$input.first().json;
const raw=value.data??value.body;
if(typeof raw!=='string')throw Error('Expected raw JSON or SSE text');
const line=raw.split(/\\r?\\n/).find(l=>l.startsWith('data: '));
const msg=JSON.parse(line?line.slice(6):raw);
if(msg.jsonrpc!=='2.0'||msg.id!==1||msg.error||!msg.result||msg.result.isError)throw Error('Invalid MCP response');
return [{json:{state:'RETRIEVAL_REPORTED',tool:'board_totals',response_bytes:Buffer.byteLength(raw),execute_authorized:false,human_identity_qualified:false,effect_independently_accepted:false,fresh_gspc_measurement:false,claim_boundary:'Read-only response; not verified authority, accepted effect or fresh measurement'}}];`;
const parse=new Function('$input',code);
const run=raw=>parse({first:()=>({json:{data:raw}})});
const fixture=JSON.stringify({jsonrpc:'2.0',id:1,result:{content:[]}});
assert.equal(run(fixture)[0].json.execute_authorized,false);
assert.equal(run('event: message\ndata: '+fixture+'\n\n')[0].json.state,'RETRIEVAL_REPORTED');
for(const bad of ['not json',JSON.stringify({jsonrpc:'2.0',id:1,error:{code:-1}}),JSON.stringify({jsonrpc:'2.0',id:2,result:{}}),JSON.stringify({jsonrpc:'2.0',id:1,result:{isError:true}})])assert.throws(()=>run(bad));
const live=await fetch('https://councilof.ai/mcp/free',{method:'POST',headers:{'Content-Type':'application/json',Accept:'application/json, text/event-stream'},body,signal:AbortSignal.timeout(15000)});
assert.equal(live.status,200);const observed=run(await live.text())[0].json;
const workflow={name:'Council read-only MCP evidence intake (candidate)',active:false,settings:{executionOrder:'v1'},nodes:[
{id:'manual-trigger',name:'Manual Trigger',type:'n8n-nodes-base.manualTrigger',typeVersion:1,position:[0,0],parameters:{}},
{id:'read-board',name:'Read Council board',type:'n8n-nodes-base.httpRequest',typeVersion:4.2,position:[260,0],parameters:{method:'POST',url:'https://councilof.ai/mcp/free',sendHeaders:true,headerParameters:{parameters:[{name:'Accept',value:'application/json, text/event-stream'}]},sendBody:true,contentType:'raw',rawContentType:'application/json',body,options:{response:{response:{responseFormat:'text',outputPropertyName:'data'}},timeout:20000}}},
{id:'validate-response',name:'Fail-closed readback',type:'n8n-nodes-base.code',typeVersion:2,position:[520,0],parameters:{jsCode:code}}
],connections:{'Manual Trigger':{main:[[{node:'Read Council board',type:'main',index:0}]]},'Read Council board':{main:[[{node:'Fail-closed readback',type:'main',index:0}]]}}};
await writeFile('n8n-readonly-workflow.json',JSON.stringify(workflow,null,2)+'\n');
await writeFile('n8n-parser-test.json',JSON.stringify({positive_fixtures:2,negative_fixtures:4,live_http_status:live.status,observed,n8n_runtime_executed:false,workflow_active:false},null,2)+'\n');
console.log('PASS: 2 positive, 4 negative, 1 live response; workflow inactive; native n8n not run');
