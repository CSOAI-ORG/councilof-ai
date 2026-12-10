#!/usr/bin/env node
// SPDX-License-Identifier: MIT
/* Research-only cross-platform PUBLIC readback. Complements, never replaces
 * existing scripts/publish-freshness.mjs (root 72h, feed 21d).
 * OpenShift executes GETs against the Cloudflare-published Council surfaces.
 * No credentials, root signing, private content, H.I.M. decisions or payments. */
import {createHash} from "node:crypto";
const URLs=Object.freeze({
 root:"https://councilof.ai/root.json",
 feed:"https://councilof.ai/api/feed.xml",
 capsules:"https://councilof.ai/measurement-capsules/v0.2/index.json",
 gspc:"https://councilof.ai/api/gspc",
 regulation:"https://councilof.ai/api/regulation",
 hitl:"https://councilof.ai/api/hitl",
});
const H=3600000,D=86400000,MAX=1048576;
const hash=b=>createHash("sha256").update(b).digest("hex");
const rounded=x=>Number.isFinite(x)?Math.round(x*100)/100:null;
const timestamp=s=>typeof s==="string"?Date.parse(s):NaN;
const obj=x=>x&&typeof x==="object"&&!Array.isArray(x);
export async function collect(fetcher=fetch){
 return Object.fromEntries(await Promise.all(Object.entries(URLs).map(async([name,url])=>{
   try{
     const res=await fetcher(url,{method:"GET",redirect:"manual",credentials:"omit",
       headers:{"accept":name==="feed"?"application/xml":"application/json",
                "user-agent":"CSOAI-independent-public-readback/0.1"},
       signal:AbortSignal.timeout(12000)});
     if(res.status!==200||(res.url&&res.url!==url))return [name,{http:res.status}];
     const raw=Buffer.from(await res.arrayBuffer());
     if(raw.length>MAX)throw Error("SOURCE_SIZE_BOUND");
     const parsed=name==="feed"?raw.toString("utf8"):JSON.parse(raw.toString("utf8"));
     return [name,{http:200,raw_sha256:hash(raw),parsed}];
   }catch(e){return [name,{http:null,error_type:e?.name??"UNKNOWN"}];}
 })));
}
export function assess(reads,now=Date.now()){
 const status={},failures=[];
 const set=(name,state,metadata={})=>{
   status[name]={state,...metadata};
   if(state==="UNAVAILABLE"||state.startsWith("HOLD"))failures.push(name+":"+state);
 };
 const good=(n,asXml=false)=>{
   const x=reads?.[n];
   if(!x||x.http!==200||!x.raw_sha256||
       !(asXml?typeof x.parsed==="string":obj(x.parsed))){
     set(n,"UNAVAILABLE",{http:x?.http??null});return null;
   }
   return x;
 };
 const root=good("root");
 if(root){
   const age=(now-timestamp(root.parsed.as_of))/H;
   set("root",!Number.isFinite(age)||age < -10/60?"HOLD_DATE_UNKNOWN_OR_FUTURE":
       age>72?"HOLD_STALE":"TIMELY_UNDER_EXISTING_72H_POLICY",
       {as_of:root.parsed.as_of??null,age_hours:rounded(age),max_age_hours:72,
        card_count:root.parsed.card_count??null,sha256:root.raw_sha256,
        publisher_signature_independently_verified:false});
 }
 const feed=good("feed",true);
 if(feed){
   const times=[...feed.parsed.matchAll(/<(?:pubDate|lastBuildDate|updated|published)>\s*([^<]+?)\s*<\/(?:pubDate|lastBuildDate|updated|published)>/gi)]
        .map(x=>timestamp(x[1])).filter(Number.isFinite);
   const latest=times.length?Math.max(...times):NaN,age=(now-latest)/D;
   // Six-source receiver excludes eligible event inputs; an old feed can
   // legitimately be QUIET, SOURCE-MATCHED under the canonical publishing guard.
   // Treat age-only observations as an incomplete source-parity assessment.
   set("feed",!Number.isFinite(age)||age < -10/(60*24)?"HOLD_DATE_UNKNOWN_OR_FUTURE":
       "HOLD_SOURCE_PARITY_UNCHECKED",
       {latest_item_at:Number.isFinite(latest)?new Date(latest).toISOString():null,
        age_days:rounded(age),max_age_days:21,entries_with_dates:times.length,
        age_only_exceeds_21d:Number.isFinite(age)&&age>21,
        eligible_source_event_parity_checked:false,
        sha256:feed.raw_sha256});
 }
 const capsules=good("capsules");
 if(capsules){
   const age=(now-timestamp(capsules.parsed.as_of))/D;
   set("capsules",Number.isFinite(age)&&age>=-10/(60*24)?"DATED_SOURCE_NOT_FRESHNESS_CLEARED":
       "HOLD_DATE_UNKNOWN_OR_FUTURE",
       {as_of:capsules.parsed.as_of??null,age_days:rounded(age),
        n_capsules_total:capsules.parsed.n_capsules_total??null,
        batch_count:Array.isArray(capsules.parsed.batches)?capsules.parsed.batches.length:null,
        sha256:capsules.raw_sha256,daily_freshness_sla_independently_adopted:false});
 }
 const gspc=good("gspc");
 if(gspc){
   const axes=gspc.parsed.axes;
   set("gspc",gspc.parsed.schema==="csoai.gspc-axes/0.5"&&
       Array.isArray(axes)&&axes.length===34?"DECLARED_34_AXES_NO_MODEL_UPLIFT_CLAIM":"HOLD_AXIS_ROSTER",
       {axis_count:Array.isArray(axes)?axes.length:null,sha256:gspc.raw_sha256,
        all_axes_independently_measured_on_current_models:false});
 }
 const regulation=good("regulation");
 if(regulation){
   const age=(now-timestamp(regulation.parsed.verified_as_of))/D;
   set("regulation",Number.isFinite(age)&&age>=0?"DATED_SOURCE_LEGAL_APPLICABILITY_UNKNOWN":"HOLD_DATE_UNKNOWN_OR_FUTURE",
       {verified_as_of:regulation.parsed.verified_as_of??null,age_days:rounded(age),
        sha256:regulation.raw_sha256,current_global_coverage_verified:false});
 }
 const hitl=good("hitl");
 if(hitl){
   const authority=hitl.parsed.execution_authority===true;
   set("hitl",authority?"HOLD_UNVERIFIED_EXECUTION_AUTHORITY":"PUBLIC_STATUS_NOT_AN_AUTHORISED_HUMAN",
       {schema:hitl.parsed.schema??null,sha256:hitl.raw_sha256,
        execution_authority_publicly_claimed:authority,
        real_operator_identity_and_mandate_verified:false});
 }
 const fixed=["root","capsules","regulation"];
 const pinned=fixed.map(k=>reads?.[k]?.raw_sha256);
 const fingerprint=pinned.every(x=>typeof x==="string"&&/^[0-9a-f]{64}$/.test(x))?
   hash(Buffer.from(JSON.stringify(fixed.map((k,i)=>[k,pinned[i]])))):null;
 return {
   schema:"csoai.public-evidence-cross-venue-readback/0.1",
   observed_at:new Date(now).toISOString(),
   execution_venue:"RESEARCH_READ_ONLY_RECEIVER",
   source_publisher:"CLOUDFLARE_SERVED_COUNCIL_NOT_INDEPENDENT_ISSUER",
   policy:"ROOT_72H_FEED_AGE_ONLY_NOT_CANONICAL_SOURCE_PARITY",
   verdict:failures.length?"HOLD_PUBLICATION_FRESHNESS_OR_SOURCE_SCOPE":
           "READBACK_COMPLETED_NOT_A_SOURCE_AWARE_RELEASE_CLEARANCE",
   source_status:status,failures,
   pinned_public_bytes_fingerprint_NOT_SIGNATURE:fingerprint,
   measurement_not_certification:true,
   root_and_capsule_signature_verification_performed:false,
   independent_model_evaluation_of_all_34_axes:false,
   legally_applicable_global_corpus_proven:false,
   qualified_human_decision_performed:false,
   financial_effect_or_x402_payment_performed:false,
   writes_to_issuer_or_council:false,
 };
}
export async function execute(fetcher=fetch,now=Date.now()){
 const readbacks=await collect(fetcher);
 const result=assess(readbacks,now);
 result.execution_venue=process.env.CSOAI_VENUE==="OPENSHIFT_SANDBOX"?
     "OPENSHIFT_DEV_SANDBOX":"LOCAL_READ_ONLY";
 return result;
}
if(process.env.CSOAI_RUN_PUBLIC_PROOF==="1"){
 console.log(JSON.stringify(await execute()));
 // Job completion means calculation executed, NOT publisher evidence is fresh.
}
