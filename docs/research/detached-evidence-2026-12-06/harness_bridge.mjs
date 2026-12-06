/** Actual existing committed review/work packet replay; follow-up research evidence,
 * never mutation of the historical receipt, work queue or official index. */
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import {sha} from './harness/edge/reconcile.mjs';
import {verifyReview} from './harness/edge/review.mjs';
import {workPackets} from './harness/edge/work-packets.mjs';
const raw=readFileSync('harness/evidence/current.json','utf8'),prev=readFileSync('harness/evidence/prior.json','utf8');
const c=JSON.parse(raw),p=JSON.parse(prev);assert.equal(c.predecessor_sha256,sha(prev));
const ledger=verifyReview(c,p),work=workPackets(c,ledger);
const f=JSON.parse(readFileSync('fluid-result.json'));assert.equal(f.production_authority,false);
const candidateHash=sha(readFileSync('fluid-result.json','utf8'));
const rows=f.harness_work_packets.map(x=>{
 const old=work.rows.find(y=>y.report_id===x.report_id);assert(old&&old.can_execute===false&&old.authority==='NONE');
 return {report_id:x.report_id,existing_case_id:old.work_id,existing_signal_state:old.signal_state,existing_review_state:old.state,proposed_research_artifact_sha256:candidateHash,scope:'PROPOSED_FOLLOW_UP_NOT_ORIGINAL_RECEIPT_DEPENDENCY',state:'PENDING_QUALIFIED_REVIEW',can_execute:false};
});
assert.equal(rows.length,3);
let rejected=0;for(const mutate of [o=>{o.slot++},o=>{o.production_release_authority=true},o=>{o.review_ledger.cases.pop()}]){
 const x=structuredClone(c);mutate(x);try{verifyReview(x,p);throw Error('accepted')}catch(e){assert.notEqual(e.message,'accepted');rejected++}
}
const result={schema:'csoai.detached-harness-bridge/0.1',source_revision:'aae93b06362099b619135073b0b4f907d830c532',receipt_slot:c.slot,receipt_sha256:sha(raw),ledger_sha256:ledger.ledger_sha256,work_packet_sha256:work.packet_sha256,original_work_packet_count:work.work_count,linked_proposed_followups:rows,negative_controls_rejected:rejected,live_queue_mutated:false,production_authority:false};
writeFileSync('harness-result.json',JSON.stringify(result,null,2)+'\n',{flag:'wx'});console.log(JSON.stringify(result,null,2))
