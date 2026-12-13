#!/usr/bin/env python3
"""Offline receiver check of retained public-data predictions.
No model calls, source retrieval, signing, certification or authority decision.
"""
import argparse, hashlib, json, math, pathlib, sys
def verify(raw, expected):
 digest=hashlib.sha256(raw).hexdigest()
 if digest!=expected:raise ValueError("ARTIFACT_DIGEST_MISMATCH")
 x=json.loads(raw)
 if x.get("schema")!="csoai.research-replay-example/0.1":raise ValueError("SCHEMA")
 rows=x["rows"];folds=x["calibration_best"]
 if len(rows)!=2000 or set(folds)!=set(map(str,range(5))):raise ValueError("SAMPLE_COUNT")
 ids=set();tot={k:{"correct":0,"corrected":0,"harmed":0,"acquisitions":0} for k in ("baseline","adaptive","uncertainty")}
 for fold in range(5):
  rr=[r for r in rows if r["fold"]==fold]
  if len(rr)!=400 or folds[str(fold)] not in "CDEF":raise ValueError("FOLD")
  for r in rr:
   if type(r["id"])!=int or r["id"] in ids or not 0<=r["id"]<2000:raise ValueError("IDENTITY")
   ids.add(r["id"])
   if type(r["truth"])!=int or type(r["baseline"])!=int or not 0<=r["truth"]<10 or not 0<=r["baseline"]<10:raise ValueError("LABEL")
   if not isinstance(r["confidence"],(int,float)) or not math.isfinite(r["confidence"]) or not 0<=r["confidence"]<=1:raise ValueError("CONFIDENCE")
   if len(r["gains"])!=4 or not all(type(g) in (int,float) and math.isfinite(g) and -1<=g<=1 for g in r["gains"]):raise ValueError("GAIN")
   if set(r["predictions"])!=set("CDEF") or not all(type(v)==int and 0<=v<10 for v in r["predictions"].values()):raise ValueError("PREDICTIONS")
  adaptive={r["id"]:"CDEF"[r["gains"].index(max(r["gains"]))] for r in sorted(rr,key=lambda r:(-max(r["gains"]),r["id"]))[:80] if max(r["gains"])>0}
  uncertainty={r["id"]:folds[str(fold)] for r in sorted(rr,key=lambda r:(r["confidence"],r["id"]))[:80]}
  for r in rr:
   if r["retained_adaptive"]!=adaptive.get(r["id"],"-"):raise ValueError("ADAPTIVE_SELECTION")
   for k,sel in (("baseline",{}),("adaptive",adaptive),("uncertainty",uncertainty)):
    used=r["id"] in sel
    pred=r["predictions"][sel[r["id"]]] if used else r["baseline"]
    old=r["baseline"]==r["truth"];new=pred==r["truth"]
    s=tot[k];s["correct"]+=new;s["corrected"]+=new and not old;s["harmed"]+=old and not new;s["acquisitions"]+=used
 if ids!=set(range(2000)):raise ValueError("MISSING_ID")
 for v in tot.values():
  v["errors"]=2000-v["correct"]
  if v["correct"]-tot["baseline"]["correct"]!=v["corrected"]-v["harmed"]:raise ValueError("ACCOUNTING")
 if tot!=x["expected"]:raise ValueError("REPORTED_RESULT_MISMATCH")
 return {"result":"REPLAY_MATCH","sha256":digest,"n":2000,"results":tot,"scope":"recompute recorded predictions and selection/accounting only; does not retrain models, authenticate acquisition, establish accuracy on new data, approve action, or prove purchaser acceptance"}
def main():
 p=argparse.ArgumentParser();p.add_argument("artifact",type=pathlib.Path);p.add_argument("--expected-sha256",required=True);a=p.parse_args()
 try: print(json.dumps(verify(a.artifact.read_bytes(),a.expected_sha256),indent=2));return 0
 except (ValueError,KeyError,TypeError,IndexError,OverflowError) as e:print("HOLD:",str(e));return 1
if __name__=="__main__":sys.exit(main())
