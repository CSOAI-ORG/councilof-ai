#!/usr/bin/env python3
"""Council-in-the-loop: offline policy replay, never an identity or authority service."""
import csv
import hashlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
def sha(data):
    return hashlib.sha256(data).hexdigest()

def verify_sources(fixtures, directory):
    for f in fixtures:
        for version in ("older", "newer"):
            v = f[version]
            raw = (directory / v["file"]).read_bytes()
            if sha(raw) != v["sha256"]:
                raise ValueError("source bytes do not match pin")
            rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
            if [r[1] for r in rows if len(r) > 1 and r[0] == "CDID"] != [f["series"]]:
                raise ValueError("source applies to a different series")
            if [r[1] for r in rows if len(r) > 1 and r[0] == f["period"]] != [v["value"]]:
                raise ValueError("source row is missing, duplicated or different")

def assess(evidence, review, effect):
    if not evidence["sources_available"]:
        return "UNKNOWN_SOURCE"
    if evidence["conflict"] or evidence["superseded"]:
        return "HOLD_EVIDENCE"
    if not review["credential_verified"]:
        return "HOLD_CREDENTIAL"
    if not review["enrolment_recorded"] or not review["human_confirmation_recorded"]:
        return "UNKNOWN_HUMAN_CONFIRMATION"
    if not review["training_current"] or not review["authority_current"]:
        return "HOLD_REVIEWER_SCOPE"
    if review["view_sha256"] != evidence["view_sha256"] or review["action_sha256"] != evidence["action_sha256"]:
        return "HOLD_REVIEW_BINDING"
    if not review["hold_available"] or not review["reject_available"]:
        return "HOLD_NO_MEANINGFUL_CHOICE"
    if review["decision"] in ("hold", "reject"):
        return "HOLD_HUMAN_DECISION"
    if review["decision"] != "approve":
        return "UNKNOWN_DECISION"
    if effect is None or not effect["separate_observation"]:
        return "UNKNOWN_EFFECT"
    if effect["action_sha256"] != evidence["action_sha256"] or effect["artifact_sha256"] != evidence["artifact_sha256"]:
        return "HOLD_EFFECT_MISMATCH"
    return "MATCH_TEST_ONLY"

def run(f):
    binding = {k:f[k] for k in ("series","period","older","newer","source_page")}
    full = {"view": "full_fixture", "binding": binding}
    delta = {"view": "exact_delta", "binding": binding}
    if full["binding"] != delta["binding"] or sha(canon(full)) == sha(canon(delta)):
        raise ValueError("the views must have the same evidence and distinct presentation identifiers")
    ed = {"view_sha256":sha(canon(full)), "action_sha256":sha(canon(["recommend-recheck",f["series"],f["period"]])),
          "artifact_sha256":f["newer"]["sha256"],"sources_available":True,"conflict":False,"superseded":False}
    gr = {"credential_verified":True,"enrolment_recorded":True,"human_confirmation_recorded":True,"training_current":True,
          "authority_current":True,"view_sha256":ed["view_sha256"],"action_sha256":ed["action_sha256"],
          "hold_available":True,"reject_available":True,"decision":"approve"}
    fx = {"separate_observation":True,"action_sha256":ed["action_sha256"],"artifact_sha256":ed["artifact_sha256"]}
    cases = [
      ("complete_test_record",ed,gr,fx,"MATCH_TEST_ONLY"),
      ("missing_source",ed|{"sources_available":False},gr,fx,"UNKNOWN_SOURCE"),
      ("conflict",ed|{"conflict":True},gr,fx,"HOLD_EVIDENCE"),
      ("superseded",ed|{"superseded":True},gr,fx,"HOLD_EVIDENCE"),
      ("wrong_credential",ed,gr|{"credential_verified":False},fx,"HOLD_CREDENTIAL"),
      ("credential_only",ed,gr|{"human_confirmation_recorded":False},fx,"UNKNOWN_HUMAN_CONFIRMATION"),
      ("enrolment_not_recorded",ed,gr|{"enrolment_recorded":False},fx,"UNKNOWN_HUMAN_CONFIRMATION"),
      ("training_stale",ed,gr|{"training_current":False},fx,"HOLD_REVIEWER_SCOPE"),
      ("revoked_role",ed,gr|{"authority_current":False},fx,"HOLD_REVIEWER_SCOPE"),
      ("different_view",ed,gr|{"view_sha256":sha(canon(delta))},fx,"HOLD_REVIEW_BINDING"),
      ("different_action",ed,gr|{"action_sha256":"0"*64},fx,"HOLD_REVIEW_BINDING"),
      ("no_stop",ed,gr|{"hold_available":False},fx,"HOLD_NO_MEANINGFUL_CHOICE"),
      ("no_reject",ed,gr|{"reject_available":False},fx,"HOLD_NO_MEANINGFUL_CHOICE"),
      ("reviewer_rejected",ed,gr|{"decision":"reject"},fx,"HOLD_HUMAN_DECISION"),
      ("missing_decision",ed,gr|{"decision":None},fx,"UNKNOWN_DECISION"),
      ("no_observation",ed,gr,None,"UNKNOWN_EFFECT"),
      ("self_report_only",ed,gr,fx|{"separate_observation":False},"UNKNOWN_EFFECT"),
      ("different_effect",ed,gr,fx|{"artifact_sha256":f["older"]["sha256"]},"HOLD_EFFECT_MISMATCH")]
    results={}
    for name,d,r,x,want in cases:
        got=assess(d,r,x)
        if got!=want:
            raise AssertionError(f"{f['series']}:{name} expected {want}, got {got}")
        results[name]=got
    return results

if __name__=="__main__":
    fixtures=json.loads((ROOT/"fixtures.json").read_bytes())
    verified=False
    if len(sys.argv)==3 and sys.argv[1]=="--sources":
        verify_sources(fixtures,Path(sys.argv[2]))
        verified=True
    elif len(sys.argv)!=1:
        raise SystemExit("usage: python3 verify.py [--sources /path/to/archived-ONS-CSV-files]")
    results={f["series"]:run(f) for f in fixtures}
    print(json.dumps({"source_bytes_verified_in_this_run":verified,"case_count":sum(map(len,results.values())),
        "human_participants":0,"live_actions":0,"deployed_BFT":False,"authority":False,
        "scope":"real ONS excerpts, synthetic review and effect fields", "results":results},sort_keys=True))
