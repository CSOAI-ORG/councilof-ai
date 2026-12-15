import {readFileSync} from "node:fs";
import test from "node:test";
import assert from "node:assert/strict";
import {inspectCatalog,checkBoth} from "./catalog-v09-preflight.mjs";
const base=()=>({specVersion:"0.9",host:{identifier:"did:web:csoai.org"},entries:[
  {identifier:"urn:air:councilof.ai:server:one",type:"application/mcp-server-card+json",url:"https://councilof.ai/mcp/server-card"},
  {identifier:"urn:air:councilof.ai:chat:one",type:"application/json",data:{method:"POST",endpoint:"https://councilof.ai/api/chat"}}
]});
test("committed legacy 1.0 manifests are a migration HOLD, not claimed v0.9 RC conformance",()=>{
 const x=checkBoth();
 assert.equal(x.status,"HOLD");
 assert.equal(x.migration_required_before_release,true);
 assert.equal(x.result["public/.well-known/ard.json"].entries,3);
 assert.equal(x.result["public/.well-known/ai-catalog.json"].entries,13);
 assert.equal(x.network_calls,0);
 for(const v of Object.values(x.result)){
  assert.deepEqual(v.errors,["VERSION_MUST_MATCH_PUBLISHED_0_9_RC"]);
  assert.equal(v.cryptographically_verified_signatures,0);
  assert.equal(v.source_freshness_verified,false);
 }
});
test("candidate version-only v0.9 in memory is structurally readable but NOT full conformance",()=>{
 for(const file of ["public/.well-known/ard.json","public/.well-known/ai-catalog.json"]){
  const x=JSON.parse(readFileSync(new URL("../../"+file,import.meta.url),"utf8"));
  x.specVersion="0.9";
  const outcome=inspectCatalog(x);
  assert.equal(outcome.state,"PREFLIGHT_ONLY");
  assert.equal(outcome.cryptographically_verified_signatures,0);
 }
});
test("inline POST metadata is only a description, not an executed operation",()=>{
 const x=inspectCatalog(base());assert.equal(x.state,"PREFLIGHT_ONLY");
 assert.equal(x.cryptographically_verified_signatures,0);
});
test("premature 1.0 declaration is refused",()=>{
 const x=base();x.specVersion="1.0";
 assert.deepEqual(inspectCatalog(x).errors,["VERSION_MUST_MATCH_PUBLISHED_0_9_RC"]);
});
test("namespace confusion is refused",()=>{
 const x=base();x.entries[0].identifier="urn:air:another.example:agent:one";
 assert.ok(inspectCatalog(x).errors.some(s=>s.includes("WRONG_PUBLISHER_ID")));
});
test("duplicate resource IDs are refused",()=>{
 const x=base();x.entries[1].identifier=x.entries[0].identifier;
 assert.ok(inspectCatalog(x).errors.some(s=>s.includes("DUPLICATE_ID")));
});
test("missing URL and data are refused",()=>{
 const x=base();delete x.entries[0].url;
 assert.ok(inspectCatalog(x).errors.some(s=>s.includes("NO_RESOURCE_REF")));
});
for(const bad of [
  "http://councilof.ai/unsafe",
  "https://127.0.0.1/secret",
  "https://10.1.2.3/secret",
  "https://169.254.169.254/metadata",
  "https://192.168.0.1/protected",
  "https://localhost/admin",
  "https://user:password@councilof.ai/t",
  "file:///etc/hosts"
]){
 test("untrusted discovery URL refused: "+bad,()=>{
   const x=base();x.entries[0].url=bad;
   assert.ok(inspectCatalog(x).errors.some(s=>s.includes("UNSAFE_URL")));
 });
}
test("legacy singular trust field cannot become verified proof",()=>{
 const x=base();x.entries[0].trustManifest={identity:"did:web:example.com",attestations:[{type:"SOC2"}]};
 const r=inspectCatalog(x);
 assert.equal(r.state,"PREFLIGHT_ONLY");
 assert.equal(r.cryptographically_verified_signatures,0);
 assert.equal(r.review[0].reason,"LEGACY_SINGULAR_TRUST_FIELD_NOT_VERIFIED");
});
test("v0.9 trust manifests still require independent verification",()=>{
 const x=base();x.entries[0].trustManifests=[{contributor:"did:web:example.com",signature:"not_checked"}];
 const r=inspectCatalog(x);
 assert.equal(r.cryptographically_verified_signatures,0);
 assert.equal(r.review[0].reason,"TRUST_MANIFESTS_NOT_CRYPTO_VERIFIED_BY_THIS_PREFLIGHT");
});
test("missing entries array fails closed",()=>{
 const x=base();delete x.entries;assert.ok(inspectCatalog(x).errors.includes("ENTRIES_NOT_ARRAY"));
});
