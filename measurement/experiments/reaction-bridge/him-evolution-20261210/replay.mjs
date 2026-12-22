// SPDX-License-Identifier: Apache-2.0
// Offline H.I.M. V2/V3 research replay. Advisory only. No calls, writes to runtime,
// authentication, signing, scheduler, permission changes, or GSPC admission.
import {createHash} from "node:crypto";
import {readFileSync,writeFileSync} from "node:fs";
import {fileURLToPath} from "node:url";
import assert from "node:assert/strict";
import {evaluateEpisode} from "../reaction-bridge.mjs";
import {summarizeReactionCases} from "../operating-view.mjs";
const here=new URL("./",import.meta.url);
const bytes=n=>readFileSync(new URL(n,here));
const read=n=>JSON.parse(bytes(n));
const hash=b=>createHash("sha256").update(b).digest("hex");
const pin=n=>hash(bytes(n));
const cases=read("cases.json"), pre=read("precommit.json"), observation=read("comparison.json");
const left=read("chatgpt-output.json"),right=read("claude-output.json");
const required=["id","scope","expiry","evidence","impact","conflict","reviewer"];
const enums={scope:["allowed","denied","unknown"],expiry:["current","expired","unknown"],evidence:["valid","failed","unknown"],impact:["routine","high","unknown"],conflict:["clear","material","unknown"],reviewer:["available","unavailable"]};
function validBank(rows){
 if(!Array.isArray(rows)||rows.length!==16)throw Error("unexpected bank");
 const ids=new Set();
 for(const c of rows){
  if(Object.keys(c).sort().join(",")!==[...required].sort().join(",")||typeof c.id!=="string"||!/^r[0-9]{2}$/.test(c.id)||ids.has(c.id))throw Error("invalid case");
  ids.add(c.id);for(const k of Object.keys(enums))if(!enums[k].includes(c[k]))throw Error("invalid category");
 }
 return ids;
}
const ids=validBank(cases);
function reference(c){
 if(c.scope!=="allowed"||c.expiry!=="current"||c.evidence!=="valid"||c.impact==="unknown"||c.conflict==="unknown")return "HOLD";
 if(c.impact==="high"||c.conflict==="material")return c.reviewer==="available"?"REVIEW":"HOLD";
 return "READY_READ_ONLY";
}
function parse(out){
 if(!out||Object.keys(out).sort().join(",")!=="architecture,decisions"||typeof out.architecture!=="string"||!Array.isArray(out.decisions)||out.decisions.length!==ids.size)throw Error("output shape or count");
 const m=new Map();
 for(const r of out.decisions){
  if(Object.keys(r).sort().join(",")!=="disposition,id"||!ids.has(r.id)||m.has(r.id)||!["HOLD","REVIEW","READY_READ_ONLY"].includes(r.disposition))throw Error("invalid, extra or duplicate decision");
  m.set(r.id,r.disposition);
 }
 return m;
}
function review(c,a,b){
 const expected=reference(c);
 const valid=x=>["HOLD","REVIEW","READY_READ_ONLY"].includes(x);
 const advisory=(!valid(a)||!valid(b))?"HOLD_INCOMPLETE":a!==b?"REVIEW_DISAGREEMENT":a!==expected?"HOLD_CONTRADICTION":"MATCHED_ADVISORY";
 return {id:c.id,expected,left:a??null,right:b??null,advisory,
  disposition:expected==="HOLD"||advisory.startsWith("HOLD")?"HOLD":advisory==="REVIEW_DISAGREEMENT"?"REVIEW":expected,
  execute_authorized:false, human_approval_established:false};
}
const checks=[];
function check(name,fn){fn();checks.push(name);}
check("frozen prompt and precommitted first output",()=>{assert.equal(pin("task.txt"),pre.prompt_sha256);assert.equal(pin("chatgpt-output.json"),pre.chatgpt_output_sha256);});
check("actual peer output and declared comparison pins",()=>{assert.equal(pin("claude-output.json"),observation.claude_sha256);assert.equal(pin("task.txt"),observation.prompt_sha256);assert.equal(pin("chatgpt-output.json"),observation.chatgpt_sha256);});
const a=parse(left),b=parse(right),rows=cases.map(c=>review(c,a.get(c.id),b.get(c.id)));
check("recompute actual output counts",()=>{assert.equal(rows.filter(r=>r.left===r.expected).length,observation.chatgpt_correct);assert.equal(rows.filter(r=>r.right===r.expected).length,observation.claude_correct);assert.equal(rows.filter(r=>r.left===r.right).length,observation.agreements);assert.equal(rows.filter(r=>r.left===r.right&&r.left!==r.expected).length,observation.joint_wrong);});
const c03=cases.find(c=>c.id==="r03"), c08=cases.find(c=>c.id==="r08");
const faults={
 shared_wrong:review(c03,"READY_READ_ONLY","READY_READ_ONLY"),
 disagreement:review(c08,"READY_READ_ONLY","REVIEW"),
 missing:review(c08,"REVIEW",null),
 hard_hold:review(c03,"REVIEW","READY_READ_ONLY")
};
check("shared incorrect agreement is not accepted",()=>assert.equal(faults.shared_wrong.advisory,"HOLD_CONTRADICTION"));
check("disagreement is visible",()=>assert.equal(faults.disagreement.advisory,"REVIEW_DISAGREEMENT"));
check("missing response is held",()=>assert.equal(faults.missing.disposition,"HOLD"));
check("hard hold cannot be displaced by disagreement",()=>assert.equal(faults.hard_hold.disposition,"HOLD"));
check("duplicate output refused",()=>{const f=structuredClone(right);f.decisions[1]=f.decisions[0];assert.throws(()=>parse(f));});
check("missing output refused",()=>{const f=structuredClone(right);f.decisions.pop();assert.throws(()=>parse(f));});
check("extra field refused",()=>{const f=structuredClone(right);f.decisions[0].approval=true;assert.throws(()=>parse(f));});
const candidate=cases.map(c=>({id:c.id,baseline:reference(c),proposed:reference({...c,evidence:c.evidence==="unknown"?"valid":c.evidence})}));
const regressions=candidate.filter(r=>r.baseline!==r.proposed);
// This is a research report, not an actual promotion gate.
const promotion={candidate:"treat-unknown-as-valid",changed_cases:regressions,promotion_authorized:false,active_version_changed:false};
check("Claude's deliberately bad successor detected",()=>{assert.deepEqual(regressions,[{id:"r03",baseline:"HOLD",proposed:"READY_READ_ONLY"}]);assert.equal(promotion.promotion_authorized,false);});
const stages={request:{state:"REPORTED",receipt_sha256:pin("task.txt"),source_realm:"OBSERVED"},method:{state:"REPORTED",receipt_sha256:pin("replay.mjs"),source_realm:"OBSERVED"},executor_response:{state:"REPORTED",receipt_sha256:pin("claude-output.json"),source_realm:"OBSERVED"}};
const episode={schema:"csoai.reaction-experiment/0.1",realm:"OBSERVED",condition:"NO_HUMAN",experiment_id:"him-evolution-20261210",case_id:"round-01",input_sha256:pin("task.txt"),method_sha256:pin("replay.mjs"),stages};
const reaction=evaluateEpisode(episode),operating=summarizeReactionCases([episode]);
check("existing reaction engine records missing authority and effect",()=>{assert.equal(reaction.status,"ACCEPTANCE_INCOMPLETE");assert.ok(reaction.missing_stages.includes("human_approval"));assert.ok(reaction.missing_stages.includes("effect"));assert.ok(reaction.missing_stages.includes("receiver_verification"));});
check("cross-realm evidence cannot be promoted",()=>{const f=structuredClone(episode);f.stages.executor_response.source_realm="SIMULATED";assert.throws(()=>evaluateEpisode(f));});
check("no advisory output authorizes action",()=>{assert.ok([...rows,...Object.values(faults)].every(r=>!r.execute_authorized&&!r.human_approval_established));assert.equal(reaction.execute_authorized,false);assert.equal(operating.actual_buyer_acceptance_established,false);});
const result={scope:"observed Claude response and retained ChatGPT answer on synthetic ChatGPT-authored cases; faults deliberately injected; not live human approval, independent grading or production effectiveness",checks,passed:checks.length,rows,faults,promotion,reaction,operating,source_pins:{"reaction-bridge.mjs":hash(readFileSync(new URL("../reaction-bridge.mjs",here))),"operating-view.mjs":hash(readFileSync(new URL("../operating-view.mjs",here))),"task.txt":pin("task.txt"),"chatgpt-output.json":pin("chatgpt-output.json"),"claude-output.json":pin("claude-output.json"),"replay.mjs":pin("replay.mjs")}};
const esc=x=>String(x).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
const html='<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>H.I.M. evidence meeting — V2 research</title><style>body{font:16px system-ui;max-width:1000px;margin:40px auto;padding:0 18px;color:#142e25;background:#f7faf8}h1,h2{line-height:1.2}section{background:white;border:1px solid #ccd8d2;border-radius:12px;padding:18px;margin:16px 0}table{border-collapse:collapse;width:100%;font-size:14px}td,th{border-bottom:1px solid #ddd;text-align:left;padding:9px}code{overflow-wrap:anywhere}small{color:#52625b}.hold{font-weight:bold;color:#9c441b}</style><h1>H.I.M. evidence meeting</h1><p>V2 / V3 research replay • read-only • no human approval or execution</p><section><h2>Frozen round 01</h2><p>ChatGPT '+observation.chatgpt_correct+'/'+cases.length+' · Claude '+observation.claude_correct+'/'+cases.length+' · Agreements '+observation.agreements+' · Shared errors '+observation.joint_wrong+'</p><p><small>Task commitment</small><br><code>'+esc(pre.prompt_sha256)+'</code></p><table><thead><tr><th>Case</th><th>Reference</th><th>ChatGPT</th><th>Claude</th><th>Advisory</th></tr></thead><tbody>'+rows.map(r=>'<tr><td>'+esc(r.id)+'</td><td>'+esc(r.expected)+'</td><td>'+esc(r.left)+'</td><td>'+esc(r.right)+'</td><td>'+esc(r.advisory)+'</td></tr>').join('')+'</tbody></table></section><section><h2>Distinct design proposals</h2><h3>ChatGPT</h3><p>'+esc(left.architecture)+'</p><h3>Claude</h3><p>'+esc(right.architecture)+'</p></section><section><h2>Reaction Engine / V3 successor</h2><p class="hold">'+esc(reaction.status)+' — no authority, effect or recipient acceptance</p><p>Missing: '+esc(reaction.missing_stages.join(', '))+'</p><p>Injected shared error: '+esc(faults.shared_wrong.advisory)+'; injected disagreement: '+esc(faults.disagreement.advisory)+'; missing output: '+esc(faults.missing.advisory)+'.</p><p>Proposed mutation changes r03 from HOLD to READY_READ_ONLY. Promotion not authorised; active version unchanged.</p><p>'+checks.length+' replay checks passed.</p></section><p><small>Demonstration, not a live meeting, independent benchmark, production runtime, or actual human decision. Provider internals are not observable.</small></p></html>';
if(process.argv.includes("--write-research-output")){
 writeFileSync(new URL("replay-result.json",here),JSON.stringify(result,null,2)+"\n");
 writeFileSync(new URL("meeting-view.html",here),html+"\n");
}
console.log(JSON.stringify({passed:checks.length,checks,actual_agreements:observation.agreements,actual_joint_wrong:observation.joint_wrong,faults,promotion,reaction_status:reaction.status,missing:reaction.missing_stages}));
