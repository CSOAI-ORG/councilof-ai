from datetime import date
from collections import Counter
MODELS=set("governance safety provenance continuity conformance openness machinery-conformity care cross-reality detector-interop art5-safeguard swarm affect jail".split())
FACTS=set("effect-binding provenance-controls reserve-attestation regulatory-framework distribution-integrity custody-disclosure ai-adoption-components labour-components humanoid-labour-index".split())
SUBJECTS=set("lab-practice company-practice measurer-integrity harness-fidelity interop-conformance humanoid-deployment regulator-transparency interpretability-reproducibility claim-maintenance serving-fidelity watchdog-ingest".split())
ROSTER=MODELS|FACTS|SUBJECTS
def daily_due(raw,precision,today,independent_receipt_valid=False):
    if not raw:return dict(age_days=None,due="DUE_NO_DATE",over90=None)
    try: age=(date.fromisoformat(today)-date.fromisoformat(raw)).days
    except (ValueError,TypeError):return dict(age_days=None,due="HOLD_BAD_DATE",over90=None)
    if age<0:return dict(age_days=age,due="HOLD_FUTURE_DATE",over90=False)
    if age>0:return dict(age_days=age,due="DUE_OLDER_DATE",over90=age>90)
    if precision=="NOT_AFTER":return dict(age_days=age,due="DUE_MINIMUM_AGE_ONLY",over90=False)
    return dict(age_days=0,due="VERIFIED_TODAY" if independent_receipt_valid else "DUE_UNVERIFIED_TODAY",over90=False)
def review_eligibility(source_valid,scope,hard_cap,capacity):
    return "REVIEW_ELIGIBLE_NOT_DISPATCHED" if all(x is True for x in (source_valid,scope,hard_cap,capacity)) else "HOLD_NO_QUALIFIED_EXECUTION"
def route(axis):
    if axis=="care":return "HELD_MIXED_CONSTRUCT_BANK_REITEMISE_OWNER"
    if axis=="swarm":return "HOLD_RETIRED_BANK_SEPARATE_COHORT"
    if axis=="jail":return "HOLD_SEPARATE_FROZEN_7_MODEL_COHORT"
    if axis in MODELS:return "EXISTING_FRONTIER_GROQ_FROZEN_LANE_REVIEW"
    if axis=="effect-binding":return "EXISTING_DETERMINISTIC_FACT_EVIDENCE_REPLAY_ONLY"
    if axis in FACTS:return "EXISTING_FINANCIAL_FACT_PRODUCER_REVIEW"
    if axis=="claim-maintenance":return "DISABLED_RECHECKS_OWNER_HOLD"
    return "EXISTING_SUBJECT_SOURCE_CHANGE_OBSERVATION_NOT_FRESH_AXIS"
def report(snapshot,pulses):
    rows=snapshot["axes"]; ids=[a["axis"] for a in rows]
    if len(ids)!=34 or len(set(ids))!=34 or set(ids)!=ROSTER:raise ValueError("canonical 34-axis roster mismatch")
    out=[]
    for a in rows:
        axis=a["axis"]; expected="model-comparison" if axis in MODELS else "deterministic-facts" if axis in FACTS else "measured-subject"
        if a["kind"]!=expected:raise ValueError("axis unit mismatch")
        d=daily_due(a.get("evidence_date"),a.get("precision"),snapshot["as_of_day"])
        if d["age_days"]!=a.get("age_days"):raise ValueError("source age inconsistent")
        seen=pulses.get(axis,[])
        out.append({"axis":axis,"kind":expected,"historical_measurement_n":a["n"],"historical_status":a["status"],"separation":a["separation"],"last_published_measurement_date":a.get("evidence_date"),"last_independently_valid_measurement_date":None,"precision":a.get("precision"),"age_is_minimum":a.get("age_is_minimum",False),**d,"pulse_observations":seen,"pulse_state":"OBSERVED_PULSE_NOT_BOARD_COMPARABLE" if seen else "UNOBSERVED_IN_RETAINED_PAIR","attempted_or_unrun_global":None,"existing_route":route(axis),"execution_eligibility":review_eligibility(False,False,False,False)})
    return {"source":snapshot["source"],"fetched_at":snapshot["fetched_at"],"policy":{"proposed":"DAILY_UTC_EVIDENCE_DUE","public_board_max_age_policy":snapshot["board_max_age_policy"],"no_dispatch":True},"counts":{"axes":len(out),"due_states":dict(Counter(a["due"] for a in out)),"over90":sum(a["over90"] is True for a in out),"verified_today":sum(a["due"]=="VERIFIED_TODAY" for a in out),"pulse_observed":sum(bool(a["pulse_observations"]) for a in out)},"axes":out}


def aggregate_artifacts(entries):
    """Aggregate previously retained lane folders; no new grade or board comparability."""
    from qualification import qualify_artifact
    result = {}
    keys = ("panel_planned", "recorded_attempt_rows", "missing_panel_rows",
            "transport_error_rows", "unparsed_nontransport_rows", "parsed_label_rows",
            "correct_label_rows", "legacy_n_graded")
    seen = set()
    for entry in entries:
        lane, sep, folder = entry.partition("=")
        if not sep or lane not in MODELS or not folder:
            raise ValueError("expected model lane=artifact-folder")
        artifact = qualify_artifact(folder, lane)
        binding = tuple(sorted(artifact["source_sha256"].items()))
        if binding in seen:
            raise ValueError("duplicate artifact bytes")
        seen.add(binding)
        totals = {k: sum(p[k] for p in artifact["providers"].values()) for k in keys}
        result.setdefault(lane, []).append({**totals, "source_sha256": artifact["source_sha256"],
                                           "comparable_to_board": False})
    return result


def main(argv=None):
    """Read a previously captured projection and aggregate, never fetch or dispatch."""
    import argparse, json
    from datetime import datetime, timezone
    from pathlib import Path
    parser = argparse.ArgumentParser(description="Offline GSPC daily due-state review")
    parser.add_argument("--board-projection", required=True)
    pulse_input = parser.add_mutually_exclusive_group(required=True)
    pulse_input.add_argument("--pulse-aggregate")
    pulse_input.add_argument("--groq-summary-metadata", help="Existing published aggregate metadata only; row qualification stays HOLD")
    pulse_input.add_argument("--pulse-artifact", action="append", metavar="LANE=FOLDER")
    parser.add_argument("--as-of", default=datetime.now(timezone.utc).date().isoformat())
    a = parser.parse_args(argv)
    snapshot = json.loads(Path(a.board_projection).read_text(encoding="utf-8"))
    if snapshot.get("as_of_day") != a.as_of:
        parser.error("projection date differs from review date; retain as historical only")
    metadata_review = None
    try:
        if a.groq_summary_metadata:
            from groq_summary_observation import qualify_summary_metadata
            metadata_review = qualify_summary_metadata(json.loads(Path(a.groq_summary_metadata).read_text(encoding="utf-8")))
            pulse = metadata_review["pulse_aggregate_for_existing_review"]
        else:
            pulse = (json.loads(Path(a.pulse_aggregate).read_text(encoding="utf-8")) if a.pulse_aggregate
                     else aggregate_artifacts(a.pulse_artifact))
    except (OSError, LookupError, ValueError, TypeError, AttributeError):
        parser.error("invalid or inconsistent existing pulse input")
    output = report(snapshot, pulse)
    if metadata_review is not None:
        output["groq_summary_observation"] = {k: v for k, v in metadata_review.items() if k != "pulse_aggregate_for_existing_review"}
    print(json.dumps(output, sort_keys=True, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
