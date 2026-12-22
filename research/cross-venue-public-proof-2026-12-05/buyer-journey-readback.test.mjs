import test from "node:test";
import assert from "node:assert/strict";
import {ROUTES,collect,assess,execute} from "./buyer-journey-readback.mjs";
const NOW=Date.parse("2026-12-10T00:30:00Z"),ISO=new Date(NOW).toISOString();
const HASH="11".repeat(32);
const H="a".repeat(64);
const json=(body,status=200,headers={})=>({status,body,content_type:"application/json",sha256:H,bytes:60,...headers});
const html=body=>({status:200,body,content_type:"text/html",sha256:H,bytes:60});
function cases(){
 const c={};
 for(const route of ROUTES){
   if(route.kind==="html")c[route.id]=html(
      route.id==="pilot"?"<a href='/contact/?arm=pilot'>Contact us</a>":"<html><body>Contact</body></html>");
 }
 c.catalogue={status:308,body:null,location:"/products/",sha256:H,bytes:0};
 c.gspc=json({schema:"csoai.gspc-axes/0.5",axes:Array.from({length:34},()=>({}))});
 c.root=json({kind:"csoai.public-root/v1",as_of:ISO,card_count:1,card_sha256:[HASH],merkle_root:H});
 c.proof=json({kind:"inclusion",sha256:HASH,index:0,merkle_root:H,card_count:1,as_of:ISO});
 c.capsules=json({schema:"csoai.measurement-capsule-index/0.3",as_of:ISO,n_capsules_total:10629,pending_source:[]});
 c.hitl=json({schema:"csoai.hitl-companion-state/0.1"});
 for(const id of ["article-50","article-53","dora","cra"]){
   c["preview-"+id]=json({schema:"csoai.evidence-bundle/0.1",kind:"preview",obligation:{id},
     relevant_signed_cards:19,freshness:{relevant_card_count:19,returned_card_count:19,
       card_list_truncated:false,newest_relevant_card_as_of:ISO}});
 }
 c.paid=json({x402Version:2,accepts:[{scheme:"exact"}]},402);
 return c;
}
test("all public GET preconditions passing never proves a paid customer or human decision",()=>{
 const x=assess(cases(),NOW);
 assert.equal(x.issues.length,0);
 assert.equal(x.verdict,"PRECHECK_ONLY_PAYMENT_AND_HUMAN_EFFECT_UNTESTED");
 assert.equal(x.real_customer_acceptance,false);
 assert.equal(x.paid_transaction_performed,false);
 assert.equal(x.states.proof.state,"ASSERTED_PROOF_PARITY_ONLY_NOT_VERIFIED");
 assert.equal(x.states.hitl.state,"PUBLIC_STATUS_NOT_QUALIFIED_HUMAN_AUTHORITY");
});
test("stale public root is HOLD even if signed assertion shape is valid",()=>{
 const c=cases();c.root.body.as_of="2026-11-21T23:11:50Z";
 const x=assess(c,NOW);
 assert.equal(x.states.root.state,"HOLD_ROOT_STALE");
 assert.equal(x.verdict,"HOLD_BUYER_ACCEPTANCE_PRECONDITIONS");
});
test("broken catalogue 404 is customer conversion HOLD",()=>{
 const c=cases();c.catalogue={status:404,body:"not found"};
 const x=assess(c,NOW);
 assert.equal(x.states.catalogue.state,"HOLD_CATALOGUE_BROKEN");
});
test("approved permanent catalogue redirect accepted but third-party URL not",()=>{
 const c=cases();c.catalogue.location="https://elsewhere.test/products";
 assert.equal(assess(c,NOW).states.catalogue.state,"HOLD_CATALOGUE_BROKEN");
});
test("unapproved recurring 30-claim promise is HOLD",()=>{
 const c=cases();c.membership.body="reviews up to thirty claims monthly";
 assert.equal(assess(c,NOW).states.membership.state,"HOLD_UNAPPROVED_RECURRING_CLAIM_CAP");
});
test("pilot without contact enquiry path is HOLD",()=>{
 const c=cases();c.pilot.body="<html>No link</html>";
 assert.equal(assess(c,NOW).states.pilot.state,"HOLD_PILOT_CONTACT_LINK_MISSING");
});
test("GSPC axis roster not enough to claim model measurements",()=>{
 const x=assess(cases(),NOW);
 assert.equal(x.states.gspc.state,"DECLARED_AXES_NOT_INDEPENDENT_MODEL_REPLAY");
 assert.equal(x.legal_certification_or_endorsement,false);
});
test("incomplete board roster refuses",()=>{
 const c=cases();c.gspc.body.axes.pop();
 assert.equal(assess(c,NOW).states.gspc.state,"HOLD_BOARD_SCHEMA_OR_AXES");
});
test("truncated free preview is allowed only when explicitly labelled and dated",()=>{
 const c=cases();c["preview-dora"].body.freshness.returned_card_count=4;
 c["preview-dora"].body.freshness.card_list_truncated=true;
 assert.equal(assess(c,NOW).states["preview-dora"].state,"RELEVANT_CARD_DATES_WITHIN_14D_NOT_COMPLIANCE");
 assert.equal(assess(c,NOW).states["preview-dora"].truncated,true);
});
test("preview declaring mismatched relevant-card counts fails",()=>{
 const c=cases();c["preview-cra"].body.freshness.relevant_card_count=18;
 assert.equal(assess(c,NOW).states["preview-cra"].state,"HOLD_PREVIEW_SHAPE_OR_UNAVAILABLE");
});
test("older Article 50 evidence fails even if free endpoint is 200",()=>{
 const c=cases();c["preview-article-50"].body.freshness.newest_relevant_card_as_of="2026-11-02T13:39:46Z";
 assert.equal(assess(c,NOW).states["preview-article-50"].state,"HOLD_RELEVANT_CARDS_OLDER_THAN_14D");
});
test("unreadable or future preview date is HOLD",()=>{
 const c=cases();delete c["preview-dora"].body.freshness.newest_relevant_card_as_of;
 assert.equal(assess(c,NOW).states["preview-dora"].state,"HOLD_PREVIEW_SOURCE_DATE_UNKNOWN");
});
test("a paid 200 without a settled payment is not an accepted challenge",()=>{
 const c=cases();c.paid.status=200;
 assert.equal(assess(c,NOW).states.paid.state,"HOLD_MISSING_OR_UNEXPECTED_PAYMENT_CHALLENGE");
});
test("402 without terms cannot be reported as valid x402 offer",()=>{
 const c=cases();c.paid.body.accepts=[];
 assert.equal(assess(c,NOW).states.paid.state,"HOLD_MISSING_OR_UNEXPECTED_PAYMENT_CHALLENGE");
});
test("unqualified human status cannot become observed permission",()=>{
 const c=cases();c.hitl.body={schema:"bad"};
 assert.equal(assess(c,NOW).states.hitl.state,"HOLD_HITL_STATUS_UNAVAILABLE");
});
test("proof claimed by server must at least match root-supplied card position",()=>{
 const c=cases();c.proof.body.sha256="33".repeat(32);
 assert.equal(assess(c,NOW).states.proof.state,"HOLD_PROOF_MISSING_OR_MISMATCH");
});
test("root with count-list mismatch cannot make a proof appear valid",()=>{
 const c=cases();c.root.body.card_count=2;
 assert.equal(assess(c,NOW).states.root.state,"HOLD_ROOT_SHAPE_OR_UNAVAILABLE");
 assert.equal(assess(c,NOW).states.proof.state,"HOLD_PROOF_MISSING_OR_MISMATCH");
});
test("live collection issues only fixed bounded unauthenticated GET calls and one proof",async()=>{
 const seen=[];
 const synthetic=cases();
 const responses={
   "/":new Response(synthetic.home.body,{headers:{"content-type":"text/html"}}),
   "/products/":new Response(synthetic.products.body,{headers:{"content-type":"text/html"}}),
   "/catalogue":new Response(null,{status:308,headers:{location:"/products/"}})
 };
 const fetcher=async(url,options)=>{
   seen.push({url,method:options.method,credentials:options.credentials,redirect:options.redirect});
   const q=url.slice("https://councilof.ai".length);
   if(responses[q])return responses[q].clone();
   if(q.startsWith("/api/proof?sha="))return Response.json(synthetic.proof.body);
   const route=ROUTES.find(r=>r.path===q);
   if(!route)throw Error("UNEXPECTED_URL");
   const x=synthetic[route.id];
   return route.kind==="html"?new Response(x.body,{headers:{"content-type":"text/html"}}):
     Response.json(x.body,{status:x.status});
 };
 const report=await execute(fetcher,NOW);
 assert.equal(seen.length,ROUTES.length+1);
 assert.ok(seen.every(c=>c.method==="GET"&&c.credentials==="omit"&&c.redirect==="manual"&&
   c.url.startsWith("https://councilof.ai/")));
 assert.equal(report.issues.length,0);
});
test("size-bound refusal doesn't expose unbounded payload bytes",async()=>{
 const huge="x".repeat(1251000);
 const fetcher=async()=>new Response(huge);
 const result=await collect(fetcher);
 assert.equal(result.root.reason_code,"SOURCE_SIZE_BOUND");
 assert.equal(result.proof.reason_code,"NO_QUALIFIED_ROOT_LEAF");
});
test("transport failures are UNAVAILABLE, never considered empty accepted data",async()=>{
 const result=await execute(async()=>{throw Error("offline")},NOW);
 assert.ok(result.issues.length>10);
 assert.equal(result.states.home.state,"UNAVAILABLE");
 assert.equal(result.no_external_mutation,true);
});
