// Read-only local CLI/MCP stdio adapter, intentionally not connected to production.
import {readFile} from 'node:fs/promises';
import {createInterface} from 'node:readline';
import {subjects,verify,explain} from './explain.mjs';
const read=f=>readFile(new URL('./evidence/'+f,import.meta.url));
async function lookup(id){
 if(!subjects.includes(id))throw Error('Unknown subject');
 const v=await verify(id,read,await readFile(new URL('./cards/'+id+'.json',import.meta.url)));
 return {status:'LOCAL_PROJECTION_MATCH',...v,explanation:explain(v.card),claim_boundary:'Not an authenticated signature, execution authority, independent acceptance or new measurement.'};
}
if(process.argv[2]==='--stdio'){
 const input=createInterface({input:process.stdin,crlfDelay:Infinity});
 for await(const l of input){
  let q;try{q=JSON.parse(l)}catch{continue}
  if(q.id===undefined)continue;
  let out;
  try{
   if(q.jsonrpc!=='2.0')throw Error('Invalid JSON-RPC');
   let result;
   if(q.method==='initialize')result={protocolVersion:'2025-03-26',capabilities:{tools:{}},serverInfo:{name:'meok-explanation-research',version:'0.1.0'}};
   else if(q.method==='ping')result={};
   else if(q.method==='tools/list')result={tools:[{name:'explain_observation',description:'Read a bounded observed research explanation; no execution or authority.',inputSchema:{type:'object',properties:{subject:{type:'string',enum:subjects}},required:['subject'],additionalProperties:false},annotations:{readOnlyHint:true,destructiveHint:false,idempotentHint:true,openWorldHint:false}}]};
   else if(q.method==='tools/call'&&q.params?.name==='explain_observation'&&q.params?.arguments&&Object.keys(q.params.arguments).join(',')==='subject')result={content:[{type:'text',text:JSON.stringify(await lookup(q.params.arguments.subject))}]};
   else throw Error('Unknown method or invalid arguments');
   out={jsonrpc:'2.0',id:q.id,result};
  }catch(e){out={jsonrpc:'2.0',id:q.id,error:{code:-32602,message:e.message}}}
  process.stdout.write(JSON.stringify(out)+'\n');
 }
}else console.log(JSON.stringify(await lookup(process.argv[2]),null,2));
