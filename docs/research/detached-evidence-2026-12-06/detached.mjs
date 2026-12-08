/** MCD1: experimental detached transport for the existing signed v0.2 index.
 * No new capsule ID, issuer, signature, execution authority, or legal finding.
 * The raw object digest is a retrieval hint, not a separately signed claim.
 * Verify BOTH the existing capsule ID and membership before accepting any body.
 */
import {createHash,createPublicKey,verify} from 'node:crypto';
import assert from 'node:assert/strict';
const H=b=>createHash('sha256').update(b).digest();
export const hex=b=>H(b).toString('hex');
const B=s=>Buffer.from(s,'hex'), hex64=x=>typeof x==='string'&&/^[0-9a-f]{64}$/.test(x);
export const INDEX_PIN='40724b682af9b8f052e60ba60c6630e7cb052b24c4acebaef5a6fbf3ba8a4d6d';
const KEY='9367cf59be9cb72bbc9796adf056201ec1c58adfeaa13f83b2c5b754d6c20170',KID='did:web:csoai.org#board-attestation-1';
const pub=createPublicKey({key:Buffer.concat([B('302a300506032b6570032100'),B(KEY)]),format:'der',type:'spki'});
export const MAX_BODY=1048576, FIXED=116;
const fail=s=>{throw Error(s)};
const need=(b,s)=>{if(!b)fail(s)};
const utf=new TextDecoder('utf-8',{fatal:true});
function string(s){for(let i=0;i<s.length;i++){const n=s.charCodeAt(i);if(n>=0xd800&&n<=0xdbff){const m=s.charCodeAt(++i);need(m>=0xdc00&&m<=0xdfff,'LONE_SURROGATE')}else need(n<0xdc00||n>0xdfff,'LONE_SURROGATE')}return JSON.stringify(s)}
export function canonical(x){
 if(x===null||typeof x==='boolean')return JSON.stringify(x);
 if(typeof x==='string')return string(x);
 if(typeof x==='number'){need(Number.isFinite(x),'NONFINITE');return JSON.stringify(x)}
 if(Array.isArray(x))return '['+x.map(canonical).join(',')+']';
 need(x&&typeof x==='object','JSON_TYPE');
 return '{'+Object.keys(x).sort().map(k=>string(k)+':'+canonical(x[k])).join(',')+'}';
}
export function sidecar(raw,side){
 const x=JSON.parse(utf.decode(side)),p=x.payload,s=x.signature;
 need(s.did===KID&&s.alg==='Ed25519','SIGNER');
 const pre=Buffer.from(canonical(p));
 need(hex(pre)===s.payload_sha256&&hex(raw)===p.artifact.sha256,'ARTIFACT_BINDING');
 need(verify(null,pre,pub,B(s.sig_ed25519)),'SIGNATURE');
 return p;
}
export function trust(indexBytes,signatureBytes,pin=INDEX_PIN){
 need(hex(indexBytes)===pin,'CHECKPOINT_PIN');
 const x=JSON.parse(utf.decode(indexBytes)),p=sidecar(indexBytes,signatureBytes);
 need(x.schema==='csoai.measurement-capsule-index/0.3'||x.schema==='csoai.measurement-capsule-index/0.2','INDEX_SCHEMA');
 need(p.index_root===x.index_root&&p.n_capsules_total===x.n_capsules_total&&p.n_batches===x.batches.length,'INDEX_ROSTER');
 assert.deepEqual(p.batches,x.batches.map(b=>[b.adapter,b.n_capsules,b.merkle_root,b.record_sha256]));
 need(x.batches.length<=65535&&x.batches.every(b=>hex64(b.merkle_root)&&Number.isSafeInteger(b.n_capsules)&&b.n_capsules>0&&b.n_capsules<=0xffffffff),'BATCH_SCOPE');
 return Object.freeze({pin,date:x.date,as_of:x.as_of,batches:Object.freeze(x.batches.map(b=>Object.freeze({...b}))),root:x.index_root,n:x.n_capsules_total});
}
export function originalBody(bytes,expected){
 need(Buffer.isBuffer(bytes)&&bytes.length>0&&bytes.length<=MAX_BODY,'BODY_SIZE');
 const text=utf.decode(bytes),o=JSON.parse(text);
 need(o&&typeof o==='object'&&!Array.isArray(o),'BODY_OBJECT');
 // Equality to JCS-style reserialization rejects duplicate keys, whitespace, BOM,
 // malformed Unicode and noncanonical numbers; do not normalise the historic record.
 need(Buffer.from(canonical(o),'utf8').equals(bytes),'NONCANONICAL_BODY');
 need(o.schema==='csoai.measurement-capsule/0.2'||o.schema==='csoai.measurement-capsule/0.3','BODY_SCHEMA');
 need(hex64(o.capsule_id)&&o.capsule_id===expected,'BODY_ID');
 const {capsule_id,...rest}=o;need(hex(Buffer.from(canonical(rest)))===expected,'BODY_ID_RECOMPUTE');
 need(o.authority_state==='NONE: measurement only; this capsule grants and records no execution authority','BODY_AUTHORITY');
 return o;
}
export const parent=(a,b)=>H(Buffer.concat([Buffer.from([1]),a,b]));
export function tree(ids){
 need(ids.length>0&&ids.every((v,i)=>hex64(v)&&(!i||ids[i-1]<v)),'LEAF_ROSTER');
 const rows=[ids.map(id=>H(Buffer.concat([Buffer.from([0]),B(id)])))];
 while(rows.at(-1).length>1){const a=rows.at(-1),n=[];for(let i=0;i<a.length;i+=2)n.push(a[i+1]?parent(a[i],a[i+1]):a[i]);rows.push(n)}
 return {root:rows.at(-1)[0].toString('hex'),proof(i){let p=[];for(const row of rows.slice(0,-1)){const j=i^1;if(j<row.length)p.push(row[j]);i=Math.floor(i/2)}return p}};
}
export function pack(cp,j,i,n,id,raw,path){
 need(path.length<=32&&raw.length<=MAX_BODY,'PACK_BOUNDS');
 const b=Buffer.alloc(FIXED+32*path.length);b.write('MCD1',0,4);B(cp.pin).copy(b,4);
 b.writeUInt16BE(j,36);b.writeUInt32BE(i,38);b.writeUInt32BE(n,42);B(id).copy(b,46);H(raw).copy(b,78);
 b.writeUInt32BE(raw.length,110);b.writeUInt16BE(path.length,114);path.forEach((h,k)=>h.copy(b,FIXED+k*32));return b;
}
export function inspect(b,cp,expectedId){
 need(Buffer.isBuffer(b)&&b.length>=FIXED&&b.length<=FIXED+1024&&b.subarray(0,4).toString()==='MCD1','ENVELOPE_VERSION_OR_LENGTH');
 need(b.subarray(4,36).toString('hex')===cp.pin,'CHECKPOINT_PIN');
 const j=b.readUInt16BE(36),i=b.readUInt32BE(38),n=b.readUInt32BE(42),id=b.subarray(46,78).toString('hex'),digest=b.subarray(78,110).toString('hex'),length=b.readUInt32BE(110),count=b.readUInt16BE(114);
 need(id===expectedId&&hex64(expectedId),'REQUESTED_ID');
 need(j<cp.batches.length&&n===cp.batches[j].n_capsules&&i<n,'SIGNED_POSITION_OR_SIZE');
 need(length>0&&length<=MAX_BODY&&count<=32&&b.length===FIXED+32*count,'OBJECT_OR_PROOF_LENGTH');
 let w=n,pos=i,used=0,node=H(Buffer.concat([Buffer.from([0]),B(id)]));
 while(w>1){if((pos%2===0?pos+1:pos-1)<w){need(used<count,'TRUNCATED_PROOF');const sib=b.subarray(FIXED+32*used,FIXED+32*(++used));node=pos%2?parent(sib,node):parent(node,sib)}
 pos=Math.floor(pos/2);w=Math.ceil(w/2)}
 need(used===count&&node.toString('hex')===cp.batches[j].merkle_root,'MEMBERSHIP');
 return {id,digest,length,batch:j,position:i,index_pin:cp.pin,state:'HISTORICAL_MEMBERSHIP_VERIFIED',body_state:'NOT_RETRIEVED',production_authority:false};
}
export function verifyBody(meta,bytes){
 need(bytes.length===meta.length&&hex(bytes)===meta.digest,'DETACHED_BYTES');
 originalBody(bytes,meta.id);
 return {...meta,body_state:'ORIGINAL_BODY_VERIFIED',current_applicability:'NOT_ASSESSED',production_authority:false};
}
export async function receive(b,cp,id,resolve){
 try{
  const meta=inspect(b,cp,id);
  let bytes;
  try{bytes=await resolve(meta.digest,meta.length)}catch{return {...meta,body_state:'UNAVAILABLE',production_authority:false}}
  if(bytes===null||bytes===undefined)return {...meta,body_state:'UNAVAILABLE',production_authority:false};
  return verifyBody(meta,bytes);
 }catch(e){return {state:'REJECTED',reason:String(e.message),production_authority:false}}
}
