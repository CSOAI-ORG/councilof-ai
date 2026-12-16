import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import {
  checkReport, checkPinnedSources, reportDigest,
  DIGESTS, PATHS,
} from "./rwa_receiver.mjs";

const raw=JSON.parse(readFileSync(new URL("./live-research-report.json",import.meta.url),"utf8"));
function mutated(change) {
  const r=structuredClone(raw);
  change(r);
  r.report_sha256_plain_json_not_jcs=reportDigest(r);
  return r;
}
function hasError(data,fragment){
  assert.ok(data.errors.some(x=>x.includes(fragment)),JSON.stringify(data.errors));
}
test("independent Node receiver reads original Python research profile digest",()=>{
  const r=checkReport(raw);
  assert.equal(r.state,"REPORTED_PROFILE_INTEGRITY_CHECKED_ONLY");
  assert.deepEqual(r.errors,[]);
  assert.equal(reportDigest(raw),raw.report_sha256_plain_json_not_jcs);
  assert.equal(r.legal_title_established,false);
  assert.equal(r.human_review_completed,false);
});
test("a changed byte with unchanged digest is detected",()=>{
  const x=structuredClone(raw);
  x.subject.asset_key="new_asset";
  hasError(checkReport(x),"REPORT_HASH_MISMATCH");
});
test("asset identity cannot be changed even with a new digest",()=>{
  hasError(checkReport(mutated(x=>x.subject.asset_key="aviva")),"ASSET_ID");
});
test("issuer deployment cannot be invented",()=>{
  hasError(checkReport(mutated(x=>x.subject.token_deployment_id="0x123")),"UNVERIFIED_DEPLOYMENT_ID");
});
test("SCITT receipt cannot be fabricated by a digest",()=>{
  hasError(checkReport(mutated(x=>x.interoperability.scitt.transparency_service_receipt="CANNOT_PROVE")),"SCITT_OR_OTS_OVERCLAIM");
});
test("registered Signed Statement requires an actual issuer",()=>{
  hasError(checkReport(mutated(x=>x.interoperability.scitt.signed_statement="FAKE_SIGNATURE")),"SCITT_OR_OTS_OVERCLAIM");
});
test("Turing/university badge cannot create a legal reviewer",()=>{
  hasError(checkReport(mutated(x=>x.meok_layer_o.execution_authority=true)),"HUMAN_AUTHORITY_OVERCLAIM");
});
test("regulation applicability cannot be auto-promoted",()=>{
  hasError(checkReport(mutated(x=>x.temporal_regulation.global_article_coverage="ALL")),"LEGAL_APPLICABILITY_OVERCLAIM");
});
test("source digest drift rejected, no silent source substitution",()=>{
  hasError(checkReport(mutated(x=>x.input_sources.buidl_reader.raw_sha256="a".repeat(64))),"SOURCE_PIN:buidl_reader");
});
test("no banker register proof means not settled",()=>{
  hasError(checkReport(mutated(x=>x.research_reconciliations.buidl_candidate.may_transfer=true)),"ASSET_AUTHORITY_OVERCLAIM");
});
test("historically stale value cannot be promoted",()=>{
  hasError(checkReport(mutated(x=>{
    const row=x.research_reconciliations.rwa_xyz_metrics.find(y=>y.metric==="fobxx_fund_usd");
    row.historical_value="686635362.22";
  })),"STALE_OR_UNMEASURED_AMOUNT_PROMOTED");
});
test("distributed and represented totals may not be combined",()=>{
  hasError(checkReport(mutated(x=>x.research_reconciliations.rwa_xyz_metrics[0].may_sum_with_other_metric=true)),"IMPROPER_CURRENT_PRICE_OR_SUM");
});
test("COBOL numeric parity is not actual bank settlement",()=>{
  hasError(checkReport(mutated(x=>x.research_reconciliations.cobol_iso20022.bank_or_asset_settlement="COMPLETED")),"BANK_EFFECT_OVERCLAIM");
});
test("34 axes not 33 proposed BFT agents",()=>{
  hasError(checkReport(mutated(x=>x.gspc.axis_roster_count=33)),"GSPC_ROSTER");
});
test("nine relevant RWA axis IDs cannot be fabricated",()=>{
  hasError(checkReport(mutated(x=>x.gspc.proposed_applicable_axes[1]="made-up-axis")),"APPLICABILITY_MAP");
});
test("no new canonical capsule or SCITT record can appear on a research profile",()=>{
  hasError(checkReport(mutated(x=>x.interoperability.new_capsule_id="ff".repeat(32))),"CAPSULE_OVERCLAIM");
});
test("bad schema cannot masquerade as old report",()=>{
  hasError(checkReport(mutated(x=>x.schema="csoai.rwa-evidence-sufficiency-sidecar/99.0")),"REPORT_SCHEMA");
});
test("false issuer authority cannot appear",()=>{
  hasError(checkReport(mutated(x=>x.research_reconciliations.buidl.issuer_addresses="VERIFIED")),"ISSUER_LIST_OVERCLAIM");
});
test("missing original evidence rejects",()=>{
  hasError(checkReport(mutated(x=>delete x.input_sources.buidl_reader)),"SOURCE_SET");
});
test("HTTP failure from any pinned source returns HOLD; no zero or fabricated CLEAR",async()=>{
  const out=await checkPinnedSources(raw,async()=>new Response("unavailable",{status:503}));
  assert.equal(out.state,"HOLD_SOURCE_REPLAY_FAILURE");
  assert.equal(out.errors.length,4);
  assert.ok(out.source_qualifications.every(x=>x.read_state==="UNCHECKABLE"));
  assert.equal(out.action_or_payment_performed,false);
});
test("mismatched source data with 200 never becomes independent proof",async()=>{
  const out=await checkPinnedSources(raw,async()=>new Response("{}",{status:200}));
  assert.equal(out.state,"HOLD_SOURCE_REPLAY_FAILURE");
  assert.ok(out.errors.every(x=>x.includes("SOURCE_DIGEST_DRIFT")));
});
test("reader's publisher is not issuer authority",()=>{
  const x=checkReport(raw);
  assert.equal(x.independent_issuer_authentication,false);
  assert.equal(x.scitt_receipt_verified,false);
});
