import assert from "node:assert/strict";
import test from "node:test";
import { readFileSync } from "node:fs";
import { readMeokInbox } from "./meok-inbox-core.mjs";
const checkpoint=process.env.MEOK_TEST_CHECKPOINT
  ? JSON.parse(readFileSync(process.env.MEOK_TEST_CHECKPOINT,"utf8"))
  : {last:{observation_utc:"2026-12-03T06:00:00.000Z"},entries:Array.from({length:12},(_,i)=>({
      key:`example-${i}:C-2026-1203-${i}`,axis:`example-${i}`,correction:`C-2026-1203-${i}`,
      version:i+1,revisionSha256:i.toString(16).padStart(64,"0"),queue:"HUMAN_REVIEW_REQUIRED",
  }))};
const now=Date.parse(checkpoint.last.observation_utc)+60000;
const token="sandbox-test-token";
const request=(given,method="GET")=>new Request("https://stage.council.test/api/hitl/meok-inbox",{method,headers:given?{"x-meok-inbox-token":given}:{}});
const bundle={schema:"meok.staff-holds/0.1",observedAt:checkpoint.last.observation_utc,holds:checkpoint.entries.map(x=>({axis:x.axis,correction:x.correction,version:x.version,fingerprint:x.revisionSha256,mode:x.queue,debug:"never expose"}))};
const source=payload=>({fetch:async r=>{
  assert.equal(r.url,"https://meok-inbox.internal/staff/holds");
  assert.equal(r.headers.get("x-meok-inbox-token"),null);
  return Response.json(payload);
}});
const env={MEOK_INBOX_READ_TOKEN:token,MEOK_INBOX:source(bundle)};
test("unauthenticated and wrong token do not reach upstream",async()=>{
  let accesses=0;
  const e={...env,MEOK_INBOX:{fetch:()=>{accesses++;}}};
  for(const bad of [undefined,"wrong"]){
    const r=await readMeokInbox(request(bad),e,now);
    assert.equal(r.status,401);
    assert.equal(r.headers.get("access-control-allow-origin"),null);
  }
  assert.equal(accesses,0);
});
test("maps all 12 checkpoint rows and strips non-contract fields",async()=>{
  const r=await readMeokInbox(request(token),env,now);
  assert.equal(r.status,200);
  assert.equal(r.headers.get("cache-control"),"private, no-store");
  const d=await r.json();
  assert.equal(d.holds.length,12);
  for(const h of d.holds){
    const e=checkpoint.entries.find(x=>x.key===h.id);
    assert.equal(h.fingerprint,e.revisionSha256);
    assert.equal(h.version,e.version);
    assert.equal(h.correction,e.correction);
    assert.equal(h.debug,undefined);
    assert.equal(h.mode,"HUMAN_REVIEW_REQUIRED");
  }
});
test("unconnected service gives 503; no empty queue claim",async()=>{
  const r=await readMeokInbox(request(token),{MEOK_INBOX_READ_TOKEN:token},now);
  assert.equal(r.status,503);
  assert.deepEqual(await r.json(),{status:"SOURCE_NOT_CONNECTED"});
});
test("stale snapshot, bad fingerprint or duplicate returns no rows",async()=>{
  for (const b of [{...bundle,observedAt:new Date(now-36*60000).toISOString()},{...bundle,holds:[{...bundle.holds[0],fingerprint:"oops"}]},{...bundle,holds:[bundle.holds[0],bundle.holds[0]]}]){
    const r=await readMeokInbox(request(token),{...env,MEOK_INBOX:source(b)},now);
    assert.equal(r.status,502);
    assert.deepEqual(await r.json(),{status:"SOURCE_UNAVAILABLE"});
  }
});
test("source withdrawal remains held for review",async()=>{
  const r=await readMeokInbox(request(token),{...env,MEOK_INBOX:source({...bundle,holds:[{...bundle.holds[0],mode:"SOURCE_NO_LONGER_LISTS_HOLD_REVIEW_REQUIRED"}]})},now);
  assert.equal((await r.json()).holds[0].mode,"SOURCE_NO_LONGER_LISTS_HOLD_REVIEW_REQUIRED");
});
test("even authorised POST is rejected",async()=>assert.equal((await readMeokInbox(request(token,"POST"),env,now)).status,405));
