/** Regression for the historical operations category, using the actual published signed batch. */
import {afterEach,expect,it,vi} from "vitest";
import {readFileSync} from "node:fs";
import {gunzipSync} from "node:zlib";
import {fileURLToPath} from "node:url";
import {verifyCapsule} from "./measurementCapsule";
const origin="https://councilof.ai";
const root=fileURLToPath(new URL("../../public/measurement-capsules/",import.meta.url));
const load=(p:string)=>readFileSync(root+p,"utf8");
const paths=["latest.json","v0.2/index.json","v0.2/index.signed.json","v0.2/operations/leaves.json"];
const files=Object.fromEntries(paths.map(p=>["/measurement-capsules/"+p,load(p)]));
const bodies=gunzipSync(readFileSync(root+"v0.2/operations/capsules.jsonl.gz")).toString("utf8").trimEnd().split("\n");
const serve=(f=files)=>vi.stubGlobal("fetch",async(input:string|URL|Request)=>{
 const p=new URL(typeof input==="string"?input:input instanceof URL?input.href:input.url).pathname;
 return Object.hasOwn(f,p)?new Response(f[p],{status:200}):new Response("",{status:404});
});
afterEach(()=>vi.unstubAllGlobals());
it("verifies actual Operations subtypes in their signed grouped batch",async()=>{
 serve();
 expect(bodies.length).toBeGreaterThan(0);
 for(const line of bodies){
  const r=await verifyCapsule(origin,line);
  expect(r.state).toBe("INCLUDED");
  expect(r.capsule_id).toMatchObject({state:"RECOMPUTES"});
  expect(r.index_signature).toMatchObject({state:"VERIFIES"});
  expect(r.batch).toMatchObject({adapter:"operations"});
 }
},60000);
it("does not admit a modified body or a reordered leaf list",async()=>{
 serve();
 const c=JSON.parse(bodies[0]);c.subject_id+=":changed";
 expect((await verifyCapsule(origin,JSON.stringify(c))).state).toBe("ID_MISMATCH");
 const path="/measurement-capsules/v0.2/operations/leaves.json";
 const l=JSON.parse(files[path]);l.leaves.reverse();
 serve({...files,[path]:JSON.stringify(l)});
 expect((await verifyCapsule(origin,bodies[0])).state).toBe("UNCHECKABLE");
},60000);
