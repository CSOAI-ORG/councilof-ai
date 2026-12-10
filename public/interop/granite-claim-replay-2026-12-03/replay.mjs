import {createHash,generateKeyPairSync,sign,verify,createPublicKey} from "node:crypto";
import {readFileSync,writeFileSync} from "node:fs";
import assert from "node:assert/strict";
const hash=b=>createHash("sha256").update(b).digest("hex");
const canon=v=>Array.isArray(v)?"["+v.map(canon).join(",")+"]":v!==null&&typeof v==="object"?"{"+Object.keys(v).sort().map(k=>JSON.stringify(k)+":"+canon(v[k])).join(",")+"}":JSON.stringify(v);
const url="https://huggingface.co";
const variant="RedHatAI/granite-4.0-h-tiny-FP8-dynamic",parent="ibm-granite/granite-4.0-h-tiny";
const rh="7902ea6a266dd02e9762e58d6e26a94ec527d477",ibm="791e0d3d28c86e106c9b6e0b4cecdee0375b6124";
const sources=[
 {id:"declared",repo:variant,rev:rh,path:"README.md",local:"red-readme.md",sha:"e08146ee16d933ea9703e60e7238b7c93760c1c2144ff37f88a8a006fd8ea5ac"},
 {id:"variant",repo:variant,rev:rh,path:"config.json",local:"red-config.json",sha:"c0b6aad189fc2606b4332b97c23b4f31f69195ca15b06fc37b6d7702e2690c6b"},
 {id:"parent",repo:parent,rev:ibm,path:"config.json",local:"base-config.json",sha:"bda8fd574ace7d968d82397f59ea6b9a702a077bbeab279a65b9dad7386a82c6"},
];
async function obtain(s){
 const href=`${url}/${s.repo}/raw/${s.rev}/${s.path}`;
 const r=process.argv.includes("--live")?await fetch(href,{redirect:"error",signal:AbortSignal.timeout(10000)}):null;
 if(r&&!r.ok)throw Error("public source "+r.status);
 const bytes=r?Buffer.from(await r.arrayBuffer()):readFileSync(s.local);
 assert.equal(hash(bytes),s.sha,"pinned source digest");
 return {...s,href,bytes};
}
const [declared,red,base]=await Promise.all(sources.map(obtain));
assert.match(declared.bytes.toString(),/Weight quantization:\*\* FP8/);
assert.match(declared.bytes.toString(),/Activation quantization:\*\* FP8/);
const locator={repo:variant,revision:rh,path:"config.json",evidenceSha256:red.sha};
const scope={subject:locator,claim:"Published config declares FP8 weights and dynamic FP8 input activations for configured linear layers",method:"pinned-config-metadata/1",requestedWork:"refresh-and-sign",notMeasured:["weight bytes","model execution","quality","fitness to deploy"]};
const quoteCommitment=hash(canon(scope));
function measure(artifact,_paid=false){
 if(!artifact)return {state:"UNCHECKABLE",reason:"EVIDENCE_MISSING",authority:false};
 const c=JSON.parse(artifact.bytes.toString()),q=c.quantization_config,g=q?.config_groups?.group_0;
 const fp8=q?.quant_method==="compressed-tensors"&&g?.weights?.num_bits===8&&g?.weights?.type==="float"&&g?.input_activations?.num_bits===8&&g?.input_activations?.type==="float"&&g?.input_activations?.dynamic===true;
 const exact=artifact.repo===variant&&artifact.rev===rh&&artifact.sha===red.sha;
 return {state:exact&&fp8?"CONSISTENT":"HOLD",reason:!exact?"WRONG_ARTIFACT":!fp8?"CONFIG_MISMATCH":"CONFIG_METADATA_MATCH",observedDigest:artifact.sha,observedRepository:artifact.repo,metadataSupportsFp8:fp8,authority:false};
}
assert.equal(measure(red).state,"CONSISTENT");
assert.equal(measure(base).state,"HOLD");
assert.deepEqual(measure(base,true),measure(base,false),"payment cannot alter a verdict");
assert.equal(measure().state,"UNCHECKABLE");
assert.notEqual(quoteCommitment,hash(canon({...scope,subject:{...scope.subject,revision:ibm}})));
const records=[];
for(const [artifact,event] of [[red,"ORIGINAL"],[base,"SUBSTITUTION_CONTROL"],[red,"CORRECTED_REPLAY"]]){
 const record={schema:"csoai.demo/claim-maintenance-replay/1",sourceType:"PUBLIC_CONFIGS_SIMULATED_TRANSITION",scope,quoteCommitment,event,previous:records.at(-1)?.id??null,declaredDigest:declared.sha,...measure(artifact)};
 records.push({record,id:hash(canon(record))});
}
assert.equal(records[2].record.previous,records[1].id);
assert.equal(records[1].record.previous,records[0].id);
if(process.argv.includes("--seal")){
 const {privateKey,publicKey}=generateKeyPairSync("ed25519");
 const sealed={label:"Sandbox replay signature, not Council production attestation",publicKey:publicKey.export({format:"jwk"}),events:records.map(r=>({...r,signature:sign(null,Buffer.from(canon(r)),privateKey).toString("hex")}))};
 writeFileSync("sealed-replay.json",JSON.stringify(sealed,null,2)+"\n");
}
const b=JSON.parse(readFileSync("sealed-replay.json","utf8"));
const key=createPublicKey({key:b.publicKey,format:"jwk"});
function isValid(e){const {signature,...r}=e;return verify(null,Buffer.from(canon(r)),key,Buffer.from(signature,"hex"));}
assert.equal(b.events.length,3);
b.events.forEach((e,i)=>{const {signature,...r}=e;assert.deepEqual(r,records[i]);assert.equal(isValid(e),true);});
const e=b.events[1],changed={...e,record:{...e.record,state:"CONSISTENT"}};
changed.id=hash(canon(changed.record));
assert.equal(isValid(changed),false);
console.log(JSON.stringify({outcomes:records.map(e=>e.record.state),records:3,quoteCommitment,lastRecord:records[2].id,paidMismatchHeld:true,recomputedTamperRejected:true,signedBy:"SANDBOX_REPLAY_KEY",realSourceBytes:true,simulatedTransition:true,noPaymentMade:true}));
