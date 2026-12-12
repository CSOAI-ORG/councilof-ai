// Public neural-component ablation, no proprietary routing or action authority.
// Source-pinned public MEOK partial-observation model; synthetic published test, not blind.
const PINS={
 weights:["https://huggingface.co/csoai/meok-process-world-partial-v1/resolve/71bfaa0a109638cdc7d090a4cdaea75e2b7593a1/weights.json","c30e043aa08ca9bd3752fd913851f1b5e8092acce87ff60cdb8dc25454db5965"],
 test:["https://huggingface.co/datasets/csoai/meok-process-world-partial-transitions-v1/resolve/8e3f2986992377019bdf4dcbd062414fed2c76b4/test.jsonl","191c6f0ec609d8e0a99f0a8d6c8368e606b32b1129cbbe4f607b59dc2e9f84dc"]};
const enc=new TextEncoder(),dec=new TextDecoder("utf-8",{fatal:true});
async function sha(x){return Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",x)),b=>b.toString(16).padStart(2,"0")).join("")}
function check(x,m){if(!x)throw Error(m)}
async function load(k){
 const [url,pin]=PINS[k],r=await fetch(url,{redirect:"follow"});
 check(r.ok,"source "+k+" HTTP "+r.status);
 const raw=await r.arrayBuffer();check(raw.byteLength<=2000000,"size");
 check(await sha(raw)===pin,"digest "+k);return dec.decode(raw);
}
function predict(x,m){
 let a=x;
 for(let l=0;l<m.coefs.length;l++){
  const w=m.coefs[l],b=m.intercepts[l];
  check(w.length===a.length,"layer shape");
  a=b.map((v,j)=>{let s=0;for(let i=0;i<a.length;i++)s+=a[i]*w[i][j];s+=v;return l+1<m.coefs.length?Math.max(0,s):s});
 }
 check(a.length===4&&a.every(Number.isFinite),"output");return a;
}
function constrain(y,x){
 let p=y.map(v=>Math.min(1,Math.max(0,v))),s=p.reduce((a,b)=>a+b,0);
 return x[9]<=0||s<=1e-12?x.slice(0,4):p.map(v=>v/s);
}
function mean(ps){return [0,1,2,3].map(i=>ps.reduce((s,p)=>s+p[i],0)/ps.length)}
function meter(){return {n:0,abs:0,max:0,tail:0,active_n:0,active_abs:0}}
function add(m,p,y,active){
 const errs=p.map((v,i)=>Math.abs(v-y[i]));check(errs.every(Number.isFinite),"error");
 const a=errs.reduce((s,v)=>s+v,0)/4,w=Math.max(...errs);
 m.n++;m.abs+=a;m.max=Math.max(m.max,w);m.tail+=Number(w>0.10);
 if(active){m.active_n++;m.active_abs+=a}
}
const rounded=v=>Number(v.toFixed(10));
export async function run(){
 const [w,t]=await Promise.all([load("weights"),load("test")]),model=JSON.parse(w),rows=t.trim().split("\n").map(JSON.parse);
 check(model.ensemble.length===3&&model.scaler_mean.length===12&&model.scaler_scale.length===12,"model shape");
 check(model.scaler_scale.every(v=>Number.isFinite(v)&&v>0),"scaler");
 check(rows.length===560&&new Set(rows.map(r=>r.episode+":"+r.tick)).size===560,"population");
 const keys=["persistence","member0_raw","member0_constrained","ensemble_raw","ensemble_constrained","without_member0","without_member1","without_member2"],meters=Object.fromEntries(keys.map(k=>[k,meter()]));
 for(const r of rows){
  check(r.split==="test"&&r.features.length===12&&r.target.length===4&&r.features.every(Number.isFinite)&&r.target.every(Number.isFinite),"case");
  const x=r.features,y=r.target,z=x.map((v,i)=>(v-model.scaler_mean[i])/model.scaler_scale[i]);
  const ps=model.ensemble.map(m=>predict(z,m)),avg=mean(ps);
  const out={persistence:x.slice(0,4),member0_raw:ps[0],member0_constrained:constrain(ps[0],x),ensemble_raw:avg,ensemble_constrained:constrain(avg,x),without_member0:constrain(mean(ps.slice(1)),x),without_member1:constrain(mean([ps[0],ps[2]]),x),without_member2:constrain(mean(ps.slice(0,2)),x)};
  for(const k of keys)add(meters[k],out[k],y,x[9]>0);
 }
 const metrics=Object.fromEntries(keys.map(k=>{const m=meters[k];return [k,{n:m.n,mae:rounded(m.abs/m.n),worst:rounded(m.max),rows_over_0_10:m.tail,active_n:m.active_n,active_mae:rounded(m.active_abs/m.active_n)}]}));
 const result={status:"PUBLISHED_SYNTHETIC_TEST_REPLAY",model_pin:PINS.weights[1],test_pin:PINS.test[1],metrics,rounding_decimal_places:10,limits:["No new training or blind test","No real-world outcome, runtime authority or GSPC admission","Ablations measure contribution on this bank only"]};
 return {result,comparison_digest:await sha(enc.encode(JSON.stringify(result)))};
}
export default {async fetch(req){if(req.method!=="GET"||new URL(req.url).pathname!=="/")return new Response("Not found",{status:404});try{return Response.json(await run())}catch(e){return Response.json({status:"HOLD",reason:String(e.message)},{status:503})}}};
