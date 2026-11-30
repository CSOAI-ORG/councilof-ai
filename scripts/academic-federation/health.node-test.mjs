import test from "node:test";
import assert from "node:assert/strict";
import { inspectFederation } from "./health.mjs";
const expected={
  "a2a-33-batch":"180a16f838f33372e1e6345fb272d7b3427a55dacee5571c34a6947a116cc6b6",
  "uk-legislation-source":"13c47824d9865f2beaa12e01e343834bfd399636cb1d7e06c7bbd0c5801e9159",
};
function catalog(){
 return {
  schema:"csoai.academic-federation/0.1",
  state:"PUBLIC_RESEARCH_ONLY",
  tasks:Object.entries(expected).map(([id,hash])=>({
    id,task_sha256:"a".repeat(64),
    source:{sha256:hash}
  })),
  operations:{new_signatures:false,participant_storage:false,live_legal_applicability:false}
 };
}
function mock(changes={}){
 const calls=[];
 const fn=async(input,init)=>{
  const u=new URL(input);
  calls.push({path:u.pathname,method:init?.method??"GET"});
  if(u.pathname==="/research/academic-federation/")
    return new Response('<h1 id="main-title">Independent evidence</h1>',{status:changes.htmlStatus??200,headers:{"content-type":"text/html"}});
  if(u.pathname==="/api/academic-federation"&&init?.method==="HEAD")
    return new Response(null,{status:200});
  if(u.pathname==="/api/academic-federation"&&init?.method==="POST")
    return Response.json(changes.post??{
      state:"REPORTED_HASH_MATCH_NOT_ATTESTED",
      independent_reproduction:false,qualified_human_present:false,operational_authority:false,
    });
  if(u.pathname==="/api/academic-federation")
    return Response.json(changes.catalog??catalog(),{status:changes.apiStatus??200});
  if(u.pathname==="/api/regulation")
    return Response.json({verified_as_of:"2026-09-12"});
  throw Error("Unexpected URL "+u.pathname);
 };
 return {fn,calls};
}
test("does not allow arbitrary internet or credentials",async()=>{
 for(const url of ["https://evil.example/","http://councilof.ai/","https://user:pass@councilof.ai/","https://councilof.ai/other","http://10.0.0.1/"]){
  await assert.rejects(inspectFederation(url,()=>{throw Error("should not fetch")}),/UNAPPROVED|REQUIRE_ORIGIN/);
 }
});
test("checks complete public no-write service without inferring humans or clients",async()=>{
 const {fn,calls}=mock();
 const out=await inspectFederation("https://councilof.ai/",fn);
 assert.equal(out.state,"READ_ONLY_SURFACES_RESPONDING");
 assert.equal(out.failures.length,0);
 assert.equal(out.law_feed.as_of,"2026-09-12");
 assert.equal(out.upstream_regulatory_completeness,"NOT_ESTABLISHED");
 assert.equal(out.verified_human_count,null);
 assert.equal(out.new_signed_capsules,0);
 assert.equal(calls.length,5);
 assert.equal(calls.filter(x=>x.method==="POST").length,1);
});
test("detects missing API on production even while page renders",async()=>{
 const {fn}=mock({apiStatus:404});
 const out=await inspectFederation("https://councilof.ai/",fn);
 assert.equal(out.state,"RELEASE_BLOCKED");
 assert.ok(out.failures.includes("API_NOT_SERVING"));
});
test("refuses malicious or stale catalog pin drift",async()=>{
 const bad=catalog();bad.tasks[0].source.sha256="b".repeat(64);
 const out=await inspectFederation("https://councilof.ai/",mock({catalog:bad}).fn);
 assert.ok(out.failures.some(x=>x.includes("CHANGED_SOURCE_PIN")));
});
test("refuses server claiming independent human approval",async()=>{
 const fake={state:"REPORTED_HASH_MATCH_NOT_ATTESTED",independent_reproduction:true,qualified_human_present:true,operational_authority:true};
 const out=await inspectFederation("https://councilof.ai/",mock({post:fake}).fn);
 assert.ok(out.failures.includes("POST_MISSTATES_AUTHORITY"));
});
test("refuses missing research page",async()=>{
 const out=await inspectFederation("https://councilof.ai/",mock({htmlStatus:404}).fn);
 assert.ok(out.failures.includes("PUBLIC_PAGE_NOT_SERVING"));
});
test("does not silently call source freshness a current legal determination",async()=>{
 const out=await inspectFederation("https://councilof.ai/",mock().fn);
 assert.equal(out.law_feed.scope,"CITED_DEADLINE_CONTEXT_NOT_COMPLIANCE");
});
