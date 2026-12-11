import {createHash} from 'node:crypto';
import {readFileSync,writeFileSync} from 'node:fs';
import {evaluateEpisode,compareSyntheticPaired} from './reaction-bridge.mjs';
const hash=x=>createHash('sha256').update(typeof x==='string'?x:JSON.stringify(x)).digest('hex');
const method=hash(readFileSync(new URL(import.meta.url),'utf8')), bridgeHash=hash(readFileSync(new URL('./reaction-bridge.mjs',import.meta.url),'utf8'));
const worlds=['causal','confounded','reverse','null','environment_shift','hidden_confounder'];
const N=512,R=128,threshold=.25,bank=hash({worlds,N,R,threshold,seeds:'10000+world*1000+rep',version:1});
function rng(seed){let a=seed>>>0;return ()=>{a=(a+0x6D2B79F5)>>>0;let t=a;t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return ((t^(t>>>14))>>>0)/4294967296}}
function normal(r){return Math.sqrt(-2*Math.log(Math.max(1e-12,r())))*Math.cos(2*Math.PI*r())}
function stats(x,y){let n=x.length,m=x.reduce((a,b)=>a+b,0)/n,k=y.reduce((a,b)=>a+b,0)/n;let xx=0,yy=0,xy=0;for(let i=0;i<n;i++){let u=x[i]-m,v=y[i]-k;xx+=u*u;yy+=v*v;xy+=u*v}return {slope:xy/xx,r:xy/Math.sqrt(xx*yy)}}
function residual(a,z){const b=stats(z,a).slope;return a.map((v,i)=>v-b*z[i])}
function world(w,r,intervene=false,shift=false){let xs=[],ys=[],zs=[];for(let i=0;i<N;i++){let z=normal(r),u=normal(r),e=normal(r),t=intervene?(i%2?1:-1):null;let x,y;switch(w){case 'causal':x=t??u;y=.8*x+.5*z+e;break;case 'confounded':x=t??(z+.6*u);y=z+e;break;case 'reverse':y=z+e;x=t??(y+.6*u);break;case 'null':x=t??u;y=e;break;case 'environment_shift':x=t??(z+.6*u);y=(shift?-1:1)*z+e;break;case 'hidden_confounder':x=t??(u+.6*z);y=u+e;break;}xs.push(x);ys.push(y);zs.push(z)}return {xs,ys,zs}}
const rows=[], summary={}, paired=[];
for(let j=0;j<worlds.length;j++){const w=worlds[j],truth=w==='causal';let counts={n:R,true_causal:truth,correlation_positive:0,adjustment_positive:0,holdout_positive:0,intervention_positive:0,policy_correlation_correct:0,policy_intervention_correct:0,policy_missing_intervention_abstain:0};let means={r:0,adjusted:0,holdout_r:0,intervention:0};
for(let i=0;i<R;i++){let seed=10000+j*1000+i,r=rng(seed);let a=world(w,r),h=world(w,r,false,true),b=world(w,r,true);let obs=stats(a.xs,a.ys).r,adj=stats(residual(a.xs,a.zs),residual(a.ys,a.zs)).slope,hold=stats(h.xs,h.ys).r,iv=stats(b.xs,b.ys).slope;
let yp=b.ys.filter((_,k)=>k%2),yn=b.ys.filter((_,k)=>!(k%2));let variance=v=>{let m=v.reduce((s,x)=>s+x,0)/v.length;return v.reduce((s,x)=>s+(x-m)**2,0)/(v.length-1)};let se=Math.sqrt(variance(yp)/yp.length+variance(yn)/yn.length)/2;let lower=Math.abs(iv)-1.96*se;
let p=Math.abs(obs)>threshold,q=Math.abs(adj)>threshold,st=Math.abs(hold)>threshold&&Math.sign(hold)===Math.sign(obs),v=lower>threshold;
counts.correlation_positive+=+p;counts.adjustment_positive+=+q;counts.holdout_positive+=+st;counts.intervention_positive+=+v;counts.policy_correlation_correct+=+(p===truth);counts.policy_intervention_correct+=+(v===truth);counts.policy_missing_intervention_abstain++;
means.r+=obs/R;means.adjusted+=adj/R;means.holdout_r+=hold/R;means.intervention+=iv/R;
const case_id=w.replaceAll('_','-')+'-'+i, input_sha256=hash({w,seed,N});rows.push({case_id,w,seed,truth,obs,adj,hold,iv,se,lower,p,q,st,v});for(const [condition,success] of [['NO_HUMAN',p===truth],['HUMAN_INFORMATION',v===truth]])paired.push({bank_sha256:bank,case_id,condition,experiment_id:'causal-reaction-20261207',input_sha256,realm:'SIMULATED',success});
}summary[w]={...counts,means};}
const compare=compareSyntheticPaired(paired);
const reported=(s)=>({state:'REPORTED',receipt_sha256:s,source_realm:'SIMULATED'});
const episode={schema:'csoai.reaction-experiment/0.1',realm:'SIMULATED',condition:'HUMAN_INFORMATION',experiment_id:'causal-reaction-20261207',case_id:'aggregate',input_sha256:bank,method_sha256:method,stages:{request:reported(bank),method:reported(method),effect:reported(hash(rows))}};
const review=evaluateEpisode(episode);if(review.status!=='SIMULATION_ONLY'||review.execute_authorized!==false)throw Error('unsafe promotion');
let tests={realm_mismatch_rejected:false,changed_pair_rejected:false,duplicate_pair_rejected:false};
try{evaluateEpisode({...episode,realm:'OBSERVED'})}catch{tests.realm_mismatch_rejected=true}
try{compareSyntheticPaired(paired.map((r,i)=>i===1?{...r,input_sha256:'0'.repeat(64)}:r))}catch{tests.changed_pair_rejected=true}
try{compareSyntheticPaired([...paired,paired[0]])}catch{tests.duplicate_pair_rejected=true}
if(!Object.values(tests).every(Boolean))throw Error('negative controls failed');
const report={schema:'csoai.research.causal-synthetic/0.1',realm:'SIMULATED',method_sha256:method,bridge_sha256:bridgeHash,source_commit:'328c7c1e231df342d9b3000a03139b85ee4b3ace',bank_sha256:bank,rows_sha256:hash(rows),worlds:summary,comparison:compare,reaction_status:review.status,tests,limitations:['Synthetic known structural equations, not model output.','HUMAN_INFORMATION is simulated access to randomized trial evidence; no human participant.','No real-world causal identification or GSPC admission.','Threshold is fixed for this fixture; absence of significance is not proof of no effect.']};
if(process.argv[2]){writeFileSync(process.argv[2],JSON.stringify(report,null,2)+'\n');writeFileSync(process.argv[2]+'.rows.json',JSON.stringify(rows)+'\n')}
console.log(JSON.stringify(report));