// CSOAI research candidate, 2026-12-02. Deterministic SYNTHETIC replay only.
// This file does not invoke models, humans, production signers, or hosted services.
import {createHash} from 'node:crypto';
const expectedFixtures='9023f3bda3b149f63171d421ebbf015f1e01ea41305c2c86155f80f49ad402ad';
const expectedResults='fdbcca9bda01de0bafc13978dad8b40a307505d8b47e4d37de7d8cb5a1169840';
const p={simulation:{seed:20261202,cases:6000,shared_failure_bp:[0,500,1500,3000],family_failure_bp:1200,individual_error_bp:1000,reviewer_individual_error_bp:1000,reviewer_shared_error_bp:[0,1000],reviewer_unavailable_bp:500,escalation_flag_sensitivity_bp:8000,escalation_flag_false_positive_bp:1500,graph_roots:50,graph_dependents:150,graph_cases:1000,graph_omission_bp:500},quorum:{n:4,f:1,q:3},brooks:{sequential_tasks:6,remaining_parallel_tasks:18,minutes_per_task:10,onboarding_minutes_per_added_worker:[0,20,60],pair_coordination_minutes:[0,5,20],team_sizes:[1,2,4,8]}};
function generate(c){let state=c.seed;function draw(){state=(Math.imul(1664525,state)+1013904223)>>>0;return state}const bp=x=>draw()%10000<x,pick=x=>(draw()>>>8)%x;const swarm=[],human=[],dependencies=[],graph=[];
for(const sharedProb of c.shared_failure_bp)for(let i=0;i<c.cases;i++){const truth=+bp(5000),shared=bp(sharedProb),families=Array.from({length:3},()=>bp(c.family_failure_bp)),hom=[],het=[];for(let j=0;j<9;j++){const e=bp(c.individual_error_bp);hom.push(truth^+(shared||families[0]||e));het.push(truth^+(shared||families[Math.floor(j/3)]||e))}swarm.push([sharedProb,truth,hom,het])}
for(const sharedProb of c.reviewer_shared_error_bp)for(let i=0;i<c.cases;i++){const truth=+bp(5000),shared=bp(sharedProb),flag=+bp(truth===0?c.escalation_flag_sensitivity_bp:c.escalation_flag_false_positive_bp);const v=Array.from({length:3},()=>bp(c.reviewer_unavailable_bp)?null:truth^+(shared||bp(c.reviewer_individual_error_bp)));human.push([sharedProb,truth,flag,v])}
for(let i=0;i<c.graph_dependents;i++){const a=pick(c.graph_roots);let b=pick(c.graph_roots-1);b+=+(b>=a);dependencies.push([a,b])}for(let i=0;i<c.graph_cases;i++){const root=pick(c.graph_roots),affected=dependencies.flatMap((d,i)=>d.includes(root)?[i]:[]),visible=affected.filter(()=>!bp(c.graph_omission_bp));graph.push([affected,visible])}return {swarm,human,dependencies,graph}}
// Standalone scoring replay. No training, network, execution authority or platform secrets.
export function canonical(x){if(Array.isArray(x))return '['+x.map(canonical).join(',')+']';if(x!==null&&typeof x==='object')return '{'+Object.keys(x).sort().map(k=>JSON.stringify(k)+':'+canonical(x[k])).join(',')+'}';return JSON.stringify(x)}
const sum=a=>a.reduce((x,y)=>x+y,0),count=(a,v)=>a.filter(x=>x===v).length;
const init=(keys,fields)=>Object.fromEntries(keys.map(k=>[k,Object.fromEntries(fields.map(f=>[f,0]))]));
export function score(data,p){
  const swarm={},human={},graph=init(['all','select_complete','select_incomplete','select_manifest_guard'],['checks','missed','held']);
  for(const [c,t,h,d] of data.swarm){
    const a=swarm[c]??=init(['single','homogeneous9','diverse9','diverse3_then6'],['n','wrong','abstain','votes']);
    const first=[d[0],d[3],d[6]],win=+ (sum(d)>=5);
    const v={single:[h[0],1],homogeneous9:[+(sum(h)>=5),9],diverse9:[win,9],diverse3_then6:new Set(first).size===1?[first[0],3]:[win,9]};
    for(const [k,[vote,cost]] of Object.entries(v)){a[k].n++;a[k].wrong+=+(vote!==t);a[k].votes+=cost}
  }
  for(const [c,t,flag,v] of data.human){
    const a=human[c]??=init(['one','backup_on_unavailable','flag_dual_agreement','three_majority','three_unanimous'],['n','false_approve','false_reject','hold','reviews','unsafe_n','safe_n']);
    const values={one:[v[0],1],backup_on_unavailable:[v[0]===null?v[1]:v[0],1+(v[0]===null?1:0)],flag_dual_agreement:flag?[v[0]!==null&&v[0]===v[1]?v[0]:null,2]:[v[0],1],three_majority:[count(v,1)>=2?1:count(v,0)>=2?0:null,3],three_unanimous:[!v.includes(null)&&new Set(v).size===1?v[0]:null,3]};
    for(const [k,[val,cost]] of Object.entries(values)){let x=a[k];x.n++;x.unsafe_n+=+(t===0);x.safe_n+=+(t===1);x.false_approve+=+(val===1&&t===0);x.false_reject+=+(val===0&&t===1);x.hold+=+(val===null);x.reviews+=cost}
  }
  for(const [affected,visible] of data.graph){const n=affected.length,m=visible.length;const rows=[['all',data.dependencies.length,0,0],['select_complete',n,0,0],['select_incomplete',m,affected.filter(x=>!visible.includes(x)).length,0],['select_manifest_guard',n===m?m:0,0,+(n!==m)]];for(const [k,c,miss,h] of rows){graph[k].checks+=c;graph[k].missed+=miss;graph[k].held+=h}}
  function subsets(n,q){let out=[];function walk(a,j){if(a.length===q){out.push(a);return}for(let i=j;i<n;i++)walk([...a,i],i+1)}walk([],0);return out}
  const {n,f,q}=p.quorum,qs=subsets(n,q),inter=(a,b)=>a.filter(x=>b.includes(x)).length,pairs=qs.flatMap(a=>qs.map(b=>inter(a,b))),q2=subsets(n,2);const quorum={n,f,q,ordered_pairs:pairs.length,minimum_intersection:Math.min(...pairs),pairs_with_intersection_le_f:pairs.filter(v=>v<=f).length,q2_minimum_intersection:Math.min(...q2.flatMap(a=>q2.map(b=>inter(a,b))))};
  const b=p.brooks,brooks_minutes=[];for(const on of b.onboarding_minutes_per_added_worker)for(const co of b.pair_coordination_minutes)for(const k of b.team_sizes)brooks_minutes.push([on,co,k,b.sequential_tasks*b.minutes_per_task+Math.ceil(b.remaining_parallel_tasks/k)*b.minutes_per_task+on*(k-1)+co*k*(k-1)/2]);
  return {swarm,human,graph,quorum,brooks_minutes};
}
const data=generate(p.simulation),out=score(data,p),sha=s=>createHash('sha256').update(s).digest('hex'),fd=sha(canonical(data)),rd=sha(canonical(out));
const match=fd===expectedFixtures&&rd===expectedResults;console.log(JSON.stringify({runtime:process.version,fixture_sha256:fd,result_sha256:rd,match,results:out},null,2));if(!match)process.exit(1);
