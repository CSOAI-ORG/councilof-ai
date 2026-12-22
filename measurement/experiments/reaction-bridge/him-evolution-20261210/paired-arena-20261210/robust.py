#!/usr/bin/env python3
"""Post-round-03 robustness diagnostic with new test seeds.
Stratum labels used for calibration only; inference sees no scenario or truth.
Simulated reviewer, not a human qualification or production policy.
"""
import argparse, collections, json, pathlib, sys, math
ROOT=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/"arena-round-03"))
import adaptive as v3
v2=v3.v2
SEEDS=(30011,30047,30059,30103,30119,30133,30161,30203)
KEYS=["disagreement","difficult","source_conflict","uncertainty_bin"]
MIN_STRATUM_N=30
MARGIN=.03
# conservative one standard-error margin, NOT a formal simultaneous confidence bound.
def fit_robust(by_stratum):
 tables={}
 for name,rows in by_stratum.items():
  groups=collections.defaultdict(list)
  p={"group_keys":KEYS}
  for r in rows:
   pub=v2.public_row(r);g=v3.group(pub,p)
   gain=int(r["reviewer"]==r["truth"])-int(v2.base(pub,"higher_confidence")==r["truth"])
   groups[g].append(gain)
  tables[name]={}
  for g,vals in groups.items():
   n=len(vals);mean=sum(vals)/n
   var=sum((v-mean)**2 for v in vals)/max(1,n-1)
   se=math.sqrt(var/n)
   tables[name][g]={"n":n,"mean":round(mean,10),"screened_gain":round(mean-se,10)}
 return tables
def select(rows,tables):
 scored=[]
 for r in rows:
  assert not ({"truth","reviewer","scenario"}&set(r))
  g=v3.group(r,{"group_keys":KEYS})
  vals=[t.get(g) for t in tables.values()]
  if all(x is not None and x["n"]>=MIN_STRATUM_N for x in vals):
   worst=min(x["screened_gain"] for x in vals)
   if worst>MARGIN:scored.append((worst,r["id"]))
 return {i for _,i in sorted(scored,key=lambda t:(-t[0],t[1]))[:len(rows)//5]}
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--output",type=pathlib.Path,required=True);a=ap.parse_args()
 assert not set(SEEDS)&(set(v2.SEEDS)|set(v3.CAL)|set(v3.TEST))
 policies={k:v3.validate(json.loads((ROOT/"arena-round-03"/(k+"-policy.json")).read_text())) for k in ("chatgpt","claude")}
 fixed=v2.validate(json.loads((ROOT/"arena-round-02"/"chatgpt-policy.json").read_text()))
 cal={name:[r for seed in v3.CAL for r in v2.generate(name,seed)] for name in v2.SCENARIOS}
 models={k:v3.fit([r for rs in cal.values() for r in rs],p) for k,p in policies.items()}
 tables=fit_robust(cal)
 result={"scope":"post-round-03 synthetic robustness diagnostic, new seeds; calibration stratification is known in simulator, no regime available at inference; not real reviewer qualification","seeds":list(SEEDS),"calibration_seeds":list(v3.CAL),"min_per_stratum":MIN_STRATUM_N,"screening_margin":MARGIN,"group_keys":KEYS,"scenarios":{},"calibration_tables":{k:[{"group":list(g),**x} for g,x in sorted(t.items())] for k,t in tables.items()}}
 for name in v2.SCENARIOS:
  acc=collections.defaultdict(list);pins=[]
  for seed in SEEDS:
   rows=v2.generate(name,seed);pins.append(v2.digest(rows));pub=[v2.public_row(r) for r in rows];cap=len(rows)//5
   robust=select(pub,tables)
   altered=[dict(r,truth=1-r["truth"],reviewer=1-r["reviewer"]) for r in rows]
   assert robust==select([v2.public_row(r) for r in altered],tables)
   assert len(robust)<=cap
   choices={"no_review":set(),"random_20":v3.rank(rows,fixed,"random",cap,seed),"robust_v3_1":robust,"robust_matched_random":v3.rank(rows,fixed,"random",len(robust),seed),"robust_matched_uncertainty":v3.rank(rows,fixed,"uncertainty",len(robust),seed)}
   for k,p in policies.items():choices[k+"_v3_adaptive"]=v3.choose(pub,p,models[k])
   for k,s in choices.items():acc[k].append(v3.calc(rows,s))
  variants={}
  for k,rs in acc.items():
   tot={f:sum(r[f] for r in rs) for f in ("n","errors","reviewed","corrected","harmed","joint_wrong_missed")}
   tot["trace_commitment"]=v2.digest([r["trace_sha256"] for r in rs]);variants[k]=tot
  result["scenarios"][name]={"bank_sha256":v2.digest(pins),"variants":variants,"seed_level":dict(acc)}
 result["counts"]={"matched_cases":len(SEEDS)*v2.N*len(v2.SCENARIOS),"policy_case_evaluations":len(SEEDS)*v2.N*len(v2.SCENARIOS)*7}
 a.output.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
 print(json.dumps({"counts":result["counts"],"scenarios":{n:{k:{"errors":s["errors"],"reviewed":s["reviewed"],"corrected":s["corrected"],"harmed":s["harmed"]} for k,s in x["variants"].items()} for n,x in result["scenarios"].items()}}))
if __name__=="__main__":main()
