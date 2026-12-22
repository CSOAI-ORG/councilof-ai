// SPDX-License-Identifier: Apache-2.0
// Offline read-only research projection; no model call, human approval, execution or promotion.
import {readFileSync,writeFileSync} from "node:fs";
import {createHash} from "node:crypto";
import assert from "node:assert/strict";
import {evaluateEpisode} from "../../reaction-bridge.mjs";
import {summarizeReactionCases} from "../../operating-view.mjs";
const root=new URL("./",import.meta.url);
const bytes=p=>readFileSync(new URL(p,root));
const sha=p=>createHash("sha256").update(bytes(p)).digest("hex");
const read=p=>JSON.parse(bytes(p));
const episodes=[];
const stage=(realm,p)=>({state:"REPORTED",source_realm:realm,receipt_sha256:sha(p)});
function episode(realm,id,input,method,output) {
 return {schema:"csoai.reaction-experiment/0.1",realm,condition:"NO_HUMAN",experiment_id:"him-paired-arena-20261210",case_id:id,input_sha256:sha(input),method_sha256:sha(method),stages:{request:stage(realm,input),method:stage(realm,method),executor_response:stage(realm,output)}};
}
for(const [folder,method] of [["arena-round-02","arena.py"],["arena-round-03","adaptive.py"]]){
 const pre=read(folder+"/precommit.json"),obs=read(folder+"/claude-observation.json");
 assert.equal(sha(folder+"/task.txt"),pre.task_sha256);assert.equal(pre.task_sha256,obs.task_sha256);
 assert.equal(sha(folder+"/chatgpt-policy.json"),pre.chatgpt_policy_sha256);
 assert.equal(sha(folder+"/claude-policy.json"),obs.output_sha256);
 assert.equal(sha(folder+"/"+method),pre.runner_sha256);
 // Observed model responses are not observed task execution, approval or downstream effect.
 episodes.push(episode("OBSERVED",folder+"-chatgpt",folder+"/task.txt","arena-reaction.mjs",folder+"/chatgpt-policy.json"));
 episodes.push(episode("OBSERVED",folder+"-claude",folder+"/task.txt","arena-reaction.mjs",folder+"/claude-policy.json"));
 episodes.push(episode("SIMULATED",folder+"-evaluation",folder+"/precommit.json",folder+"/"+method,folder+"/arena-result.json"));
}
assert.equal(sha("robust.py"),read("robust-precommit.json").source_sha256);
episodes.push(episode("SIMULATED","robust-evaluation","robust-precommit.json","robust.py","robust-result.json"));
const reviews=episodes.map(evaluateEpisode),view=summarizeReactionCases(episodes);
assert.equal(reviews.filter(r=>r.status==="ACCEPTANCE_INCOMPLETE").length,4);
assert.equal(reviews.filter(r=>r.status==="SIMULATION_ONLY").length,3);
assert.ok(reviews.every(r=>!r.execute_authorized&&!r.human_identity_qualified&&!r.effect_independently_accepted&&!r.fresh_gspc_measurement));
assert.equal(view.actual_buyer_acceptance_established,false);
const result={scope:"observed model policy outputs and separate simulated evaluation; not independently accepted or live monitoring",reviews,view,release_recommendation:"HOLD_PRODUCTION: no independent grader, qualified reviewer, permitted observed effect or buyer acceptance",checks:{observed_incomplete:4,simulation_only:3,no_authority:true}};
if(process.argv.includes("--write"))writeFileSync(new URL("arena-reaction-result.json",root),JSON.stringify(result,null,2)+"\n");
console.log(JSON.stringify(result.checks));
