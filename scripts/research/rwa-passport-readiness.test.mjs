import test from "node:test";
import assert from "node:assert/strict";
import {safeBase,inspectPublicRwaPassport} from "./rwa-passport-readiness.mjs";
const CAPS=[
 "d8f0057e74e1933176fd50b3804bd402da36f5fa31ace6cd4d3f371470892d2c",
 "5c6ae32706631a1106215a618accdfe5889a6a5384081ec67e3a4c132d3109be",
 "e480f8ae6f93800e576fcff8b4894303d23a81a10808527b17fc44c272fba611"
];
const root="1b9c775b00ad34d9d76d3bc7d5ec5c0d7e54db18529e5552a4c3c614d1bc3c0e";
const validHtml=[
 "<!doctype html>","Historical research · 2 December 2026",
 "Research evidence, not a financial clearance",
 "UNCHECKABLE cross-system reconciliation",
 "not admitted to the official GSPC board","0 real H.I.M. cases",
 ...CAPS,root
].join(" ");
const rwa={schema:"csoai.rwa-evidence/0.1",kind:"preview",card:{preview:true,signature:null},
  regulatory_context:{global_coverage:"UNESTABLISHED",scoped_provisions:417}};
const board={schema:"csoai.gspc-axes/0.5",axes:new Array(34).fill({state:"MEASURED"}),totals:{axes:34}};
const him={schema:"csoai.hitl-companion-state/0.1",execution_authority:false};
function simulator(changes={}){
 const calls=[];
 const fake=async(url,options)=>{
  calls.push({url,method:options.method,credentials:options.credentials,body:options.body});
  const route=new URL(url).pathname;
  if(route==="/research/rwa-evidence-continuity/"){
   return new Response(changes.html??validHtml,{status:changes.pageStatus??200,
     headers:{"content-type":"text/html"}});
  }
  if(route==="/api/rwa/evidence")return Response.json(changes.rwa??rwa,{status:changes.previewStatus??200});
  if(route==="/api/gspc")return Response.json(changes.board??board,{status:changes.gspcStatus??200});
  if(route==="/api/hitl")return Response.json(changes.him??him,{status:changes.himStatus??200});
  throw Error("Unexpected route "+route);
 };
 return {fake,calls};
}
test("all public research-only endpoints pass scoped acceptance but do not certify an asset",async()=>{
 const {fake,calls}=simulator();
 const result=await inspectPublicRwaPassport("https://councilof.ai/",fake);
 assert.equal(result.state,"READ_ONLY_RESEARCH_SURFACES_RESPONDING");
 assert.deepEqual(result.errors,[]);
 assert.equal(result.checks.length,4);
 assert.equal(result.public_passport_is_financial_assurance,false);
 assert.equal(result.independent_human_mandate_verified,false);
 assert.equal(result.actual_scitt_receipt,false);
 assert.equal(result.gspc_research_capsules_admitted_to_board,false);
 assert.equal(result.real_asset_settlement_or_transfer,false);
 assert.ok(calls.every(x=>x.method==="GET"&&x.credentials==="omit"&&x.body===undefined));
});
test("draft or missing website is a blocked release, not live availability",async()=>{
 const {fake}=simulator({pageStatus:404});
 const r=await inspectPublicRwaPassport("https://councilof.ai/",fake);
 assert.equal(r.state,"RELEASE_BLOCKED");
 assert.ok(r.errors.some(x=>x.includes("passport:HTTP_404")));
});
test("an unlabelled report page is not fit for public assurance",async()=>{
 const {fake}=simulator({html:"<html><body>RLUSD portfolio is 100% safe</body></html>"});
 const r=await inspectPublicRwaPassport("https://councilof.ai/",fake);
 assert.ok(r.errors.some(x=>x.includes("passport:REQUIRED_SCOPE_MISSING")));
});
test("cropped native capsule identifiers cannot pass readback",async()=>{
 const {fake}=simulator({html:validHtml.replace(CAPS[1],"invalid")});
 const r=await inspectPublicRwaPassport("https://councilof.ai/",fake);
 assert.ok(r.errors.some(x=>x.includes(CAPS[1].slice(0,30))));
});
test("current-period page must keep explicit not-a-financial-clearance boundary",async()=>{
 const {fake}=simulator({html:validHtml.replace("Research evidence, not a financial clearance","Approved and certified")});
 const r=await inspectPublicRwaPassport("https://councilof.ai/",fake);
 assert.ok(r.errors.some(x=>x.includes("financial clearance")));
});
test("existing RWA free preview must not be paid/signed card",async()=>{
 const {fake}=simulator({rwa:{...rwa,kind:"paid",card:{preview:false,signature:"secret"}}});
 const r=await inspectPublicRwaPassport("https://councilof.ai/",fake);
 assert.ok(r.errors.some(x=>x.includes("WRONG_FREE_PREVIEW_SCOPE")));
 assert.ok(r.errors.some(x=>x.includes("SIGNATURE_OVERCLAIM")));
});
test("false global regulatory clearance must block",async()=>{
 const {fake}=simulator({rwa:{...rwa,regulatory_context:{global_coverage:"ALL_WORLD"}}});
 const r=await inspectPublicRwaPassport("https://councilof.ai/",fake);
 assert.ok(r.errors.some(x=>x.includes("FALSE_GLOBAL_LAW_COVERAGE")));
});
test("a 33-axis board is not the current 34-axis evidence roster",async()=>{
 const {fake}=simulator({board:{schema:"csoai.gspc-axes/0.5",axes:new Array(33).fill({}),totals:{axes:33}}});
 const r=await inspectPublicRwaPassport("https://councilof.ai/",fake);
 assert.ok(r.errors.some(x=>x.includes("WRONG_PUBLIC_AXIS_POPULATION")));
});
test("an unqualified human API cannot claim execution authority",async()=>{
 const {fake}=simulator({him:{schema:"csoai.hitl-companion-state/0.1",execution_authority:true}});
 const r=await inspectPublicRwaPassport("https://councilof.ai/",fake);
 assert.ok(r.errors.some(x=>x.includes("INVALID_PUBLIC_AUTHORITY")));
});
test("rejects unapproved hosts, redirects and user-supplied secrets",()=>{
 for(const base of ["https://example.com/","https://evil.pages.dev/","http://councilof.ai/","https://user:pass@councilof.ai/","https://councilof.ai/private","https://councilof.ai/?session=secret"]){
  assert.throws(()=>safeBase(base),/UNAPPROVED|BASE_MUST/);
 }
});
test("accepts standard production and local dev origins but no arbitrary internet",()=>{
 assert.equal(safeBase("https://councilof.ai/"),"https://councilof.ai");
 assert.equal(safeBase("http://127.0.0.1:8788/"),"http://127.0.0.1:8788");
});
test("unreachable public H.I.M. status is a blocker, not actual human certification",async()=>{
 const {fake}=simulator({himStatus:503});
 const r=await inspectPublicRwaPassport("https://councilof.ai/",fake);
 assert.equal(r.state,"RELEASE_BLOCKED");
 assert.equal(r.independent_human_mandate_verified,false);
});
test("unexpected XML or malformed JSON cannot pass as API health",async()=>{
 const fake=async(url,opts)=>{
  if(new URL(url).pathname==="/research/rwa-evidence-continuity/")
    return new Response(validHtml,{status:200});
  return new Response("<bad-json>",{status:200});
 };
 const r=await inspectPublicRwaPassport("https://councilof.ai/",fake);
 assert.equal(r.state,"RELEASE_BLOCKED");
 assert.ok(r.errors.some(x=>x.includes("UNREACHABLE_OR_INVALID")));
});
