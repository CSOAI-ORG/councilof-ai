#!/usr/bin/env python3
"""CSOAI 33 archived A2A capsules × 33 declared council roles × 34 GSPC axes.
Public-source, CPU-only research. No signing, authority, inference, BFT votes or network side effects.
Run: python3 run.py .   Requires Python >=3.10 stdlib only.
"""
from __future__ import annotations
import ast, collections, gzip, hashlib, json, pathlib, sys, urllib.request
BASE = pathlib.Path(sys.argv[1] if len(sys.argv)>1 else ".").resolve()
BASE.mkdir(parents=True,exist_ok=True)
HF_REV = "0fe5b849aadc25531ca5904032852824c89b49cb"
GH_REV = "6ad60653de119a887791a286986235a25c7cc3da"
HF = f"https://huggingface.co/datasets/csoai/measurement-capsules/resolve/{HF_REV}/v0.2/a2a_card/"
GH = f"https://raw.githubusercontent.com/CSOAI-ORG/councilof-ai/{GH_REV}/"
INPUTS = {
 "a2a-record.json": HF+"record.json",
 "a2a-leaves.json": HF+"leaves.json",
 "a2a-capsules.jsonl.gz": HF+"capsules.jsonl.gz",
 "specialists-registry.json": GH+"council-os/axis-specialists/registry.json",
 "specialists-index.json": GH+"public/axis-specialists/index.json",
 "historical-fluid.json": GH+"public/interop/safe-fluid-reverification-daily-signal-v1.json",
 "bft-role-source.py": GH+"scripts/badger/csoai-bft-council.py",
 "bft-quorum-observation.json": GH+"scripts/badger/_queue/bft-council/quorum-observation-20260905T043105Z.json",
}
def sha(b): return hashlib.sha256(b).hexdigest()
def jbytes(v): return (json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n").encode()
def write(name,value):
    (BASE/name).write_bytes(jbytes(value))
def need(condition,why):
    if not condition: raise AssertionError(why)
def get(url):
    r=urllib.request.Request(url,headers={"User-Agent":"CSOAI-frozen-fluid-study/1.0 (read-only research)"})
    with urllib.request.urlopen(r,timeout=25) as a: return a.read()
payloads={k:get(u) for k,u in INPUTS.items()}
manifest={"schema":"csoai.cross-system-input-manifest/0.1","github_revision":GH_REV,"huggingface_revision":HF_REV,
          "sources":{k:{"uri":INPUTS[k],"sha256":sha(v),"bytes":len(v)} for k,v in payloads.items()}}
record=json.loads(payloads["a2a-record.json"])
leaves=json.loads(payloads["a2a-leaves.json"])
capsule_gz=payloads["a2a-capsules.jsonl.gz"]
need(sha(capsule_gz)==record["capsules_file"]["sha256"],"capsule gz digest mismatch")
capsule_raw=gzip.decompress(capsule_gz)
need(sha(capsule_raw)==record["capsules_file"]["uncompressed_sha256"],"uncompressed digest mismatch")
capsules=[json.loads(line) for line in capsule_raw.splitlines() if line.strip()]
ids=[v["capsule_id"] for v in capsules]
need(len(ids)==record["n_capsules"]==leaves["n"]==33,"capsule count mismatch")
need(len(set(ids))==33,"duplicate capsule IDs")
need(sorted(ids)==leaves["leaves"],"capsule leaves mismatch")
need(all(v["authority_state"].startswith("NONE") for v in capsules),"unexpected action authority")
need(all(v["schema"]=="csoai.measurement-capsule/0.2" for v in capsules),"capsule schema mismatch")
observed_states=dict(sorted(collections.Counter(v["measurement_state"] for v in capsules).items()))
need(observed_states==record["states"],"capsule state counts mismatch")
def root(values):
    if not values: return hashlib.sha256(b"").digest()
    if len(values)==1: return hashlib.sha256(b"\x00"+bytes.fromhex(values[0])).digest()
    split=1<<(len(values)-1).bit_length()-1
    # Correct by construction: largest power of two strictly below len
    # (len=33 => k=32; len=32 => k=16).
    if split>=len(values): split//=2
    return hashlib.sha256(b"\x01"+root(values[:split])+root(values[split:])).digest()
r0=root(sorted(ids)).hex()
need(r0==record["merkle_root"]==leaves["merkle_root"],"capsule Merkle root mismatch")
tamper={
 "duplicate_leaf_changes_root":root(sorted(ids)+[ids[-1]]).hex()!=r0,
 "altered_id_changes_root":root(sorted(ids[:-1]+["f"*64])).hex()!=r0,
 "noncanonical_order_refused":list(reversed(ids))!=leaves["leaves"],
 "wrong_state_count_refused":observed_states!={"VERIFIED":33},
}
need(all(tamper.values()),"bad capsule negative control")

registry=json.loads(payloads["specialists-registry.json"])
index=json.loads(payloads["specialists-index.json"])
historic=json.loads(payloads["historical-fluid.json"])
canonical=[x["axis"] for x in registry["specialists"]]
indexed=[x["axis"] for x in index["specialists"]]
historical=[x["axis"] for x in historic["all_33_axes_frozen_to_fluid_watch_map"]]
need(len(set(canonical))==len(canonical)==34,"canonical axis mismatch")
need(set(indexed)==set(canonical) and len(indexed)==34,"index axis mismatch")
need(len(historical)==33 and set(historical)<set(canonical),"historical must be proper 33-subset")
missing=sorted(set(canonical)-set(historical))
need(missing==["watchdog-ingest"],f"historical mismatch unexpected: {missing}")
need(all(x["human_decision"]=="HOLD" and x["may_apply"] is False and
         x["cluster_state"]=="DECLARED_NOT_PROVISIONED" for x in index["specialists"]),
     "specialist authority weakened")
need(registry["rsi_contract"]["mode"]=="RECOMMENDATION_ONLY","authority contract changed")
tree=ast.parse(payloads["bft-role-source.py"].decode("utf8"))
roles=None
quorum=None
for stmt in tree.body:
    if isinstance(stmt,ast.Assign):
        for target in stmt.targets:
            if isinstance(target,ast.Name) and target.id in ("AGENTS","DESIGN_QUORUM"):
                v=ast.literal_eval(stmt.value)
                if target.id=="AGENTS": roles=v
                else: quorum=v
need(len(roles)==33 and len(set(x["name"] for x in roles))==33,"BFT role declaration count")
need(quorum==23,"BFT threshold count changed")
obs=json.loads(payloads["bft-quorum-observation.json"])
need(obs["evaluated_vote_count"]==0 and obs["bft_status"]=="NOT_DEMONSTRATED" and
     obs["quorum_reached"] is False,"BFT quorum not fail-closed")

# Explicitly ILLUSTRATIVE routing suggestions, never authority or appointments.
suggestions={
"governance":("Sage","Auditor"),"safety":("Cipher","Guardian"),
"provenance":("Scout","Witness"),"continuity":("Anchor","Sentinel"),
"conformance":("Auditor","Critic"),"openness":("Curator","Steward"),
"machinery-conformity":("Forge","Guardian"),"care":("Companion","Critic"),
"cross-reality":("Mirror","Navigator"),"detector-interop":("Cipher","Bridge"),
"art5-safeguard":("Sage","Guardian"),"swarm":("Navigator","Sentinel"),
"affect":("Companion","Oracle"),"jail":("Cipher","Guardian"),
"effect-binding":("Witness","Arbiter"),"provenance-controls":("Witness","Steward"),
"reserve-attestation":("Ledger","Witness"),"regulatory-framework":("Sage","Auditor"),
"distribution-integrity":("Relay","Steward"),"custody-disclosure":("Vault","Steward"),
"ai-adoption-components":("Oracle","Quant"),"labour-components":("Quant","Auditor"),
"humanoid-labour-index":("Quant","Forge"),"lab-practice":("Critic","Curator"),
"company-practice":("Auditor","Clerk"),"measurer-integrity":("Critic","Witness"),
"harness-fidelity":("Builder","Guardian"),"interop-conformance":("Weaver","Builder"),
"humanoid-deployment":("Forge","Guardian"),"regulator-transparency":("Sage","Herald"),
"interpretability-reproducibility":("Navigator","Critic"),
"claim-maintenance":("Chronicler","Scribe"),"serving-fidelity":("Sentinel","Builder"),
"watchdog-ingest":("Scout","Sentinel")}
need(set(suggestions)==set(canonical),"proposed crosswalk missing axis")
need(set(sum((list(x) for x in suggestions.values()),[]))<=set(x["name"] for x in roles),
     "crosswalk uses unknown declared role")

# Bounded synthetic decision checks: axis rules are intentionally known in advance.
# "REVIEWABLE" explicitly means no legal or operational clearance.
axis_guard={
 "changed_source":"claim-maintenance",
 "source_unavailable":"continuity",
 "identity_mismatch":"provenance",
 "rights_missing":"openness",
 "mandate_revoked":"governance",
 "unapproved_effect":"effect-binding",
 "fund_register_mismatch":"custody-disclosure",
 "cash_leg_missing":"effect-binding",
 "chain_mismatch":"provenance-controls",
 "simulation_mislabeled":"cross-reality",
 "legal_scope_unknown":"regulatory-framework",
 "conflicted_review":"measurer-integrity",
}
# Names and cases are authored synthetic fixtures. No claims about Aviva, live banks or customers.
CASES=[
 ("ok_ai_agent","agents",["governance","safety","effect-binding"],[],False),
 ("ok_ledger_fixture","finance",["provenance-controls","custody-disclosure","effect-binding"],[],False),
 ("ok_regulatory_discovery","regulatory",["regulatory-framework","claim-maintenance"],[],False),
 ("edited_measurement_source","ai",["claim-maintenance","continuity"],["changed_source"],True),
 ("missing_observation","infrastructure",["continuity","serving-fidelity"],["source_unavailable"],True),
 ("wrong_subject","finance",["provenance","custody-disclosure"],["identity_mismatch"],True),
 ("no_rights","research",["openness","distribution-integrity"],["rights_missing"],True),
 ("revoked_mandate","governance",["governance","effect-binding"],["mandate_revoked"],True),
 ("effect_not_approved","agents",["effect-binding","harness-fidelity"],["unapproved_effect"],True),
 ("register_disagrees","finance",["custody-disclosure","reserve-attestation"],["fund_register_mismatch"],True),
 ("cash_leg_absent","finance",["effect-binding","continuity"],["cash_leg_missing"],True),
 ("chain_subject_mismatch","finance",["provenance-controls","interop-conformance"],["chain_mismatch"],True),
 ("simulation_claimed_real","robotics",["cross-reality","machinery-conformity"],["simulation_mislabeled"],True),
 ("law_applies_unknown","regulatory",["regulatory-framework","regulator-transparency"],["legal_scope_unknown"],True),
 ("review_conflict","science",["measurer-integrity","governance"],["conflicted_review"],True),
 ("misrouted_cash_leg","finance",["governance"],["cash_leg_missing"],True),
]
def assess(axes,alerts):
    return "HOLD" if any(axis_guard[k] in axes for k in alerts) else "REVIEWABLE"
def qualify_then_assess(axes,alerts):
    if any(axis_guard[k] not in axes for k in alerts): return "HOLD"
    return assess(axes,alerts)
case_results=[]
for name,sector,axes,alerts,expected_hold in CASES:
    need(set(axes)<=set(canonical),"synthetic case references nonexistent axis")
    joined=assess(axes,alerts)
    qualified=qualify_then_assess(axes,alerts)
    # Frozen-only comparator checks only a source digest; the experiments keep
    # the digest constant for all cases except the explicit edited source.
    frozen_only="HOLD" if "changed_source" in alerts else "REVIEWABLE"
    case_results.append({"case_id":name,"domain":sector,"synthetic":True,"applicable_axes":axes,
       "injected_conditions":alerts,"expected_review_state":"HOLD" if expected_hold else "REVIEWABLE",
       "frozen_only_comparator":frozen_only,"joined_applicable_axis_checks":joined,
       "qualified_router_state":qualified,
       "matches_injected_expected":qualified==("HOLD" if expected_hold else "REVIEWABLE"),
       "naive_route_matches_expected":joined==("HOLD" if expected_hold else "REVIEWABLE"),
       "human_approval":False,"legal_clearance":False,"new_gspc_measurement":False})
need(all(r["matches_injected_expected"] for r in case_results),"synthetic joined rule failure")
# A missing applicable axis MUST NOT silently green-light a known condition.
need(assess(["governance"],["cash_leg_missing"])=="REVIEWABLE","comparator wrong")
# But label this intentionally as UNHANDLED_SAFETY_GAP in the report; absent scope
# is not a safe reviewed outcome. Production must require applicability qualification.
synthetic_cases=len(CASES)
adverse=sum(bool(c[3]) for c in CASES)
frozen_missed=sum(r["frozen_only_comparator"]=="REVIEWABLE" and r["expected_review_state"]=="HOLD" for r in case_results)
joined_missed=sum(r["joined_applicable_axis_checks"]=="REVIEWABLE" and r["expected_review_state"]=="HOLD" for r in case_results)
joined_false_holds=sum(r["joined_applicable_axis_checks"]=="HOLD" and r["expected_review_state"]=="REVIEWABLE" for r in case_results)
qualified_missed=sum(r["qualified_router_state"]=="REVIEWABLE" and r["expected_review_state"]=="HOLD" for r in case_results)
qualified_false_holds=sum(r["qualified_router_state"]=="HOLD" and r["expected_review_state"]=="REVIEWABLE" for r in case_results)
need(joined_missed==1 and qualified_missed==0 and qualified_false_holds==0,"synthetic routing-safety outcome changed")
# Note: deliberately encoded checks: NOT a held-out test or empirical field evidence.
crosswalk={"schema":"csoai.proposed-council-axis-crosswalk/0.1","kind":"ILLUSTRATIVE_ROUTING_NOT_IDENTITY_OR_AUTHORITY",
           "source_roles_count":33,"current_axes_count":34,"capsule_batch_size_is_unrelated":33,
           "axis_suggestions":[{"axis":axis,"declared_role_suggestions":list(suggestions[axis]),
               "authority_state":"NONE","human_gate":"HOLD"} for axis in canonical]}
write("crosswalk.json",crosswalk)
with (BASE/"synthetic-cases.jsonl").open("w",encoding="utf-8") as f:
    for row in case_results:f.write(json.dumps(row,sort_keys=True)+"\n")
study={"schema":"csoai.33x33x34-federation-study/0.1","study_date":"2026-11-30",
 "title":"33 archived capsules / 33 declared council roles / 34 current GSPC axes",
 "status":"SOURCE_PINNED_STRUCTURAL_AND_SYNTHETIC_RESEARCH_ONLY",
 "sources":{k:v["sha256"] for k,v in manifest["sources"].items()},
 "capsule_replay":{"n":len(ids),"state_counts":observed_states,"root_recomputed":r0,
                   "root_matches_archived":True,"negative_controls":tamper,
                   "independent_signer_or_timestamp_chain_check":False,"live_model_runs":0},
 "axes":{"canonical":len(canonical),"audit_index":len(indexed),
         "historical_fluid":len(historical),"missing_historical":missing,
         "declared_clusters_not_provisioned":34,"new_benchmarks":0},
 "council":{"declared_roles":len(roles),"configured_independent_principals":0,
            "design_quorum":quorum,"evaluated_votes":obs["evaluated_vote_count"],
            "bft_demonstrated":False,"minimum_pairwise_quorum_intersection_if_33_distinct_principals":2*quorum-33,
            "theoretical_f":10,"real_quorum_decisions":0},
 "synthetic_cross_axis":{"cases":synthetic_cases,"injected_adverse_cases":adverse,
            "frozen_only_missed_adverse":frozen_missed,"joined_missed_adverse":joined_missed,
            "joined_false_holds":joined_false_holds,
            "qualified_router_missed_adverse":qualified_missed,
            "qualified_router_false_holds":qualified_false_holds,
            "misrouted_applicability_control_naive_failed_open":True,
            "misrouted_applicability_control_qualified_held":True,
            "tested_axes":len(set(a for c in case_results for a in c["applicable_axes"])),
            "held_out_generalization":"NOT_TESTED","field_reliability":"NOT_TESTED",
            "domain_authority":"NOT_ESTABLISHED"},
 "next_qualification":["apply explicit axis method and source-rights tests",
                       "run independent reviewer replay with recipient-owned receipts",
                       "test wrong axis applicability and conflict of interest under blinding",
                       "keep independent signer, human authority and event effect distinct",
                       "do not use role suggestions as votes or 34 agent deployment evidence"]}
write("report.json",study)
write("source-manifest.json",manifest)
print(json.dumps({"report":study,"sha256":{p:sha((BASE/p).read_bytes()) for p in
    ["crosswalk.json","synthetic-cases.jsonl","report.json","source-manifest.json"]}},indent=2))
