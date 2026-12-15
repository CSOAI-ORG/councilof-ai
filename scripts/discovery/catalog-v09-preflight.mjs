#!/usr/bin/env node
// Bounded offline preflight for AI Catalog v0.9 RC. NOT conformance certification,
// independent publisher-identity proof, JCS signature verification, or live endpoint testing.
import {readFileSync} from "node:fs";
import {fileURLToPath} from "node:url";
import path from "node:path";
const ROOT=path.resolve(path.dirname(fileURLToPath(import.meta.url)),"../..");
const FILES=["public/.well-known/ai-catalog.json","public/.well-known/ard.json"];
const object=x=>x!==null&&typeof x==="object"&&!Array.isArray(x);
function unsafeUrl(s) {
  try {
    const u=new URL(s);
    const h=u.hostname.replace(/^\[|\]$/g,"").replace(/\.$/,"").toLowerCase();
    if(u.protocol!=="https:"||!h||u.username||u.password||h==="localhost"||h.endsWith(".localhost")||h.endsWith(".local")||h==="::1")return true;
    const m=h.match(/^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$/);
    if(m){
      const [a,b,c,d]=m.slice(1).map(Number);
      if([a,b,c,d].some(x=>x>255))return true;
      return a===0||a===10||a===127||a>=224||(a===169&&b===254)||(a===172&&b>=16&&b<=31)||(a===192&&b===168)||(a===100&&b>=64&&b<=127);
    }
    return false;
  }catch{return true;}
}
export function inspectCatalog(x){
  const errors=[],review=[],ids=new Set();
  if(!object(x))return {state:"HOLD",errors:["NOT_OBJECT"],review,cryptographically_verified_signatures:0,source_freshness_verified:false};
  if(x.specVersion!=="0.9")errors.push("VERSION_MUST_MATCH_PUBLISHED_0_9_RC");
  if(!Array.isArray(x.entries))errors.push("ENTRIES_NOT_ARRAY");
  for(const [n,e] of (Array.isArray(x.entries)?x.entries:[]).entries()){
    const tag="ENTRY_"+n+"_";
    if(!object(e)){errors.push(tag+"NOT_OBJECT");continue;}
    if(typeof e.identifier!=="string"||!e.identifier.startsWith("urn:air:councilof.ai:"))errors.push(tag+"WRONG_PUBLISHER_ID");
    if(ids.has(e.identifier))errors.push(tag+"DUPLICATE_ID");
    ids.add(e.identifier);
    if(typeof e.type!=="string"||!e.type.includes("/"))errors.push(tag+"BAD_MEDIA_TYPE");
    if(!Object.hasOwn(e,"url")&&!Object.hasOwn(e,"data"))errors.push(tag+"NO_RESOURCE_REF");
    if(Object.hasOwn(e,"url")&&unsafeUrl(e.url))errors.push(tag+"UNSAFE_URL");
    if(Object.hasOwn(e,"trustManifest")&&!Array.isArray(e.trustManifests))
      review.push({id:e.identifier,reason:"LEGACY_SINGULAR_TRUST_FIELD_NOT_VERIFIED"});
    if(Object.hasOwn(e,"trustManifests"))
      review.push({id:e.identifier,reason:"TRUST_MANIFESTS_NOT_CRYPTO_VERIFIED_BY_THIS_PREFLIGHT"});
  }
  return {state:errors.length?"HOLD":"PREFLIGHT_ONLY",errors,review,entries:ids.size,cryptographically_verified_signatures:0,source_freshness_verified:false};
}
export function checkBoth(root=ROOT){
  const result={};
  for(const f of FILES)result[f]=inspectCatalog(JSON.parse(readFileSync(path.join(root,f),"utf8")));
  return {schema:"csoai.ai-catalog-rc-preflight/0.1",spec_uri:"https://ai-catalog.io/spec/",
  status:Object.values(result).every(x=>x.state==="PREFLIGHT_ONLY")?"STRUCTURAL_PASS_NOT_TRUSTED":"HOLD",
  result,network_calls:0,not_full_schema_or_jcs_verification:true,not_standards_endorsement:true,
  existing_legacy_source_version:"1.0",current_public_rc_version:"0.9",migration_required_before_release:true};
}
if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  const r=checkBoth();process.stdout.write(JSON.stringify(r,null,2)+"\n");
  if(r.status==="HOLD" && process.argv.includes("--enforce"))process.exitCode=1;
}
