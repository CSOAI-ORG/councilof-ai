/** Browser/edge compatible research receiver for exact MCD1 historical corpus.
 * Policy and checkpoint pins are receiver-owned. No signer, admission or action authority.
 * No network in verification core. Resolver must be explicitly supplied and bounded.
 */
const utf=new TextEncoder(),dec=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true});
const MAX=1048576, FIXED=116;
const KID='did:web:csoai.org#board-attestation-1',KEY='9367cf59be9cb72bbc9796adf056201ec1c58adfeaa13f83b2c5b754d6c20170';
export const PRIOR='6e70e0d1157f77ac6b1ef300e73dbcf3a3886481810024aa8deae51c543afa7e';
export const HEAD='40724b682af9b8f052e60ba60c6630e7cb052b24c4acebaef5a6fbf3ba8a4d6d';
export const policy=Object.freeze({profile:'csoai.detached-receiver-lab-policy/0.1',pins:Object.freeze({[PRIOR]:40,[HEAD]:41}),minimum_sequence:40,max_checkpoint_age_ms:72*3600000,clock_skew_ms:300000,production_authority:false});
const need=(v,m)=>{if(!v)throw Error(m)};
const isHex=(s,n=64)=>typeof s==='string'&&s.length===n&&/^[0-9a-f]+$/.test(s);
const hex=b=>Array.from(b,x=>x.toString(16).padStart(2,'0')).join('');
const bytes=s=>{need(isHex(s,s.length)&&s.length%2===0,'HEX');return Uint8Array.from(s.match(/../g),x=>parseInt(x,16))};
const concat=(...a)=>{const r=new Uint8Array(a.reduce((n,b)=>n+b.length,0));let i=0;for(const b of a){r.set(b,i);i+=b.length}return r};
const equal=(a,b)=>a.length===b.length&&a.every((x,i)=>x===b[i]);
const sha=async b=>new Uint8Array(await crypto.subtle.digest('SHA-256',b));
function str(s){for(let i=0;i<s.length;i++){const n=s.charCodeAt(i);if(n>=0xd800&&n<=0xdbff){const m=s.charCodeAt(++i);need(m>=0xdc00&&m<=0xdfff,'LONE_SURROGATE')}else need(n<0xdc00||n>0xdfff,'LONE_SURROGATE')}return JSON.stringify(s)}
export function canon(x){
 if(x===null||typeof x==='boolean')return JSON.stringify(x);
 if(typeof x==='string')return str(x);
 if(typeof x==='number'){need(Number.isFinite(x),'NONFINITE');return JSON.stringify(x)}
 if(Array.isArray(x))return '['+x.map(canon).join(',')+']';
 need(x&&typeof x==='object','JSON_TYPE');return '{'+Object.keys(x).sort().map(k=>str(k)+':'+canon(x[k])).join(',')+'}'
}
function parse(b,max){need(b instanceof Uint8Array&&b.length>0&&b.length<=max,'INPUT_BOUND');return JSON.parse(dec.decode(b))}
const authentic=new WeakSet();
// The only accepted heads are the two receiver-configured exact pins in this research policy.
// The caller cannot override the pin roster or issuer.
export async function authenticate(raw,side){
 const pin=hex(await sha(raw));need(Object.hasOwn(policy.pins,pin),'UNKNOWN_CHECKPOINT');
 const x=parse(raw,MAX),s=parse(side,MAX),p=s.payload,g=s.signature,pre=utf.encode(canon(p));
 need(g.did===KID&&g.alg==='Ed25519'&&isHex(g.sig_ed25519,128),'ISSUER_OR_ALG');
 need(hex(await sha(pre))===g.payload_sha256&&p.artifact.sha256===pin,'ARTIFACT_BINDING');
 const key=await crypto.subtle.importKey('raw',bytes(KEY),{name:'Ed25519'},false,['verify']);
 need(await crypto.subtle.verify('Ed25519',key,bytes(g.sig_ed25519),pre),'SIGNATURE');
 need(x.chain_seq===policy.pins[pin]&&x.chain_seq>=policy.minimum_sequence,'SEQUENCE');
 need(x.schema==='csoai.measurement-capsule-index/0.3'&&p.index_root===x.index_root&&p.n_batches===x.batches.length&&p.n_capsules_total===x.n_capsules_total,'INDEX_ROSTER');
 need(canon(p.batches)===canon(x.batches.map(b=>[b.adapter,b.n_capsules,b.merkle_root,b.record_sha256])),'SIGNED_BATCHES');
 need(x.batches.every(b=>isHex(b.merkle_root)&&Number.isSafeInteger(b.n_capsules)&&b.n_capsules>0&&b.n_capsules<=0xffffffff),'BATCH_BOUNDS');
 need(x.batches.reduce((n,b)=>n+b.n_capsules,0)===x.n_capsules_total,'COUNT');
 const cp=Object.freeze({pin,sequence:x.chain_seq,prev:x.prev_index_sha256,prevRoot:x.prev_index_root,prevDate:x.prev_date,date:x.date,root:x.index_root,batches:Object.freeze(x.batches.map(b=>Object.freeze({n:b.n_capsules,root:b.merkle_root}))),fresh:Object.values(x.freshness.adapters).filter(a=>a.state==='FRESH').length});
 authentic.add(cp);return cp;
}
export function transition(previous,next){
 need(authentic.has(previous)&&authentic.has(next),'UNVERIFIED_CHECKPOINT');
 if(next.sequence===previous.sequence){need(next.pin===previous.pin,'EQUIVOCATION');return previous}
 need(next.sequence>previous.sequence,'ROLLBACK');
 need(next.sequence===previous.sequence+1&&next.prev===previous.pin&&next.prevRoot===previous.root&&next.prevDate===previous.date,'CHAIN_GAP_OR_FORK');
 return next;
}
// Readiness is only about the checkpoint's publication age, never scientific freshness.
export function appraisal(cp,now){
 need(authentic.has(cp)&&Number.isFinite(now),'APPRAISAL_CONTEXT');
 const start=Date.parse(cp.date+'T00:00:00Z');need(Number.isFinite(start),'DATE');
 const age=now-start;
 return {checkpoint_publication:age< -policy.clock_skew_ms?'FUTURE_DATE_HOLD':age>policy.max_checkpoint_age_ms?'AGED_HOLD':'WITHIN_LAB_DATE_WINDOW',date_precision:'DAY',fresh_adapter_count:cp.fresh,measurement_applicability:'NOT_ASSESSED',production_authority:false};
}
const metaSeal=new WeakSet();
export async function inspect(b,cp,expected){
 need(authentic.has(cp),'UNVERIFIED_CHECKPOINT');
 need(b instanceof Uint8Array&&b.length>=FIXED&&b.length<=FIXED+1024&&dec.decode(b.slice(0,4))==='MCD1','ENVELOPE_VERSION_OR_LENGTH');
 need(hex(b.slice(4,36))===cp.pin,'CHECKPOINT_PIN');
 const dv=new DataView(b.buffer,b.byteOffset,b.byteLength),j=dv.getUint16(36),i=dv.getUint32(38),n=dv.getUint32(42),id=hex(b.slice(46,78)),digest=hex(b.slice(78,110)),length=dv.getUint32(110),k=dv.getUint16(114);
 need(id===expected&&isHex(expected),'REQUESTED_ID');
 need(j<cp.batches.length&&n===cp.batches[j].n&&i<n,'SIGNED_POSITION_OR_SIZE');
 need(length>0&&length<=MAX&&k<=32&&b.length===FIXED+32*k,'OBJECT_OR_PROOF_LENGTH');
 let w=n,pos=i,used=0,node=await sha(concat(Uint8Array.of(0),bytes(id)));
 while(w>1){
  const sibling=pos%2?pos-1:pos+1;
  if(sibling<w){need(used<k,'TRUNCATED_PROOF');const s=b.slice(FIXED+32*used,FIXED+32*(++used));node=await sha(concat(Uint8Array.of(1),...(pos%2?[s,node]:[node,s])))}
  pos=Math.floor(pos/2);w=Math.ceil(w/2)
 }
 need(used===k&&hex(node)===cp.batches[j].root,'MEMBERSHIP');
 const m=Object.freeze({id,digest,length,batch:j,position:i,index_pin:cp.pin,state:'HISTORICAL_MEMBERSHIP_VERIFIED',body_state:'NOT_RETRIEVED',production_authority:false});
 metaSeal.add(m);return m;
}
export async function verifyBody(m,raw){
 need(metaSeal.has(m),'UNVERIFIED_MEMBERSHIP');
 need(raw instanceof Uint8Array&&raw.length===m.length&&raw.length<=MAX&&hex(await sha(raw))===m.digest,'DETACHED_BYTES');
 const o=parse(raw,MAX);
 need(o&&typeof o==='object'&&!Array.isArray(o)&&equal(utf.encode(canon(o)),raw),'NONCANONICAL_BODY');
 need(o.schema==='csoai.measurement-capsule/0.2'||o.schema==='csoai.measurement-capsule/0.3','BODY_SCHEMA');
 need(o.capsule_id===m.id,'BODY_ID');const {capsule_id,...rest}=o;
 need(hex(await sha(utf.encode(canon(rest))))===m.id,'BODY_ID_RECOMPUTE');
 need(o.authority_state==='NONE: measurement only; this capsule grants and records no execution authority','BODY_AUTHORITY');
 return {...m,body_state:'ORIGINAL_BODY_VERIFIED',current_applicability:'NOT_ASSESSED',production_authority:false};
}
// Transport receives a fixed host-owned fetch function, not a URL from the envelope.
// The adapter must configure a fixed allowed origin and disallow redirects. This function
// validates HTTP status, actual body byte count and optional Content-Length before return.
export async function readBounded(response,expected){
 need(Number.isInteger(expected)&&expected>0&&expected<=MAX,'BODY_LIMIT');
 if(response.status===404||response.status===410){await response.body?.cancel();return null}
 if(response.status!==200||response.redirected){await response.body?.cancel();throw Error('HTTP_STATUS_OR_REDIRECT')}
 const length=response.headers.get('content-length');
 if(length!==null&&(!/^\d+$/.test(length)||Number(length)!==expected)){await response.body?.cancel();throw Error('CONTENT_LENGTH')}
 need(response.body,'NO_BODY');const r=response.body.getReader(),out=new Uint8Array(expected);let offset=0;
 try{while(true){const {done,value}=await r.read();if(done)break;need(value instanceof Uint8Array&&offset+value.length<=expected,'STREAM_LIMIT');out.set(value,offset);offset+=value.length}need(offset===expected,'TRUNCATED_BODY');return out}
 catch(e){await r.cancel().catch(()=>{});throw e}
 finally{r.releaseLock()}
}
export async function receive(envelope,cp,id,resolver){
 let m;try{m=await inspect(envelope,cp,id)}catch(e){return {state:'REJECTED',reason:e.message,production_authority:false}}
 let raw;try{raw=await resolver(m.digest,m.length)}catch(e){return {...m,body_state:'UNAVAILABLE',reason:e.message,production_authority:false}}
 if(raw===null)return {...m,body_state:'UNAVAILABLE',production_authority:false};
 try{return await verifyBody(m,raw)}catch(e){return {state:'REJECTED',reason:e.message,production_authority:false}}
}
