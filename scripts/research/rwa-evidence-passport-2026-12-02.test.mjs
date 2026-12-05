import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";

const html=readFileSync(new URL("../../public/research/rwa-evidence-continuity/index.html",import.meta.url),"utf8");
const CAPS=[
 "d8f0057e74e1933176fd50b3804bd402da36f5fa31ace6cd4d3f371470892d2c",
 "5c6ae32706631a1106215a618accdfe5889a6a5384081ec67e3a4c132d3109be",
 "e480f8ae6f93800e576fcff8b4894303d23a81a10808527b17fc44c272fba611"
];
const ROOT="1b9c775b00ad34d9d76d3bc7d5ec5c0d7e54db18529e5552a4c3c614d1bc3c0e";

test("static evidence passport is HTML5 and non-executable with no user data intake",()=>{
 assert.match(html,/^<!doctype html>/i);
 assert.match(html,/<main id="main">/);
 assert.match(html,/<footer>/);
 assert.doesNotMatch(html,/<script\b|<form\b|type=["']?file|localStorage|sessionStorage/i);
 assert.ok(Buffer.byteLength(html)<120000);
});
test("explicit historical-only title and no current reserve certification",()=>{
 assert.match(html,/Historical research · 2 December 2026/);
 assert.match(html,/not a financial clearance/i);
 assert.match(html,/not a Council audit/i);
 assert.match(html,/not a December live value/i);
 assert.match(html,/do not use it to buy, transfer or pledge an asset/i);
});
test("report and issuer dates remain distinct",()=>{
 for(const d of ["2026-10-26","2026-10-30","2026-11-16","2026-11-23","2026-12-02"])
   assert.ok(html.includes("datetime=\""+d+"\""),d);
 assert.match(html,/do not backdate later wording/i);
});
test("source financial metrics explicitly as of Oct 30, not today's reserves",()=>{
 for(const x of ["$2.564bn","2.431bn","105.4503%","30 Oct 2026"])
   assert.ok(html.includes(x),x);
 assert.match(html,/approved.network/i);
 assert.match(html,/includes frozen units/i);
});
test("all three original portable capsule IDs and unsigned RFC6962 root visible",()=>{
 for(const c of CAPS) assert.ok(html.includes(c),c);
 assert.ok(html.includes(ROOT));
 assert.match(html,/Recomputed <strong>unsigned<\/strong>/);
 assert.match(html,/signed Council root ceremony/i);
});
test("states are PARTIAL PARTIAL UNCHECKABLE, no false positive RWA claim",()=>{
 assert.equal((html.match(/<span class="chip">PARTIAL<\/span>/g)||[]).length,2);
 assert.equal((html.match(/<span class="chip hold">UNCHECKABLE<\/span>/g)||[]).length,1);
 assert.match(html,/October multi-network supply and December single-network account metadata do not support/i);
});
test("source and credential limitations directly present",()=>{
 assert.match(html,/not a network consensus proof or asset title/i);
 assert.match(html,/bank account or accountant signature was independently verified/i);
 assert.match(html,/Legal applicability and individual customer status have not been determined/i);
});
test("real timeline change is routine not an authenticated action",()=>{
 assert.match(html,/108708008/);
 assert.match(html,/108708024/);
 assert.match(html,/0 actual H\.I\.M\. review requests/);
 assert.match(html,/two prospective, unassigned review candidates/i);
 assert.match(html,/0 real H\.I\.M\. cases/i);
});
test("H.I.M. fix is described as draft, no approval impersonation",()=>{
 assert.match(html,/\/pull\/5211/);
 assert.match(html,/local key or editable/i);
 assert.match(html,/subject to the normal release process/i);
});
test("points to existing Council free product and verification surfaces",()=>{
 assert.match(html,/\/api\/rwa\/evidence\?preview=1&amp;asset=RLUSD/);
 assert.match(html,/\/api\/gspc/);
 assert.match(html,/\/gspc-verify/);
 assert.match(html,/\/api\/hitl/);
 assert.match(html,/\/api\/corrections/);
});
test("research artefacts link to owning PR not sandbox or independent bank",()=>{
 assert.match(html,/\/pull\/5201/);
 assert.match(html,/\/issues\/5155/);
 assert.match(html,/rwa-venturi-capsule-research\.json/);
 assert.match(html,/rwa-rlusd-evidence-thread\.json/);
 assert.doesNotMatch(html,/sandbox:|mailto:|<iframe\b/i);
});
test("FINOS CDM classification and IETF draft boundaries truthful",()=>{
 assert.match(html,/not a valid CDM 7 instance/i);
 assert.match(html,/DigitalAsset/i);
 assert.match(html,/RFC 9943/);
 assert.match(html,/RFC 9942/);
 assert.match(html,/individual Internet-Draft/i);
 assert.match(html,/neither a signed statement nor a real Transparency Service receipt/i);
});
test("all HTML href links are relative or HTTPS only",()=>{
 const links=[...html.matchAll(/\bhref="([^"]+)"/g)].map(x=>x[1]);
 assert.ok(links.length>12);
 for(const link of links){
  assert.ok(link.startsWith("https://") || link.startsWith("/") || link.startsWith("#"),
            "disallowed navigation "+link);
  assert.ok(!link.includes("javascript:"));
 }
});
test("responsive no-JavaScript accessibility and appropriate native disclosure panels",()=>{
 assert.match(html,/<meta name="viewport"/);
 assert.match(html,/\.skip:focus/);
 assert.match(html,/<a class="skip" href="#main">/);
 assert.ok((html.match(/<details\b/g)||[]).length>=3);
 assert.match(html,/prefers-reduced-motion/);
});
