// SPDX-License-Identifier: Apache-2.0
// Bounded, read-only explanation projection. No signer, executor or authority issuer.
import {lock} from './source-lock.mjs';
export const MAX_BYTES=3072;
const enc=new TextEncoder(),dec=new TextDecoder('utf-8',{fatal:true});
const ids=['model-replay','pdf-change','router-training'];
const fileFor={'model-replay':'replay-audit.json','pdf-change':'pdf-change-report.json','router-training':'router-report.json'};
export const subjects=Object.freeze([...ids]);
export const sha256=async bytes=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),n=>n.toString(16).padStart(2,'0')).join('');
const fail=m=>{throw new Error(m)};
const count=n=>{if(!Number.isSafeInteger(n)||n<0)fail('invalid count');return n};
const fraction=(n,d)=>{count(n);count(d);if(n>d||d===0)fail('invalid denominator');return n+'/'+d};
const line=(op,code,value)=>({op,code,value});
async function pinned(read,f){
 if(!Object.hasOwn(lock.sha256,f))fail('unrecognized source');
 const b=await read(f);
 if(!(b instanceof Uint8Array)||b.byteLength>262144||await sha256(b)!==lock.sha256[f])fail('source digest mismatch: '+f);
 return JSON.parse(dec.decode(b));
}
export async function derive(id,read){
 if(!ids.includes(id))fail('unknown subject');
 const file=fileFor[id],r=await pinned(read,file),reviews=await pinned(read,'reaction-report.json');
 if(r.realm!=='OBSERVED'||!Array.isArray(reviews))fail('invalid realm');
 const review=reviews.filter(x=>x.case_id===id);
 if(review.length!==1)fail('missing or ambiguous reaction review');
 const q=review[0],missing=['human_approval','executor_authority','effect','receiver_verification'];
 if(q.realm!=='OBSERVED'||q.status!=='ACCEPTANCE_INCOMPLETE'||q.execute_authorized!==false||q.fresh_gspc_measurement!==false||q.human_identity_qualified!==false||q.effect_independently_accepted!==false||JSON.stringify(q.missing_stages)!==JSON.stringify(missing))fail('unexpected qualification');
 let lines=[],next='';
 if(id==='model-replay'){
  const ms=['prelude','qwen'].map(k=>r.models[k]);if(!ms.every(x=>x&&x.groups.length===4))fail('unexpected model groups');
  const gs=ms.flatMap(m=>m.groups),sum=k=>ms.reduce((s,m)=>s+count(m[k]),0);
  lines=[line('OBSERVE','inference_responses',sum('rows')),line('OBSERVE','graded_repeats_correct',fraction(sum('correct'),sum('graded'))),line('COMPARE','same_completion_groups',fraction(gs.filter(g=>g.unique_completion_hashes===1).length,gs.length)),line('COMPARE','same_full_response_groups',fraction(gs.filter(g=>g.unique_response_hashes===1).length,gs.length)),line('COMPARE','timing_only_difference_groups',fraction(gs.filter(g=>JSON.stringify(g.changed_top_level_fields)===JSON.stringify(['timings'])).length,gs.length)),line('OBSERVE','probability_trace_responses',fraction(sum('traces'),sum('rows'))),line('COMPARE','matching_available_trace_groups',fraction(gs.filter(g=>g.trace_available===3&&g.trace_equal===true).length,gs.filter(g=>g.trace_available===3).length)),line('LIMIT','unique_graded_questions',3),line('LIMIT','full_activations','NOT_MEASURED'),line('LIMIT','cross_hardware_model_replay','NOT_MEASURED')];
  next='Obtain an independent replay. Retain missing probability traces.';
 }else if(id==='pdf-change'){
  const a=r.sources.find(x=>x.version==='draft'),b=r.sources.find(x=>x.version==='final');
  if(!a||!b||!Array.isArray(r.examples)||r.examples.length!==2)fail('invalid document pair');
  const moved=r.examples[0],changed=r.examples[1];
  if(moved.draft_id===moved.final_id||moved.draft.normalized_sha256!==moved.final.normalized_sha256||changed.draft_id!==changed.final_id||changed.draft.normalized_sha256===changed.final.normalized_sha256)fail('unexpected comparison');
  lines=[line('OBSERVE','draft_ids',count(a.distinct_action_ids)),line('OBSERVE','final_ids',count(b.distinct_action_ids)),line('COMPARE','shared_ids',count(r.shared_ids)),line('COMPARE','same_text_different_id',moved.draft_id+' -> '+moved.final_id),line('COMPARE','same_id_changed_text',changed.draft_id),line('LIMIT','legal_materiality','NOT_MEASURED')];
  next='Review changed wording and context. Requalify affected claims.';
 }else{
  if(r.promotion!=='HOLD_BELOW_MAJORITY_BASELINE'||r.test_correct>=r.majority_correct)fail('unexpected promotion state');
  lines=[line('OBSERVE','training_rows',count(r.train_rows)),line('OBSERVE','test_rows',count(r.test_rows)),line('COMPARE','candidate_correct',fraction(r.test_correct,r.test_rows)),line('COMPARE','majority_correct',fraction(r.majority_correct,r.test_rows)),line('LIMIT','language_model_training','NOT_MEASURED'),line('LIMIT','external_dataset_validation','NOT_MEASURED')];
  next='Keep this candidate on hold. Improve on training data and evaluate a new frozen holdout.';
 }
 const card={schema:'csoai.research.explanation-view/0.1',projection:'fixed-field-order-utf8-json-v1',subject:id,realm:'OBSERVED',source:{commit:lock.source_commit,path:lock.source_path+file,sha256:lock.sha256[file],reaction_sha256:lock.sha256['reaction-report.json']},lines,status:q.status,missing,authority:'NONE',admission:'NOT_ADMITTED',next};
 const bytes=enc.encode(JSON.stringify(card)+'\n');
 if(bytes.length>MAX_BYTES)fail('view exceeds 3 KiB');
 return {card,bytes};
}
export async function verify(id,read,provided){
 if(!(provided instanceof Uint8Array)||provided.byteLength>MAX_BYTES)fail('invalid view length');
 const v=await derive(id,read);
 if(v.bytes.length!==provided.byteLength||!v.bytes.every((b,i)=>b===provided[i]))fail('view differs from pinned projection');
 return {card:v.card,sha256:await sha256(provided),bytes:provided.byteLength,local_match:true,independent_acceptance:false};
}
const labels={inference_responses:'Model responses',graded_repeats_correct:'Correct graded repeats',same_completion_groups:'Identical completion groups',same_full_response_groups:'Identical full-response groups',timing_only_difference_groups:'Groups differing only in timing',probability_trace_responses:'Responses with probability traces',matching_available_trace_groups:'Matching available trace groups',unique_graded_questions:'Unique graded questions',full_activations:'Full internal activations',cross_hardware_model_replay:'Cross-hardware model replay',draft_ids:'Draft action IDs',final_ids:'Final action IDs',shared_ids:'Shared action IDs',same_text_different_id:'Same wording, different ID',same_id_changed_text:'Same ID, changed wording',legal_materiality:'Legal materiality',training_rows:'Training rows',test_rows:'Held-out test rows',candidate_correct:'Candidate correct',majority_correct:'Majority baseline correct',language_model_training:'Language-model training',external_dataset_validation:'External dataset validation'};
export function explain(card){
 return [...card.lines.map(l=>l.op+': '+(labels[l.code]||l.code)+' — '+l.value), 'HOLD: '+card.status+'. No execution authority. No GSPC admission.', 'NEXT (proposal): '+card.next].join('\n');
}
