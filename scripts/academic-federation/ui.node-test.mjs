import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { JSDOM } from "jsdom";

const html = readFileSync(new URL("../../public/research/academic-federation/index.html", import.meta.url), "utf8");
const sha1="180a16f838f33372e1e6345fb272d7b3427a55dacee5571c34a6947a116cc6b6";
const sha2="13c47824d9865f2beaa12e01e343834bfd399636cb1d7e06c7bbd0c5801e9159";
const catalog={
  schema:"csoai.academic-federation/0.1",
  state:"PUBLIC_RESEARCH_ONLY",
  tasks:[
    {id:"a2a-33-batch",gspc_axis:"continuity",
     task_sha256:"9f7d5a50e610941e29a73f2cb0e8c92d089833699672ab00a89bb5cd31824fa2",
     regulatory_mode:"NO_LEGAL_CLAIM",
     source:{url:"https://councilof.ai/measurement-capsules/v0.2/a2a_card/record.json",
             sha256:sha1,captured_at:"2026-11-30T06:03:00Z"},
     receiver_result:"REPRODUCED_SOURCE_ONLY",
     task_json:"https://github.com/CSOAI-ORG/councilof-ai/blob/master/example.json"},
    {id:"uk-legislation-source",gspc_axis:"regulatory-framework",
     task_sha256:"3012e08acb650869b706592499837cab02eea8e4a6c7339995c318f53eec713a",
     regulatory_mode:"AS_OF_REVIEW_REQUIRED",
     source:{url:"https://www.legislation.gov.uk/ukpga/2018/12/section/1/data.xml",
             sha256:sha2,captured_at:"2026-11-30T06:03:00Z"},
     receiver_result:"HOLD_QUALIFIED_LEGAL_REVIEW",
     task_json:"https://github.com/CSOAI-ORG/councilof-ai/blob/master/legal.json"}
  ]
};
const flush=()=>new Promise(resolve=>setTimeout(resolve,30));
function openPage(fetchImpl) {
  const dom = new JSDOM(html,{
    url:"https://councilof.ai/research/academic-federation/",
    runScripts:"dangerously",pretendToBeVisual:true,
    beforeParse(window){window.fetch=fetchImpl;},
  });
  return dom;
}
test("page contains plain public routes, no registration or data uploads",()=>{
  assert.match(html,/<h1[^>]+>/);
  assert.match(html,/GitHub/);
  assert.match(html,/terms/i);
  assert.match(html,/qualified human/i);
  assert.doesNotMatch(html,/<input[^>]+type=['"]?file/);
  assert.doesNotMatch(html,/<script[^>]+src=/);
  assert.doesNotMatch(html,/localStorage|sessionStorage|document\.cookie/);
  assert.doesNotMatch(html,/form[^>]+action=['"]?mailto/);
});
test("landing page renders both actual source pins and current feed freshness disclaimers",async()=>{
  const urls=[];
  const dom=openPage((url,init)=>{
    urls.push(String(url));
    if(url==="/api/academic-federation") return Promise.resolve({ok:true,json:async()=>catalog});
    if(url==="/api/regulation") return Promise.resolve({ok:true,json:async()=>({verified_as_of:"2026-09-12"})});
    throw new Error("Unexpected request");
  });
  await flush();
  const doc=dom.window.document;
  assert.equal(doc.querySelectorAll("#task-list article").length,2);
  assert.match(doc.getElementById("api-status").textContent,/two pinned/i);
  assert.match(doc.getElementById("law-status").textContent,/2026-09-12/);
  assert.match(doc.querySelector("#task-list").textContent,new RegExp(sha1));
  assert.match(doc.querySelector("#task-list").textContent,new RegExp(sha2));
  assert.deepEqual(urls.sort(),["/api/academic-federation","/api/regulation"].sort());
  dom.window.close();
});
test("client submits only an allowed research claim, never identity or approval",async()=>{
  let posted=null;
  const dom=openPage((url,init)=>{
    if(url==="/api/academic-federation" && init?.method==="POST"){
      posted=JSON.parse(init.body);
      return Promise.resolve({json:async()=>({state:"REPORTED_HASH_MATCH_NOT_ATTESTED",next:"Outside replay needed"})});
    }
    if(url==="/api/academic-federation") return Promise.resolve({ok:true,json:async()=>catalog});
    if(url==="/api/regulation") return Promise.resolve({ok:false});
    throw Error("Unexpected endpoint");
  });
  await flush();
  const doc=dom.window.document;
  doc.getElementById("sha").value=sha1;
  doc.getElementById("digest-form").dispatchEvent(new dom.window.Event("submit",{bubbles:true,cancelable:true}));
  await flush();
  assert.equal(posted.schema,"csoai.academic-digest-submission/0.1");
  assert.equal(posted.observed_sha256,sha1);
  assert.equal(posted.claims_execution_approval,false);
  assert.equal(posted.claims_certification,false);
  assert.deepEqual(Object.keys(posted).sort(),[
     "claims_certification","claims_execution_approval","observed_sha256",
     "provenance_kind","schema","task_id","task_sha256"
  ].sort());
  assert.match(doc.getElementById("result").textContent,/No independent attestation/);
  assert.match(doc.getElementById("law-status").textContent,/unavailable/i);
  dom.window.close();
});
test("site gracefully fails when public API is missing; GitHub fallback remains",async()=>{
  const dom=openPage(()=>Promise.reject(Error("offline")));
  await flush();
  const doc=dom.window.document;
  assert.match(doc.getElementById("api-status").textContent,/unavailable/i);
  assert.equal(doc.getElementById("check-btn").disabled,true);
  assert.ok(doc.querySelector('a[href*="/issues/5155"]'));
  dom.window.close();
});
