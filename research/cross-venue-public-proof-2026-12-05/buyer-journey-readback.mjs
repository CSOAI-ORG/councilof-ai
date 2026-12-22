#!/usr/bin/env node
// SPDX-License-Identifier: MIT
/** Fixed-scope, no-credentials end-user acceptance readback for Council's
 * EXISTING buyer journey. A preflight, never a payment, approval, deployment,
 * independent issuer verification or real user acceptance.
 * No network operation other than bounded GET; no redirects followed.
 */
import {createHash} from "node:crypto";

const ORIGIN="https://councilof.ai";
const MAX_BYTES=1250000;
const HEX=/^[0-9a-f]{64}$/;
const HOUR=3600000;
const DAY=86400000;
const OBLIGATIONS=["article-50","article-53","dora","cra"];
export const ROUTES=Object.freeze([
  {id:"home",path:"/",kind:"html"},
  {id:"products",path:"/products/",kind:"html"},
  {id:"catalogue",path:"/catalogue",kind:"redirect"},
  {id:"pilot",path:"/pilots/agent-authority/",kind:"html"},
  {id:"membership",path:"/pilots/agent-authority/membership/",kind:"html"},
  {id:"contact",path:"/contact/?arm=pilot",kind:"html"},
  {id:"verify",path:"/gspc-verify/",kind:"html"},
  {id:"gspc",path:"/api/gspc",kind:"json"},
  {id:"root",path:"/root.json",kind:"json"},
  {id:"capsules",path:"/measurement-capsules/v0.2/index.json",kind:"json"},
  {id:"hitl",path:"/api/hitl",kind:"json"},
  ...OBLIGATIONS.map(id=>({id:"preview-"+id,path:"/api/evidence-bundle?obligation="+id,kind:"json"})),
  {id:"paid",path:"/api/evidence-bundle?obligation=article-50&bundle=1",kind:"json"},
]);
const hash=b=>createHash("sha256").update(b).digest("hex");
const object=v=>v!==null&&typeof v==="object"&&!Array.isArray(v);
function stateForRequest(e){return {status:null,reason_code:e?.name==="AbortError"?"REQUEST_TIMEOUT":"REQUEST_UNAVAILABLE"};}
async function boundedGet(fetcher,url,kind){
  try{
    const r=await fetcher(url,{
      method:"GET",redirect:"manual",credentials:"omit",cache:"no-store",
      headers:{accept:kind==="html"?"text/html":"application/json","user-agent":"CSOAI-buyer-readback/0.1"},
      signal:AbortSignal.timeout(12000),
    });
    if(r.url&&r.url!==url)return {status:r.status,reason_code:"REDIRECT_ORIGIN_CHANGED"};
    const length=Number(r.headers?.get?.("content-length"));
    if(Number.isFinite(length)&&length>MAX_BYTES)return {status:r.status,reason_code:"SOURCE_SIZE_BOUND"};
    const chunks=[];let size=0;
    if(r.body?.getReader){
      const reader=r.body.getReader();
      while(true){const {done,value}=await reader.read();if(done)break;
        size+=value.byteLength;
        if(size>MAX_BYTES){await reader.cancel();return {status:r.status,reason_code:"SOURCE_SIZE_BOUND"};}
        chunks.push(Buffer.from(value));
      }
    }else{
      const b=Buffer.from(await r.arrayBuffer());size=b.length;
      if(size>MAX_BYTES)return {status:r.status,reason_code:"SOURCE_SIZE_BOUND"};
      chunks.push(b);
    }
    const buf=Buffer.concat(chunks),text=buf.toString("utf8");
    let parsed=null;
    if(kind==="json"){try{parsed=JSON.parse(text)}catch{return {status:r.status,reason_code:"INVALID_JSON"};}}
    return {status:r.status,body:kind==="html"?text:parsed,content_type:r.headers?.get?.("content-type")??"",
      location:r.headers?.get?.("location")??null,sha256:hash(buf),bytes:size};
  }catch(e){return stateForRequest(e);}
}
export async function collect(fetcher=fetch){
  const entries=await Promise.all(ROUTES.map(async route=>[route.id,await boundedGet(fetcher,ORIGIN+route.path,route.kind)]));
  const collected=Object.fromEntries(entries);
  const root=collected.root?.body;
  const leaf=Array.isArray(root?.card_sha256)?root.card_sha256[0]:null;
  if(typeof leaf==="string"&&HEX.test(leaf)){
    collected.proof=await boundedGet(fetcher,ORIGIN+"/api/proof?sha="+leaf,"json");
  }else collected.proof={status:null,reason_code:"NO_QUALIFIED_ROOT_LEAF"};
  return collected;
}
function isHttp(e,status=200){return e?.status===status&&!e?.reason_code;}
function hours(now,when){const t=Date.parse(when??"");return Number.isFinite(t)?(now-t)/HOUR:null;}
function safeMeta(e){return {http:e?.status??null,source_sha256:e?.sha256??null,bytes:e?.bytes??null};}
export function assess(reads,now=Date.now()){
  const states={},issues=[],assert=(id,state,meta={})=>{
    states[id]={state,...meta,...safeMeta(reads?.[id])};
    if(state.startsWith("HOLD")||state==="UNAVAILABLE")issues.push({id,code:state});
  };
  for(const id of ["home","products","pilot","membership","contact","verify"]){
    const r=reads?.[id],ok=isHttp(r)&&typeof r.body==="string"&&/text\/html/i.test(r.content_type||"");
    assert(id,ok?"PAGE_REACHABLE":"UNAVAILABLE");
  }
  const pilot=reads?.pilot?.body;
  if(typeof pilot==="string"&&!pilot.includes("/contact/?arm=pilot")){
    assert("pilot","HOLD_PILOT_CONTACT_LINK_MISSING");
  }
  const member=reads?.membership?.body;
  if(typeof member==="string"&&/up to (?:thirty|30) claims/i.test(member)){
    assert("membership","HOLD_UNAPPROVED_RECURRING_CLAIM_CAP");
  }
  const catalogue=reads?.catalogue;
  const validRedirect=[301,302,307,308].includes(catalogue?.status) &&
    ["/products","/products/"].includes(catalogue?.location);
  assert("catalogue",validRedirect?"CATALOGUE_REDIRECT_CONFIRMED":"HOLD_CATALOGUE_BROKEN",
    {redirect_target:validRedirect?catalogue.location:null});
  const gspc=reads?.gspc;
  const board=gspc?.body;
  const axes=Array.isArray(board?.axes)?board.axes.length:null;
  assert("gspc",isHttp(gspc)&&board?.schema==="csoai.gspc-axes/0.5"&&axes===34?
    "DECLARED_AXES_NOT_INDEPENDENT_MODEL_REPLAY":"HOLD_BOARD_SCHEMA_OR_AXES",
    {declared_axes:axes});
  const root=reads?.root,doc=root?.body, age=hours(now,doc?.as_of);
  const qualifiedRoot=isHttp(root)&&doc?.kind==="csoai.public-root/v1"&&
    Number.isInteger(doc?.card_count)&&doc.card_count>0&&
    Array.isArray(doc?.card_sha256)&&doc.card_count===doc.card_sha256.length&&
    typeof doc?.merkle_root==="string"&&HEX.test(doc.merkle_root);
  assert("root",!qualifiedRoot?"HOLD_ROOT_SHAPE_OR_UNAVAILABLE":age===null||age<0?
    "HOLD_ROOT_TIMESTAMP_INVALID":age>72?"HOLD_ROOT_STALE":"ROOT_DATED_WITHIN_72H_NOT_CRYPTO_VERIFIED",
    {as_of:typeof doc?.as_of==="string"?doc.as_of:null,
     age_hours:age===null?null:Math.round(age*100)/100,
     signer_and_merkle_independently_verified:false});
  const proof=reads?.proof,p=proof?.body;
  const proofMatches=qualifiedRoot&&isHttp(proof)&&p?.kind==="inclusion"&&
    p?.index===0&&p?.sha256===doc.card_sha256[0]&&
    p?.merkle_root===doc.merkle_root&&p?.card_count===doc.card_count&&p?.as_of===doc.as_of;
  assert("proof",proofMatches?"ASSERTED_PROOF_PARITY_ONLY_NOT_VERIFIED":"HOLD_PROOF_MISSING_OR_MISMATCH");
  const capsule=reads?.capsules,c=capsule?.body;
  assert("capsules",isHttp(capsule)&&c?.schema==="csoai.measurement-capsule-index/0.3"&&
    Number.isInteger(c.n_capsules_total)&&c.n_capsules_total>=0?
    "INDEX_ACCESSIBLE_ORIGINAL_SOURCE_FRESHNESS_UNQUALIFIED":"HOLD_CAPSULE_INDEX_UNREADABLE",
    {index_as_of:typeof c?.as_of==="string"?c.as_of:null,
     n_capsules:c?.n_capsules_total??null,
     pending_sources:Array.isArray(c?.pending_source)?c.pending_source.length:null});
  for(const id of OBLIGATIONS){
    const k="preview-"+id,r=reads?.[k],v=r?.body, f=v?.freshness;
    const valid=isHttp(r)&&v?.schema==="csoai.evidence-bundle/0.1"&&v?.kind==="preview"&&
      v?.obligation?.id===id&&Number.isInteger(v?.relevant_signed_cards)&&
      object(f)&&Number.isInteger(f.relevant_card_count)&&
      f.relevant_card_count===v.relevant_signed_cards;
    const cardAge=hours(now,f?.newest_relevant_card_as_of);
    const state=!valid?"HOLD_PREVIEW_SHAPE_OR_UNAVAILABLE":cardAge===null||cardAge<0?
      "HOLD_PREVIEW_SOURCE_DATE_UNKNOWN":cardAge>14*24?
      "HOLD_RELEVANT_CARDS_OLDER_THAN_14D":"RELEVANT_CARD_DATES_WITHIN_14D_NOT_COMPLIANCE";
    assert(k,state,{obligation:id,relevant_count:v?.relevant_signed_cards??null,
      returned_count:f?.returned_card_count??null,
      truncated:f?.card_list_truncated??null,
      newest_relevant_as_of:typeof f?.newest_relevant_card_as_of==="string"?f.newest_relevant_card_as_of:null,
      age_days:cardAge===null?null:Math.round(cardAge/24*100)/100,
      legal_applicability_independently_verified:false});
  }
  const paid=reads?.paid,x=paid?.body;
  assert("paid",paid?.status===402&&object(x)&&x.x402Version===2&&
    Array.isArray(x.accepts)&&x.accepts.length>0?"UNPAID_CHALLENGE_ONLY":
    "HOLD_MISSING_OR_UNEXPECTED_PAYMENT_CHALLENGE",
    {settlement_performed:false,delivered_artifact_received:false});
  const hitl=reads?.hitl;
  assert("hitl",isHttp(hitl)&&hitl.body?.schema==="csoai.hitl-companion-state/0.1"?
    "PUBLIC_STATUS_NOT_QUALIFIED_HUMAN_AUTHORITY":"HOLD_HITL_STATUS_UNAVAILABLE",
    {person_identity_verified:false,mandate_verified:false,observed_effect:false});
  return {
    schema:"csoai.buyer-journey-readback/0.1",observed_at:new Date(now).toISOString(),
    source_publisher:"CLOUDFLARE_SERVED_COUNCIL",
    method:"BOUNDED_FIXED_PUBLIC_GET_ONLY_NO_REDIRECTS_NO_CREDENTIALS",
    verdict:issues.length?"HOLD_BUYER_ACCEPTANCE_PRECONDITIONS":"PRECHECK_ONLY_PAYMENT_AND_HUMAN_EFFECT_UNTESTED",
    issues,states,independent_root_signature_verified:false,
    real_customer_acceptance:false,paid_transaction_performed:false,
    legal_certification_or_endorsement:false,
    no_personal_data_submitted:true,no_external_mutation:true,
  };
}
export async function execute(fetcher=fetch,now=Date.now()){
  return assess(await collect(fetcher),now);
}
if(process.env.CSOAI_RUN_BUYER_JOURNEY==="1"){
  const out=await execute();
  process.stdout.write(JSON.stringify(out,null,2)+"\n");
  // Readback HOLD is observable evidence, not a script failure or a release authorization.
}
