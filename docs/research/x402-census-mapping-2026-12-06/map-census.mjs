// Offline replay of the pinned author's archive and Council's pinned capture reader.
import assert from 'node:assert/strict';
import { createHash, createPublicKey, verify } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const [sourceDir, observerPath, supplementPath] = process.argv.slice(2);
if (!sourceDir || !observerPath || !supplementPath) {
  throw new Error('Usage: node map-census.mjs AUTHOR_FILES OBSERVE_HTTP_MODULE SYNTHETIC_EXAMPLE');
}
const sha = b => createHash('sha256').update(b).digest('hex');
const pins = {
  'observation.json': '1ff4ad46d1b98bc127169e12d79ca88736ad251aa4d35004ede4a026062329e1',
  'signature.json': 'd2929168a5a3d74ea03ed08ffa57e56bf8e7e8079c7095b2837532c9f4ca5223',
  'index-pubkey.json': 'b16cf8787e9b6e5f78b09c311985bd07a015a894913f1a76175b18eaed99de29',
  'targets.json': 'b449e0099bec6702bafe4f9b5346c46425ed72d7fddc951a4432c9a8ede2150f',
  'preflight.py': '2e9374647d59855e98fcc7d7cffd794c8151f447f18f852696c7b30401c2f504',
  'snapshot.py': '07b9e0819d04e66e6ce1a5127d1fbd4383f2d6982f4e65eb0f78f79e82c96d89',
};
const files = {};
for (const [name, digest] of Object.entries(pins)) {
  const bytes = await readFile(join(sourceDir, name));
  assert.equal(sha(bytes), digest, name);
  files[name] = bytes;
}
const archive = JSON.parse(files['observation.json']);
const sig = JSON.parse(files['signature.json']);
const pub = JSON.parse(files['index-pubkey.json']);
assert.equal(sig.public_key_hex, pub.public_key_hex);
assert.equal(sig.key_id, pub.key_id);
assert.equal(sig.algorithm, 'Ed25519');
assert.equal(sig.payload_bytes, files['observation.json'].length);
assert.equal(sig.payload_sha256, pins['observation.json']);
const key = createPublicKey({format:'jwk',key:{kty:'OKP',crv:'Ed25519',x:Buffer.from(pub.public_key_hex,'hex').toString('base64url')}});
assert(verify(null, files['observation.json'], key, Buffer.from(sig.signature_hex, 'hex')));
const oneByteChange = Buffer.concat([files['observation.json'], Buffer.from(' ')]);
assert.equal(verify(null, oneByteChange, key, Buffer.from(sig.signature_hex,'hex')), false);
const {manifest, observations:rows} = archive;
assert.equal(manifest.target_list_sha256, pins['targets.json']);
assert.equal(manifest.method_sha256, pins['preflight.py']);
assert.equal(manifest.snapshot_script_sha256, pins['snapshot.py']);
const targets = JSON.parse(files['targets.json']).targets;
const asPairs = rr => rr.map(r=>JSON.stringify([r.host,r.url])).sort();
assert.deepEqual(asPairs(rows), asPairs(targets));
const population = targets.map(r=>r.url);
assert.equal(new Set(population).size, rows.length);
assert.equal(new Set(rows.map(r=>r.host)).size, rows.length);
const tally = values => Object.fromEntries([...values.reduce((m,k)=>m.set(k,(m.get(k)??0)+1),new Map())].sort(([a],[b])=>String(a).localeCompare(String(b),'en')));
const native = tally(rows.map(r=>r.verdict));
assert.deepEqual(native,manifest.verdicts);
const ok = rows.filter(r=>r.verdict==='OK');
const v1WithinOK=tally(ok.map(r=>r.v1));
const statusCounts=tally(rows.map(r=>r.probe.get_status??'unknown'));
const non402=rows.filter(r=>r.verdict==='NO_402');
const native404=non402.filter(r=>r.notes.some(n=>/^HTTP 404\b/.test(n))).length;
const non402OrUnreachable=non402.length+native.UNREACHABLE;
const signedTraceGroups=tally(rows.map(r=>JSON.stringify([r.probe.verb,r.probe.attempts,r.probe.requests])));
for (const row of rows) {
  const fields=['host','notes','probe','url','v1','v1_notes','verdict',...(row.retried===true?['retried']:[])].sort();
  assert.deepEqual(Object.keys(row).sort(),fields);
  assert.deepEqual(Object.keys(row.probe).sort(),['at_utc','attempts','get_status','requests','verb']);
}
const moduleHash='cd0b143c02e19d5e1da3379b5102a6d51f57358eaea1c79f01f99cc9147d3ed5';
assert.equal(sha(await readFile(observerPath)), moduleHash);
const {summarizeHttp, METHOD}=await import(pathToFileURL(resolve(observerPath)).href);
const compact = ({size,checks,terms_source_counts})=>({population:size,checks,terms_source_counts});
// The signed acquisition policy uses automatic validated redirects, transport retry and POST fallback.
// No raw single unpaid GET under a manual redirect/no retry policy can be reconstructed from these rows.
const strict = compact(summarizeHttp(population, [], {id:archive.schema}));
for (const c of strict.checks) assert.equal(c.not_measured,rows.length);
const example=JSON.parse(await readFile(supplementPath,'utf8'));
assert.equal(example.scope,'synthetic_example_only');
assert.equal(example.method.id,METHOD);
const demo=compact(summarizeHttp(example.population,example.captures,example.method));
assert.deepEqual(demo.checks.map(c=>[c.checked,c.failed,c.not_measured]),[[2,0,1],[2,1,1]]);
assert.deepEqual(demo.terms_source_counts,{header:1,body:0,both:0,none:1,unobserved:1});
const aggregateOnly={url:example.population[0],verdict:'OK',v1:'V1_NO_BODY'};
assert.throws(()=>summarizeHttp(example.population,[aggregateOnly],example.method));
console.log(JSON.stringify({
 archive_revision:'5ed60e00c3da3e5801532032c6c902a15eb684b9', archive_date:archive.date,
 signature:{verified:true,bytes:sig.payload_bytes,sha256:sig.payload_sha256,key_id:sig.key_id,signed_at:sig.signed_at_utc,mutated_bytes_rejected:true},
 source_pins:pins, observer_sha256:moduleHash,
 source_population:{unit:'one registered host and its selected URL',hosts:rows.length,unique_urls:new Set(population).size,targets_match:true,list_collected:manifest.target_list_collected_at_utc,sweep_start:manifest.sweep_started_utc,sweep_end:manifest.sweep_ended_utc},
 author_method_recount:{verdicts:native,source_answered:manifest.answered,ok_hosts:ok.length,ok_hosts_v1_buckets:v1WithinOK,ok_with_no_terms_in_body:{numerator:v1WithinOK.V1_NO_ACCEPTS+v1WithinOK.V1_NO_BODY,denominator:ok.length},native_final_no402_status_404:native404,no_response_or_no402:non402OrUnreachable},
 trace_recount:{native_get_status_in_retained_attempt:statusCounts,groups_by_answering_verb_attempts_requests:signedTraceGroups},
 strict_draft2_archive:strict, archive_interpretation:'Unavailable under the required acquisition definition. Native verdicts and notes were never converted to HTTP header/body bytes or absence.',
 synthetic_positive_control:demo, native_verdict_only_input_rejected:true
},null,2));
