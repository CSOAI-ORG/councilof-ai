import test from "node:test";
import assert from "node:assert/strict";
import {assess,collect,execute} from "./public-proof-readback.mjs";
import {assessFreshness} from "../../scripts/publish-freshness.mjs";
const NOW=Date.parse("2026-12-05T02:10:00Z"),H="a".repeat(64);
function data(){
 return {
  root:{http:200,raw_sha256:H,parsed:{as_of:"2026-11-21T23:11:50Z",card_count:452}},
  feed:{http:200,raw_sha256:H,parsed:"<rss><channel><item><pubDate>Mon, 26 Oct 2026 04:00:00 GMT</pubDate></item></channel></rss>"},
  capsules:{http:200,raw_sha256:H,parsed:{as_of:"2026-11-30T21:12:21Z",n_capsules_total:10629,batches:new Array(12).fill({})}},
  gspc:{http:200,raw_sha256:H,parsed:{schema:"csoai.gspc-axes/0.5",axes:new Array(34).fill({})}},
  regulation:{http:200,raw_sha256:H,parsed:{verified_as_of:"2026-09-12"}},
  hitl:{http:200,raw_sha256:H,parsed:{schema:"csoai.hitl-companion-state/0.1",execution_authority:false}},
 };
}
test("stale root and age-only feed cannot claim canonical source-aware breaches",()=>{
 const r=assess(data(),NOW);
 assert.equal(r.verdict,"HOLD_PUBLICATION_FRESHNESS_OR_SOURCE_SCOPE");
 assert.deepEqual(r.failures,["root:HOLD_STALE","feed:HOLD_SOURCE_PARITY_UNCHECKED"]);
 assert.equal(r.source_status.feed.eligible_source_event_parity_checked,false);
 assert.equal(r.source_status.feed.age_only_exceeds_21d,true);
 assert.equal(r.source_status.root.max_age_hours,72);
 assert.equal(r.source_status.feed.max_age_days,21);
 assert.equal(r.source_status.capsules.n_capsules_total,10629);
});
test("recent root and feed cannot be cleared without eligible-source parity",()=>{
 const d=data();d.root.parsed.as_of="2026-12-05T00:00:00Z";
 d.feed.parsed="<pubDate>Sat, 05 Dec 2026 01:00:00 GMT</pubDate>";
 const r=assess(d,NOW);
 assert.deepEqual(r.failures,["feed:HOLD_SOURCE_PARITY_UNCHECKED"]);
 assert.equal(r.verdict,"HOLD_PUBLICATION_FRESHNESS_OR_SOURCE_SCOPE");
 assert.equal(r.root_and_capsule_signature_verification_performed,false);
 assert.equal(r.independent_model_evaluation_of_all_34_axes,false);
 assert.equal(r.qualified_human_decision_performed,false);
});
test("site can be HTTP 200 with invalid root as-of and must HOLD",()=>{
 const d=data();d.root.parsed.as_of=undefined;
 const r=assess(d,NOW);
 assert.ok(r.failures.includes("root:HOLD_DATE_UNKNOWN_OR_FUTURE"));
});
test("future-dated root timestamp fails rather than claiming future evidence",()=>{
 const d=data();d.root.parsed.as_of="2026-12-05T03:50:00Z";
 assert.ok(assess(d,NOW).failures.includes("root:HOLD_DATE_UNKNOWN_OR_FUTURE"));
});
test("dateless feed fails",()=>{
 const d=data();d.feed.parsed="<rss><item>no dates</item></rss>";
 assert.ok(assess(d,NOW).failures.includes("feed:HOLD_DATE_UNKNOWN_OR_FUTURE"));
});
test("33 instead of 34 axes fails but 34 does not imply real model evaluation",()=>{
 const d=data();d.gspc.parsed.axes.pop();
 const r=assess(d,NOW);
 assert.ok(r.failures.includes("gspc:HOLD_AXIS_ROSTER"));
 assert.equal(r.independent_model_evaluation_of_all_34_axes,false);
});
test("calling a public HITL route cannot create institutional authority",()=>{
 const d=data();d.hitl.parsed.execution_authority=true;
 const r=assess(d,NOW);
 assert.ok(r.failures.includes("hitl:HOLD_UNVERIFIED_EXECUTION_AUTHORITY"));
 assert.equal(r.qualified_human_decision_performed,false);
});
test("missing source is UNAVAILABLE not empty count or success",()=>{
 const d=data();delete d.capsules;
 const r=assess(d,NOW);
 assert.ok(r.failures.includes("capsules:UNAVAILABLE"));
 assert.equal(r.pinned_public_bytes_fingerprint_NOT_SIGNATURE,null);
});
test("reported regulatory verified date is not current global applicability",()=>{
 const r=assess(data(),NOW);
 assert.equal(r.source_status.regulation.verified_as_of,"2026-09-12");
 assert.ok(r.source_status.regulation.age_days>80);
 assert.equal(r.legally_applicable_global_corpus_proven,false);
});
test("same published bytes from two venues may match without creating a signature",()=>{
 const d=data();
 const a=assess(d,NOW),b=assess(d,NOW+1000);
 assert.equal(a.pinned_public_bytes_fingerprint_NOT_SIGNATURE,
              b.pinned_public_bytes_fingerprint_NOT_SIGNATURE);
 assert.equal(a.root_and_capsule_signature_verification_performed,false);
});
test("collect requests exactly six fixed GET endpoints with no credentials",async()=>{
 const seen=[];
 const fetcher=async(url,options)=>{
  seen.push({url,method:options.method,credentials:options.credentials});
  const p=new URL(url).pathname;
  const v=data();
  const by={"/root.json":v.root,"/api/feed.xml":v.feed,
    "/measurement-capsules/v0.2/index.json":v.capsules,
    "/api/gspc":v.gspc,"/api/regulation":v.regulation,"/api/hitl":v.hitl};
  const q=by[p];return new Response(p==="/api/feed.xml"?q.parsed:JSON.stringify(q.parsed),{status:200});
 };
 const result=await execute(fetcher,NOW);
 assert.equal(seen.length,6);
 assert.ok(seen.every(x=>x.url.startsWith("https://councilof.ai/")&&x.method==="GET"&&x.credentials==="omit"));
 assert.equal(result.verdict,"HOLD_PUBLICATION_FRESHNESS_OR_SOURCE_SCOPE");
});
test("HTTP 403 or unavailable endpoint never becomes successful coverage",async()=>{
 const reads=await collect(async()=>new Response("blocked",{status:403}));
 const result=assess(reads,NOW);
 assert.equal(result.failures.length,6);
 assert.equal(result.verdict,"HOLD_PUBLICATION_FRESHNESS_OR_SOURCE_SCOPE");
});

// Distinct from this six-source research receiver: the canonical source-aware policy.
test("publisher source-aware check accepts a quiet old feed matched to inputs",()=>{
 const event=Date.parse("2026-10-26T04:00:34Z");
 const results=assessFreshness({now:NOW,sitemapCount:518,
   feedNewest:event,eligibleSourceNewest:event,rootAsOf:"2026-12-05T00:00:00Z"});
 const feed=results.find(x=>x.msg.startsWith("feed "));
 assert.equal(feed.ok,true);
 assert.match(feed.msg,/QUIET, SOURCE-MATCHED/);
});
test("publisher source-aware check rejects a feed missing newer input events",()=>{
 const results=assessFreshness({now:NOW,sitemapCount:518,
   feedNewest:Date.parse("2026-10-26T04:00:34Z"),
   eligibleSourceNewest:Date.parse("2026-12-04T04:00:34Z"),
   rootAsOf:"2026-12-05T00:00:00Z"});
 assert.ok(results.some(x=>!x.ok&&x.msg.includes("missed newer eligible source event")));
});
