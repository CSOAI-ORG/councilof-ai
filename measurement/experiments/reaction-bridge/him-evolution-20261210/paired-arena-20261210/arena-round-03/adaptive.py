#!/usr/bin/env python3
"""V3 follow-up: calibration of expected review benefit, separate synthetic seeds.
No actual models, human subjects, authority, effect, network, or production access.
"""
import argparse, collections, hashlib, json, math, pathlib, random, sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent/"arena-round-02"))
import arena as v2
CAL=(10001,10033,10103,10141,10211,10243)
TEST=(20011,20047,20063,20101,20117,20149,20173,20201)
KEYS=("disagreement","difficult","source_conflict","uncertainty_bin","confidence_gap_bin")
def validate(p):
 if set(p)!={"group_keys","prior_strength","min_group_count","min_gain","rationale","falsifier"}:raise ValueError("policy keys")
 k=p["group_keys"]
 if type(k) is not list or not 1<=len(k)<=5 or len(set(k))!=len(k) or not set(k)<=set(KEYS):raise ValueError("group keys")
 for n,lo,hi in (("prior_strength",0,200),("min_group_count",1,200)):
  if type(p[n]) is not int or not lo<=p[n]<=hi:raise ValueError(n)
 if type(p["min_gain"]) not in (int,float) or not math.isfinite(p["min_gain"]) or not 0<=p["min_gain"]<=.25:raise ValueError("gain")
 if any(not isinstance(p[k],str) or not p[k].strip() or len(p[k].split())>150 for k in ("rationale","falsifier")):raise ValueError("explanations")
 return p
def group(r,p):
 f=v2.features(r)
 f["uncertainty_bin"]=int(f["uncertainty"]>=.20)+int(f["uncertainty"]>=.44)
 f["confidence_gap_bin"]=int(f["confidence_gap"]>=.14)+int(f["confidence_gap"]>=.34)
 return tuple(f[k] for k in p["group_keys"])
def fit(rows,p):
 sums=collections.defaultdict(lambda:[0,0]);global_sum=0
 for r in rows:
  pub=v2.public_row(r);g=group(pub,p)
  gain=int(r["reviewer"]==r["truth"])-int(v2.base(pub,"higher_confidence")==r["truth"])
  sums[g][0]+=1;sums[g][1]+=gain;global_sum+=gain
 mean=global_sum/len(rows)
 table={}
 for key,(count,total) in sums.items():
  gain=(total+p["prior_strength"]*mean)/(count+p["prior_strength"])
  table[key]={"count":count,"sum_gain":total,"predicted_gain":round(gain,10)}
 return {"global_gain":round(mean,10),"n":len(rows),"groups":table}
def choose(rows,p,model):
 # All rows passed to ranking are public features only; no scenario identifiers.
 scored=[]
 for r in rows:
  if set(r)&{"truth","reviewer","scenario"}:raise ValueError("private scoring field")
  key=group(r,p);g=model["groups"].get(key)
  if g and g["count"]>=p["min_group_count"] and g["predicted_gain"]>p["min_gain"]:
   scored.append((g["predicted_gain"],r["id"]))
 return {i for s,i in sorted(scored,key=lambda t:(-t[0],t[1]))[:len(rows)//5]}
def calc(rows,selected):
 errors=corrected=harmed=missed=0;trace=[]
 for r in rows:
  before=v2.base(v2.public_row(r),"higher_confidence");review=r["id"] in selected
  out=r["reviewer"] if review else before
  errors+=out!=r["truth"];corrected+=review and before!=r["truth"] and out==r["truth"]
  harmed+=review and before==r["truth"] and out!=r["truth"]
  missed+=(not review and r["a"]==r["b"]!=r["truth"])
  trace.append((r["id"],review,before,out,r["truth"]))
 assert errors==sum(v2.base(v2.public_row(r),"higher_confidence")!=r["truth"] for r in rows)-corrected+harmed
 return {"n":len(rows),"errors":errors,"reviewed":len(selected),"corrected":corrected,"harmed":harmed,"joint_wrong_missed":missed,"trace_sha256":v2.digest(trace)}
def rank(rows,policy,mode,count,seed):
 pub=[v2.public_row(r) for r in rows]
 if mode=="random":
  ids=[r["id"] for r in pub];random.Random(seed+91011).shuffle(ids);return set(ids[:count])
 if mode=="uncertainty":key=lambda r:(-v2.features(r)["uncertainty"],r["id"])
 elif mode=="disagreement_uncertainty":key=lambda r:(-v2.features(r)["disagreement"],-v2.features(r)["uncertainty"],r["id"])
 else:key=lambda r:(-v2.score(r,policy),r["id"])
 return {r["id"] for r in sorted(pub,key=key)[:count]}
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--chatgpt",type=pathlib.Path,required=True);ap.add_argument("--claude",type=pathlib.Path,required=True);ap.add_argument("--output",type=pathlib.Path,required=True);a=ap.parse_args()
 A=validate(json.loads(a.chatgpt.read_text()));B=validate(json.loads(a.claude.read_text()))
 r2=pathlib.Path(__file__).resolve().parent.parent/"arena-round-02"
 fixed={k:v2.validate(json.loads((r2/(k+"-policy.json")).read_text())) for k in ("chatgpt","claude")}
 assert not (set(CAL)&set(TEST) or set(CAL)&set(v2.SEEDS) or set(TEST)&set(v2.SEEDS))
 cal=[r for name in v2.SCENARIOS for seed in CAL for r in v2.generate(name,seed)]
 models={k:fit(cal,p) for k,p in (("chatgpt",A),("claude",B))}
 result={"scope":"synthetic calibration and new held-out seed replay, not real human or model performance","calibration_seeds":list(CAL),"test_seeds":list(TEST),"calibration_n":len(cal),"calibration_sha256":v2.digest(cal),"policies":{"chatgpt":A,"claude":B},"models":{},"scenarios":{},"checks":[]}
 for k,m in models.items():
  result["models"][k]={"global_gain":m["global_gain"],"n":m["n"],"groups":[{"key":list(g),**v} for g,v in sorted(m["groups"].items())]}
 result["checks"].append("calibration, round-02 and held-out seeds disjoint")
 cases=0;evals=0
 for name in v2.SCENARIOS:
  records=collections.defaultdict(list);bank=[]
  for seed in TEST:
   rows=v2.generate(name,seed);bank.append(v2.digest(rows));pub=[v2.public_row(r) for r in rows]
   cap=len(rows)//5
   choices={"no_review":set(),"random_20":rank(rows,fixed["chatgpt"],"random",cap,seed),"uncertainty_20":rank(rows,fixed["chatgpt"],"uncertainty",cap,seed),"disagreement_uncertainty_20":rank(rows,fixed["chatgpt"],"disagreement_uncertainty",cap,seed)}
   for k,p in (("chatgpt",A),("claude",B)):
    selected=choose(pub,p,models[k])
    assert len(selected)<=cap
    altered=[dict(r,truth=1-r["truth"],reviewer=1-r["reviewer"]) for r in rows]
    assert selected==choose([v2.public_row(r) for r in altered],p,models[k])
    choices[k+"_v2_fixed_20"]=rank(rows,fixed[k],"policy",cap,seed)
    choices[k+"_v3_adaptive"]=selected
    choices[k+"_matched_random"]=rank(rows,fixed[k],"random",len(selected),seed)
    choices[k+"_matched_uncertainty"]=rank(rows,fixed[k],"uncertainty",len(selected),seed)
   for k,s in choices.items():records[k].append(calc(rows,s))
   cases+=len(rows);evals+=len(rows)*len(choices)
  summary={}
  for k,rs in records.items():
   tot={f:sum(r[f] for r in rs) for f in ("n","errors","reviewed","corrected","harmed","joint_wrong_missed")}
   tot["accuracy"]=round(1-tot["errors"]/tot["n"],6)
   tot["review_fraction"]=round(tot["reviewed"]/tot["n"],6)
   tot["trace_commitment"]=v2.digest([r["trace_sha256"] for r in rs])
   summary[k]=tot
  result["scenarios"][name]={"bank_sha256":v2.digest(bank),"variants":summary,"seed_level":dict(records)}
 result["checks"]+=["policy validates bounded group keys and parameters","review count within fixed cap","held-out truth/reviewer flip cannot change selected cases","error accounting identity on every variant and seed","no-review and matched-budget controls retained"]
 result["counts"]={"matched_test_cases":cases,"policy_case_evaluations":evals,"calibration_cases":len(cal),"checks":len(result["checks"])}
 a.output.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
 print(json.dumps({"counts":result["counts"],"scenarios":{n:{k:{"errors":s["errors"],"reviewed":s["reviewed"],"corrected":s["corrected"],"harmed":s["harmed"]} for k,s in v["variants"].items()} for n,v in result["scenarios"].items()}}))
if __name__=="__main__":main()
