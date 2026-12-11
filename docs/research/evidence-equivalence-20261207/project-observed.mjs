import {createHash} from 'node:crypto';
import {readFileSync,writeFileSync} from 'node:fs';
import {evaluateEpisode} from './reaction-bridge.mjs';
const sha=f=>createHash('sha256').update(readFileSync(f)).digest('hex');
const p=d=>({state:'REPORTED',receipt_sha256:d,source_realm:'OBSERVED'});
const jobs=[
 ['model-replay','bank.json','replay.py','replay-audit.json'],
 ['pdf-change','nist-final.pdf','pdf-change.py','pdf-change-report.json'],
 ['router-training','nist-playbook.csv','train-router.py','router-report.json']
];
const out=jobs.map(([id,input,method,response])=>evaluateEpisode({schema:'csoai.reaction-experiment/0.1',realm:'OBSERVED',condition:'NO_HUMAN',experiment_id:'evidence-equivalence-20261207',case_id:id,input_sha256:sha(input),method_sha256:sha(method),stages:{request:p(sha(input)),method:p(sha(method)),executor_response:p(sha(response)),retrieval:p(sha(response))}}));
if(out.some(x=>x.status!=='ACCEPTANCE_INCOMPLETE'||x.execute_authorized||x.fresh_gspc_measurement))throw Error('unsafe promotion');
writeFileSync('reaction-report.json',JSON.stringify(out,null,2)+'\n');console.log('REACTION_OK',out.map(x=>x.status));
