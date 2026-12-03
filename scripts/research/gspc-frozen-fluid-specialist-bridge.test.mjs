import test from "node:test";
import assert from "node:assert/strict";
import { buildReport, reconcileSpecialists, compareSourceObservations } from "./gspc-frozen-fluid-specialist-bridge.mjs";

const role = id => ({axis:id,reviewer_role:"Review role for "+id});
const indexed = id => ({axis:id,specialist_id:"meok-"+id+"-specialist",human_decision:"HOLD",may_apply:false,cluster_state:"DECLARED_NOT_PROVISIONED"});
const reg = ids => ({
 schema:"csoai.axis-specialist-registry/1.0",specialists:ids.map(role),
 cluster_model:{shared_write_access:false,state:"DECLARED_NOT_PROVISIONED"},
 rsi_contract:{mode:"RECOMMENDATION_ONLY"},
 human_gate:{initial_decision:"HOLD",approval_may_be_inferred:false}
});
const idx = ids => ({schema:"csoai.axis-specialist-index/1.0",specialists:ids.map(indexed)});
const history = ids => ({schema:"csoai.safe-fluid-reverification-daily-signal/1.0",
 all_33_axes_frozen_to_fluid_watch_map:ids.map(axis=>({axis}))});
const digest = c => c.repeat(64);
const snap = records => ({schema:"csoai.gspc-fluid-observation-fixture/0.1",records});

test("34 logical specialist declarations stay HOLD, old 33-map reported explicitly",()=>{
 const names=Array.from({length:34},(_,i)=>"axis-"+i);
 const r=reconcileSpecialists(reg(names),idx(names),history(names.slice(0,33)));
 assert.equal(r.canonical_axis_count,34);
 assert.equal(r.audit_index_axis_count,34);
 assert.equal(r.historical_fluid_axis_count,33);
 assert.deepEqual(r.missing_from_historical_fluid,["axis-33"]);
 assert.equal(r.status,"HOLD_HISTORICAL_FLUID_GAP");
 assert.equal(r.roster.filter(x=>x.human_decision==="HOLD").length,34);
 assert.equal(r.runtime_provisioning_verified,false);
});
test("index missing source axis blocks parity rather than creates 35th or promotes",()=>{
 const r=reconcileSpecialists(reg(["governance","watchdog-ingest"]),idx(["governance"]),history(["governance"]));
 assert.equal(r.status,"HOLD_CANONICAL_PARITY");
 assert.deepEqual(r.missing_from_audit_index,["watchdog-ingest"]);
});
test("revoked HOLD or changed cluster state cannot be silently accepted",()=>{
 const i=idx(["governance"]); i.specialists[0].may_apply=true;
 const r=reconcileSpecialists(reg(["governance"]),i,history(["governance"]));
 assert.equal(r.status,"HOLD_CANONICAL_PARITY");
 assert.deepEqual(r.failed_hold_or_logical_cluster,["governance"]);
});
test("duplicate axes are refused",()=>{
 assert.throws(()=>reconcileSpecialists(reg(["a","a"]),idx(["a"]),history(["a"])),/duplicate/);
});
test("changed bytes route only related known axes to HOLD; no effect granted",()=>{
 const before=snap([{source_id:"legacy-ledger",subject_id:"synthetic-repo",availability:"OBSERVED",sha256:digest("a"),revision:"v1",observed_at:"2026-11-30T00:00:00Z",axes:["provenance","continuity"]}]);
 const after=snap([{...before.records[0],sha256:digest("b"),revision:"v2",observed_at:"2026-11-30T01:00:00Z"}]);
 const result=compareSourceObservations(before,after,["provenance","continuity","safety"]);
 assert.equal(result.review_required,1);
 assert.deepEqual(result.review_queue[0].affected_axes,["continuity","provenance"]);
 assert.ok(result.review_queue[0].reasons.includes("BYTES_CHANGED_CANDIDATE"));
 assert.equal(result.review_queue[0].human_decision,"HOLD");
 assert.equal(result.review_queue[0].may_apply,false);
 assert.equal(result.review_queue[0].confirmed_measurement_change,false);
});
test("same bytes are re-observation, not new model measurement",()=>{
 const row={source_id:"s",subject_id:"subject",availability:"OBSERVED",sha256:digest("c"),revision:"v1",observed_at:"2026-11-30T00:00:00Z",axes:["governance"]};
 const r=compareSourceObservations(snap([row]),snap([{...row,observed_at:"2026-11-30T02:00:00Z"}]),["governance"]);
 assert.equal(r.reobserved_unchanged,1); assert.equal(r.review_required,0);
});
test("missing source remains unknown and cannot imply deletion or clearance",()=>{
 const row={source_id:"s",subject_id:"subject",availability:"OBSERVED",sha256:digest("d"),revision:"v1",observed_at:"2026-11-30T00:00:00Z",axes:["provenance"]};
 const r=compareSourceObservations(snap([row]),snap([]),["provenance"]);
 assert.equal(r.review_queue[0].human_decision,"HOLD");
 assert.deepEqual(r.review_queue[0].reasons,["SOURCE_NOT_REOBSERVED"]);
});
test("changed axis scope and unknown axis are held, not enrolled",()=>{
 const row={source_id:"s",subject_id:"subject",availability:"OBSERVED",sha256:digest("e"),revision:"v1",observed_at:"2026-11-30T00:00:00Z",axes:["provenance"]};
 const r=compareSourceObservations(snap([row]),snap([{...row,axes:["provenance","imaginary-axis"]}]),["provenance"]);
 assert.ok(r.review_queue[0].reasons.includes("AXIS_SCOPE_CHANGED"));
 assert.ok(r.review_queue[0].reasons.includes("UNKNOWN_AXIS"));
 assert.deepEqual(r.review_queue[0].unknown_axes,["imaginary-axis"]);
});
test("bad digest, duplicate source and unavailability with asserted bytes are refused",()=>{
 const row={source_id:"s",subject_id:"subject",availability:"OBSERVED",sha256:"abcd",revision:"v1",observed_at:"2026-11-30T00:00:00Z",axes:["provenance"]};
 assert.throws(()=>compareSourceObservations(snap([row]),snap([]),["provenance"]),/SHA-256/);
 assert.throws(()=>compareSourceObservations(snap([{...row,sha256:digest("a")},{...row,sha256:digest("b")}]),snap([]),["provenance"]),/duplicate/);
 assert.throws(()=>compareSourceObservations(snap([{...row,availability:"UNAVAILABLE",sha256:digest("a")}]),snap([]),["provenance"]),/cannot assert observed digest/);
});
test("real repository fixtures: canonical 34 with historical 33 held",()=>{
 const root=process.env.CSOAI_REPO_ROOT;
 if (!root) return;
 const r=buildReport(root);
 assert.equal(r.parity.canonical_axis_count,34);
 assert.equal(r.parity.audit_index_axis_count,34);
 assert.equal(r.parity.historical_fluid_axis_count,33);
 assert.equal(r.parity.status,"HOLD_HISTORICAL_FLUID_GAP");
 assert.ok(r.parity.roster.every(row=>row.may_apply===false));
 assert.equal(r.impact,null);
});

test("recovered source gets an explicit qualification reason",()=>{
 const base={source_id:"source",subject_id:"case",availability:"UNAVAILABLE",sha256:null,revision:"r",observed_at:"2026-11-30T00:00:00Z",axes:["continuity"]};
 const now={...base,availability:"OBSERVED",sha256:digest("f"),observed_at:"2026-11-30T01:00:00Z"};
 const r=compareSourceObservations(snap([base]),snap([now]),["continuity"]);
 assert.equal(r.review_required,1);
 assert.ok(r.review_queue[0].reasons.includes("SOURCE_RECOVERED_NEEDS_QUALIFICATION"));
 assert.equal(r.review_queue[0].human_decision,"HOLD");
});
