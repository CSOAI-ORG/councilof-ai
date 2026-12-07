import test from 'node:test';
import assert from 'node:assert/strict';
import { boundedRegulationRead } from './reg-watch-policy.mjs';

const url='https://www.legislation.gov.uk/ukpga/2018/12/data.xml';
test('complete response and metadata preserved, including split UTF-8', async()=>{
 const raw=new TextEncoder().encode('<doc>é</doc>');
 const body=new ReadableStream({start(c){c.enqueue(raw.slice(0,6));c.enqueue(raw.slice(6));c.close()}});
 const result=await boundedRegulationRead(url,{fetcher:async(u,o)=>{
  assert.equal(u,url);assert.equal(o.redirect,'follow');return new Response(body,{headers:{'last-modified':'example','etag':'"x"'}})
 }});
 assert.equal(result.body,'<doc>é</doc>');assert.equal(result.lastMod,'example');assert.equal(result.etag,'"x"');assert.equal(result.status,200);
});
test('unresponsive connection and late completion are bounded',async()=>{
 let signal;
 await assert.rejects(boundedRegulationRead(url,{deadlineMs:25,fetcher:(_u,o)=>{signal=o.signal;return new Promise(()=>{})}}),/SOURCE_DEADLINE/);
 assert.equal(signal.aborted,true);
});
test('stalled response body with uncooperative cancellation is bounded',async()=>{
 const body=new ReadableStream({pull(){return new Promise(()=>{})},cancel(){return new Promise(()=>{})}});
 await assert.rejects(boundedRegulationRead(url,{deadlineMs:25,fetcher:async()=>new Response(body)}),/SOURCE_DEADLINE/);
});
test('oversized body is refused without waiting for cancellation',async()=>{
 const body=new ReadableStream({start(c){c.enqueue(new Uint8Array(9))},cancel(){return new Promise(()=>{})}});
 await assert.rejects(boundedRegulationRead(url,{maxBytes:8,deadlineMs:100,fetcher:async()=>new Response(body)}),/SOURCE_SIZE/);
});
test('oversized advertised content is rejected before reading',async()=>{
 const body=new ReadableStream({pull(){return new Promise(()=>{})}});
 await assert.rejects(boundedRegulationRead(url,{maxBytes:8,deadlineMs:100,fetcher:async()=>new Response(body,{headers:{'content-length':'9'}})}),/SOURCE_SIZE/);
});
test('invalid bounds rejected before network',async()=>{
 for(const opts of [{deadlineMs:0},{maxBytes:-1},{deadlineMs:1000000},{maxBytes:1000000000}]){
  await assert.rejects(boundedRegulationRead(url,{...opts,fetcher:()=>assert.fail('network attempted')}),/SOURCE_LIMIT/);
 }
});
test('late response is cancelled rather than accepted after timeout',async()=>{
 let resolveFetch, cancelled=false;
 const pending=new Promise(resolve=>{resolveFetch=resolve});
 await assert.rejects(boundedRegulationRead(url,{deadlineMs:25,fetcher:()=>pending}),/SOURCE_DEADLINE/);
 const body=new ReadableStream({cancel(){cancelled=true}});
 resolveFetch(new Response(body));
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(cancelled,true);
});
test('decoding matches legacy Response.text for BOM and invalid UTF-8',async()=>{
 const bytes=Uint8Array.from([239,187,191,65,255,66]);
 const expected=await new Response(bytes).text();
 const actual=await boundedRegulationRead(url,{fetcher:async()=>new Response(bytes)});
 assert.equal(actual.body,expected);
});

import { createHash } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, mkdirSync, copyFileSync, writeFileSync, readFileSync, readdirSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

test('confirmed UK event resolves both source captures across independent runs', t => {
  const root = mkdtempSync(join(tmpdir(), 'reg-watch-captures-'));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  const scripts = join(root, 'scripts');
  mkdirSync(scripts);
  for (const name of ['reg-watch.mjs', 'reg-watch-policy.mjs','reg-watch-verify-uk.mjs']) {
    copyFileSync(new URL(name, import.meta.url), join(scripts,name));
  }
  mkdirSync(join(root, 'public/interop'), { recursive: true });
  writeFileSync(join(root,'public/interop/frozen-provision-hashes.json'),
    JSON.stringify({ anchors: { '32016R0679:1': 'fixture' }, provisions: 1 }));
  const preload = join(root,'fetch.mjs');
  writeFileSync(preload, `
    import { readFileSync } from 'node:fs';
    globalThis.fetch = async url => {
      if (String(url) !== process.env.FIXTURE_URL) return new Response('unavailable', {status:503});
      const r = new Response(readFileSync(process.env.FIXTURE_BODY), {headers:{'last-modified':process.env.FIXTURE_DATE}});
      Object.defineProperty(r,'url',{value:String(url)});
      return r;
    };`);
  const stateFile = join(root,'reg-watch-state.json');
  const state = () => JSON.parse(readFileSync(stateFile));
  const read = (id, body, date, retain=true) => {
    const path = join(root,'input');
    writeFileSync(path,body);
    const proc = spawnSync(process.execPath,['--import',preload,join(scripts,'reg-watch.mjs')],{
      encoding:'utf8', env:{...process.env,GITHUB_OUTPUT:'', FIXTURE_URL:url, FIXTURE_BODY:path,
        FIXTURE_DATE:date, REG_WATCH_UK_BYTES:retain?join(root,id):'', REG_WATCH_UK_ARTIFACT:id}
    });
    assert.equal(proc.signal,null);
    assert.ok([0,2].includes(proc.status),proc.stderr);
    return proc.status;
  };
  // A BOM and an invalid UTF-8 sequence distinguish original bytes from re-encoded text.
  const before = Buffer.from([239,187,191,60,97,62,255]);
  const after = Buffer.from('<b>new wording</b>');
  const earlier='Tue, 01 Dec 2026 00:00:00 GMT', later='Wed, 02 Dec 2026 00:00:00 GMT';
  assert.equal(read('uk-dpa-source-1-1',before,earlier),0);
  assert.equal(read('uk-dpa-source-2-1',after,later),0);
  const pending=state();
  assert.equal(pending.instruments['uk-dpa-2018'].source_capture.artifact,'uk-dpa-source-1-1');
  // Age the pending fixture without spending ten minutes of wall time.
  pending.instruments['uk-dpa-2018'].pending_first_seen='2000-01-01T00:00:00Z';
  writeFileSync(stateFile,JSON.stringify(pending));
  assert.equal(read('uk-dpa-source-3-1',after,later),2);
  const events = join(root,'reg-watch-events');
  const [file] = readdirSync(events);
  const event = JSON.parse(readFileSync(join(events,file)));
  for (const [side,artifact,bytes] of [['previous','uk-dpa-source-1-1',before],['current','uk-dpa-source-3-1',after]]) {
    const c=event.source_captures[side];
    assert.equal(c.artifact,artifact);
    assert.equal(c.url,url);
    assert.equal(c.bytes,bytes.length);
    assert.equal(c.raw_sha256,createHash('sha256').update(bytes).digest('hex'));
    assert.equal(c.fingerprint_sha256,event[side].body_sha256);
    assert.deepEqual(readFileSync(join(root,artifact,c.raw_sha256)),bytes);
    assert.deepEqual(JSON.parse(readFileSync(join(root,artifact,'uk-dpa-2018.json'))),c);
  }
  const verifyPair = () => spawnSync(process.execPath,[join(scripts,'reg-watch-verify-uk.mjs'),join(events,file),root]);
  assert.equal(verifyPair().status,0);
  const saved = event.source_captures.previous;
  writeFileSync(join(root,saved.artifact,saved.raw_sha256),Buffer.alloc(before.length));
  assert.equal(verifyPair().status,1);
  assert.equal(read('local',after,later,false),0);
  assert.equal(state().instruments['uk-dpa-2018'].source_capture,null);
  // Legacy state has no original bytes. Confirmation must leave that side explicitly unknown.
  const legacy=state();
  delete legacy.instruments['uk-dpa-2018'].source_capture;
  writeFileSync(stateFile,JSON.stringify(legacy));
  assert.equal(read('uk-dpa-source-4-1',before,earlier),0);
  const again=state();
  again.instruments['uk-dpa-2018'].pending_first_seen='2000-01-01T00:00:00Z';
  writeFileSync(stateFile,JSON.stringify(again));
  assert.equal(read('uk-dpa-source-5-1',before,earlier),2);
  assert.equal(JSON.parse(readFileSync(join(events,file))).source_captures.previous,null);
  assert.equal(verifyPair().status,1);
});
