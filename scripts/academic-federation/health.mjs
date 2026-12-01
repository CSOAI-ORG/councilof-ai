#!/usr/bin/env node
/**
 * Read-only post-deployment audit of the academic evidence federation.
 * Use manually against the exact preview/production URL. No accounts, customer
 * records, approvals, payments, source writes or secret environment reads.
 */
import { pathToFileURL } from "node:url";
import { fileURLToPath } from "node:url";

const TIMEOUT_MS=12000;
const EXPECTED={
  "a2a-33-batch":"180a16f838f33372e1e6345fb272d7b3427a55dacee5571c34a6947a116cc6b6",
  "uk-legislation-source":"13c47824d9865f2beaa12e01e343834bfd399636cb1d7e06c7bbd0c5801e9159",
};
function safeBase(raw) {
  const u=new URL(raw);
  const host=u.hostname.toLowerCase();
  if ((u.protocol!=="https:" || !(host==="councilof.ai" || host.endsWith(".pages.dev"))) &&
      !((host==="127.0.0.1" || host==="localhost") && u.protocol==="http:"))
    throw Error("UNAPPROVED_TARGET_ORIGIN");
  if(u.username || u.password || u.search || u.hash || u.pathname!=="/")
    throw Error("REQUIRE_ORIGIN_ONLY");
  return u.origin;
}
async function fetchWithTimeout(fetcher,url,init={}) {
  const controller=new AbortController();
  const timer=setTimeout(()=>controller.abort(),TIMEOUT_MS);
  try {return await fetcher(url,{...init,redirect:"manual",signal:controller.signal,credentials:"omit"});}
  finally {clearTimeout(timer);}
}
const isObj=x=>x!==null&&typeof x==="object"&&!Array.isArray(x);
function inspectCatalog(cat) {
  const failures=[];
  if(!isObj(cat)||cat.schema!=="csoai.academic-federation/0.1"||
     cat.state!=="PUBLIC_RESEARCH_ONLY"||!Array.isArray(cat.tasks)||cat.tasks.length!==2)
     failures.push("INVALID_CATALOG_CONTRACT");
  else {
    for(const t of cat.tasks) {
      if(!EXPECTED[t.id] || t.source?.sha256!==EXPECTED[t.id])
        failures.push("MISSING_OR_CHANGED_SOURCE_PIN:"+String(t.id));
    }
    if(cat.operations?.new_signatures!==false ||
       cat.operations?.participant_storage!==false ||
       cat.operations?.live_legal_applicability!==false)
      failures.push("UNSAFE_OPERATION_DECLARATION");
  }
  return failures;
}
export async function inspectFederation(target,fetcher=fetch) {
  const base=safeBase(target);
  const checks=[];
  let failures=[];
  const doFetch=async(label,path,init)=>{
    try {
      const r=await fetchWithTimeout(fetcher,base+path,init);
      checks.push({label,http_status:r.status,content_type:r.headers.get("content-type")??null});
      return r;
    } catch(e) {
      const code=e instanceof Error?e.name:"UNKNOWN";
      checks.push({label,state:"UNREACHABLE",error_type:code});
      failures.push(label+":UNREACHABLE");
      return null;
    }
  };
  const html=await doFetch("public_page","/research/academic-federation/");
  if(!html || html.status!==200) failures.push("PUBLIC_PAGE_NOT_SERVING");
  else {
    const txt=await html.text();
    if(!txt.includes('id="main-title"')||!txt.includes("Independent evidence"))
      failures.push("PAGE_CONTENT_INCOMPLETE");
  }
  const catalog=await doFetch("catalog","/api/academic-federation");
  let data=null;
  if(!catalog || catalog.status!==200) failures.push("API_NOT_SERVING");
  else {
    try { data=await catalog.json(); failures.push(...inspectCatalog(data));}
    catch { failures.push("INVALID_API_JSON"); }
  }
  const head=await doFetch("catalog_head","/api/academic-federation",{method:"HEAD"});
  if(!head || head.status!==200) failures.push("HEAD_NOT_SERVING");
  if(data&&inspectCatalog(data).length===0) {
    const selected=data.tasks[0];
    const post=await doFetch("digest_report","/api/academic-federation",{
      method:"POST",headers:{"content-type":"application/json"},
      body:JSON.stringify({
        schema:"csoai.academic-digest-submission/0.1",
        task_id:selected.id,task_sha256:selected.task_sha256,
        observed_sha256:selected.source.sha256,
        provenance_kind:"SELF_REPORTED",
        claims_execution_approval:false,claims_certification:false,
      }),
    });
    if(!post || post.status!==200) failures.push("POST_NOT_SERVING");
    else {
      try {
        const result=await post.json();
        if(result.state!=="REPORTED_HASH_MATCH_NOT_ATTESTED"||
           result.independent_reproduction!==false ||
           result.qualified_human_present!==false ||
           result.operational_authority!==false)
          failures.push("POST_MISSTATES_AUTHORITY");
      } catch {failures.push("POST_INVALID_JSON");}
    }
  }
  const law=await doFetch("regulation_source","/api/regulation");
  let law_meta={as_of:null,scope:"BOUNDED_OFFICIAL_SOURCE_DISCOVERY"};
  if(law&&law.status===200){
    try {
      const j=await law.json();
      law_meta={as_of:j.verified_as_of??null,scope:"CITED_DEADLINE_CONTEXT_NOT_COMPLIANCE"};
    }catch{}
  }
  const report={
    schema:"csoai.academic-federation-health/0.1",
    observed_at:new Date().toISOString(),
    base_url:base,
    state:failures.length?"RELEASE_BLOCKED":"READ_ONLY_SURFACES_RESPONDING",
    checks,
    law_feed:law_meta,
    verified_human_count:null,
    accepted_academic_partnerships:null,
    paid_memberships:null,
    upstream_regulatory_completeness:"NOT_ESTABLISHED",
    new_signed_capsules:0,
    failures,
  };
  return report;
}
if(process.argv[1]&&pathToFileURL(process.argv[1]).href===import.meta.url){
  const target=process.argv.find(a=>a.startsWith("--base="))?.slice(7);
  if(!target){console.error("Usage: node scripts/academic-federation/health.mjs --base=https://councilof.ai");process.exit(2);}
  inspectFederation(target).then(r=>{
    console.log(JSON.stringify(r,null,2));
    process.exitCode=r.failures.length?2:0;
  }).catch(e=>{
    console.error(JSON.stringify({state:"RELEASE_BLOCKED",error:e instanceof Error?e.message:"UNKNOWN"}));
    process.exitCode=2;
  });
}
