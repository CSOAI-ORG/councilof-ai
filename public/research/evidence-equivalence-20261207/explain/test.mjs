import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {spawnSync} from 'node:child_process';
import {subjects,verify,derive,MAX_BYTES} from './explain.mjs';
const read=f=>readFile(new URL('./evidence/'+f,import.meta.url));
const card=id=>readFile(new URL('./cards/'+id+'.json',import.meta.url));
let passed=0;const test=async(name,fn)=>{await fn();passed++;console.log('PASS',name)};
for(const id of subjects){
 await test('real observed source and view '+id,async()=>{const v=await verify(id,read,await card(id));assert(v.local_match&&v.bytes<=MAX_BYTES);assert.equal(v.card.authority,'NONE');assert.equal(v.card.admission,'NOT_ADMITTED')});
 await test('changed evidence rejected '+id,async()=>{await assert.rejects(derive(id,async f=>{let b=await read(f);if(f!=='reaction-report.json')b=Buffer.concat([b,Buffer.from(' ')]);return b}),/digest mismatch/)});
 await test('tampered view rejected '+id,async()=>{let b=await card(id);const obj=JSON.parse(b);obj.authority='APPROVED';await assert.rejects(verify(id,read,Buffer.from(JSON.stringify(obj)+'\n')),/differs/)});
}
await test('missing trace cannot become equal',async()=>{let v=await verify('model-replay',read,await card('model-replay'));assert.equal(v.card.lines.find(x=>x.code==='matching_available_trace_groups').value,'5/5');assert.equal(v.card.lines.find(x=>x.code==='probability_trace_responses').value,'19/28')});
await test('failed model remains held',async()=>{let v=await verify('router-training',read,await card('router-training'));assert.equal(v.card.lines.find(x=>x.code==='candidate_correct').value,'60/120');assert.equal(v.card.lines.find(x=>x.code==='majority_correct').value,'64/120');assert.equal(v.card.status,'ACCEPTANCE_INCOMPLETE')});
await test('oversized view rejected',async()=>await assert.rejects(verify('pdf-change',read,Buffer.alloc(MAX_BYTES+1)),/length/));
await test('unknown subject rejected',async()=>await assert.rejects(derive('../secret',read),/unknown/));
await test('changed reaction receipt rejected',async()=>await assert.rejects(derive('model-replay',async f=>f==='reaction-report.json'?Buffer.concat([await read(f),Buffer.from(' ')]):read(f)),/digest mismatch/));
await test('MCP stdio reads all three and rejects unsupported action',async()=>{
 const req=[{jsonrpc:'2.0',id:1,method:'initialize',params:{}},{jsonrpc:'2.0',id:2,method:'tools/list'},...subjects.map((s,i)=>({jsonrpc:'2.0',id:3+i,method:'tools/call',params:{name:'explain_observation',arguments:{subject:s}}})),{jsonrpc:'2.0',id:6,method:'tools/call',params:{name:'execute',arguments:{}}}];
 const p=spawnSync(process.execPath,['meok-explain.mjs','--stdio'],{input:req.map(x=>JSON.stringify(x)).join('\n')+'\n',encoding:'utf8',timeout:15000});assert.equal(p.status,0,p.stderr);const res=p.stdout.trim().split('\n').map(JSON.parse);assert.equal(res.length,6);assert.equal(res[1].result.tools.length,1);for(let i=2;i<5;i++)assert.equal(JSON.parse(res[i].result.content[0].text).card.authority,'NONE');assert(res[5].error);
});
console.log(JSON.stringify({tests_passed:passed,observed_inputs:3,negative_controls:'deliberate mutations of retained data; not real incidents',independent_acceptance:false,production:false}));
