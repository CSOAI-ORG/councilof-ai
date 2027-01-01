"""Private additive adapter for already-published summary metadata only, not row qualification."""
from __future__ import annotations
import hashlib, json, re
from qualification import transport_parse_qualification
from gspc_daily_freshness import MODELS

COUNTERS=("panel_planned","recorded_attempt_rows","missing_panel_rows","transport_error_rows",
          "unparsed_nontransport_rows","parsed_label_rows","correct_label_rows")
PROVIDERS=frozenset({"groq:allam-2-7b","groq:openai/gpt-oss-120b","groq:openai/gpt-oss-20b","groq:qwen/qwen3.8-27b"})
HEX64=re.compile(r"^[0-9a-f]{64}$")

def qualify_summary_metadata(x):
    # Exact planned lane listing from retained artifact. A missing summary is not evidence of an unrun job.
    p=x["plan"]; others=p["planned_lane_names"]
    if type(others) is not list or len(others)!=len(set(others)) or "governance" in others or any(v not in MODELS for v in others):
        raise ValueError("invalid lane plan")
    plan_bytes=("\n".join(others)+"\n").encode()
    if len(plan_bytes)!=p["bytes"] or hashlib.sha256(plan_bytes).hexdigest()!=p["sha256"]:
        raise ValueError("plan metadata mismatch")
    planned=["governance",*others]
    if not HEX64.fullmatch(x["artifact_sha256"]): raise ValueError("artifact pin missing")
    observed={}; seen=set()
    for s in x["summaries"]:
        lane=s["lane"]; digest=s["summary_sha256"]
        if lane not in planned or lane in observed or digest in seen or not HEX64.fullmatch(digest):
            raise ValueError("duplicate, unknown or unpinned summary")
        if s["comparable_to_board"] is not False:
            raise ValueError("board-comparable claim not admitted")
        nplan=s["panel"]["n"]
        if type(nplan) is not int or nplan<=0 or nplan>s["panel"]["limit"] or type(s["panel"]["offset"]) is not int or s["panel"]["offset"]<0:
            raise ValueError("invalid panel")
        if set(s["providers"])!=PROVIDERS:raise ValueError("roster mismatch")
        seen.add(digest)
        details={}
        for name,v in s["providers"].items():
            n,u,t,c=v["n"],v["unparsed"],v["transport_errors"],v["correct"]
            detail=transport_parse_qualification(n,u,t,c,nplan)
            legacy=n if lane=="governance" else n-u
            if type(v["n_graded"]) is not int or v["n_graded"]!=legacy:
                raise ValueError("legacy denominator mismatch")
            if not (0<=v["parse_rate"]<=1) or abs(v["parse_rate"]-((n-u)/n if n else 0))>0.000051:
                raise ValueError("summary parse rate mismatch")
            if v["status"]=="UNREACHABLE" and detail["parsed_label_rows"]!=0:raise ValueError("unreachable route has parsed labels")
            if v["status"] not in ("LIVE","UNREACHABLE"):raise ValueError("unsupported status")
            if v["identity_scope"]!="REQUESTED_ROUTE_ONLY_NO_WEIGHT_PIN":raise ValueError("identity scope mismatch")
            detail.update(legacy_n_graded=legacy,legacy_denominator_kind="ALL_RECORDED_ROWS" if lane=="governance" else "PARSED_LABEL_ROWS",
                          provider_status=v["status"],identity_scope=v["identity_scope"],reason_category=v["reason_category"])
            details[name]=detail
        totals={k:sum(r[k] for r in details.values()) for k in COUNTERS}
        totals["legacy_n_graded"]=sum(r["legacy_n_graded"] for r in details.values())
        observed[lane]={"source_kind":"PUBLISHED_SUMMARY_METADATA_ONLY","source_sha256":{"summary.json":digest},
                        "source_run_id":s["run_id"],"bank":s["bank"],"started_at":s["started_at"],"finished_at":s["finished_at"],
                        "row_reconciliation":"HOLD_RAW_ROW_EVIDENCE_NOT_READ","comparable_to_board":False,
                        "independent_measurement_valid":False,"no_dispatch":True,"provider_details":details,**totals,
                        "legacy_denominator_kind":"ALL_RECORDED_ROWS" if lane=="governance" else "PARSED_LABEL_ROWS"}
    missing=[v for v in planned if v not in observed]
    daily={lane:[r] for lane,r in observed.items()}
    summary_totals={k:sum(r[k] for r in observed.values()) for k in COUNTERS}
    # Other totals are observation counts. Do not pool legacy n_graded or accuracy across different graders.
    return {"artifact_id":x["artifact_id"],"workflow_run_id":x["workflow_run_id"],"artifact_sha256":x["artifact_sha256"],
            "observed_lane_count":len(observed),"planned_lane_count":len(planned),"missing_summary_lanes":[{"lane":v,"state":"UNRUN_OR_ARTIFACT_MISSING_UNCHECKABLE","attempts":None} for v in missing],
            "aggregate_counts":summary_totals,"legacy_score_pooling":"PROHIBITED_MIXED_DENOMINATORS_AND_GRADERS",
            "row_qualification":"HOLD","board_promotion":"NONE","pulse_aggregate_for_existing_review":daily,
            "identity_scope":"REQUESTED_ROUTE_ONLY_NO_WEIGHT_PIN","no_dispatch":True}

if __name__=="__main__":
    import sys
    from pathlib import Path
    print(json.dumps(qualify_summary_metadata(json.loads(Path(sys.argv[1]).read_bytes())),indent=2,sort_keys=True))
