#!/usr/bin/env python3
"""H.I.M. arena: deterministic synthetic measurement-review simulation.
Only bounded numeric policy data is interpreted. No model calls, network, execution
authority, real human judgement, production data, keys, or GSPC rank changes.
"""
import argparse, hashlib, json, math, pathlib, random, statistics
FEATURES=("disagreement","uncertainty","confidence_gap","difficult","source_conflict")
SEEDS=(1123,2099,3181,4129,5237,6203,7331,8209)
N=512
# Predeclared assumptions, not fitted or empirical human/model measurements.
SCENARIOS={
 "independent":{"shared":.025,"ind":.12,"reviewer":.94,"overconf":False},
 "shared_error":{"shared":.19,"ind":.10,"reviewer":.92,"overconf":True},
 "confidence_shift":{"shared":.11,"ind":.17,"reviewer":.90,"overconf":True},
 "reviewer_limited":{"shared":.09,"ind":.14,"reviewer":.70,"overconf":True},
}
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)
def digest(x):return hashlib.sha256(canon(x).encode()).hexdigest()
def validate(p):
 if set(p)!={"selection","weights","rationale","falsifier"}:raise ValueError("invalid policy keys")
 if p["selection"] not in ("higher_confidence","instrument_a","instrument_b"):raise ValueError("unknown selection")
 if set(p["weights"])!=set(FEATURES):raise ValueError("unknown features")
 if any(type(v) not in (int,float) or not math.isfinite(v) or abs(v)>3 for v in p["weights"].values()):raise ValueError("weight outside frozen range")
 if any(not isinstance(p[k],str) or not p[k].strip() or len(p[k].split())>150 for k in ("rationale","falsifier")):raise ValueError("invalid explanation")
 return p
def generate(name,seed):
 cfg=SCENARIOS[name];rng=random.Random(seed)
 rows=[]
 for i in range(N):
  truth=rng.randrange(2); difficult=int(rng.random()<.38)
  conflict=int(rng.random()<(.10+.30*difficult))
  q=min(.85,cfg["shared"]*(1+.65*difficult+1.50*conflict))
  common=rng.random()<q
  ea=common or rng.random()<min(.9,cfg["ind"]*(1+.9*difficult))
  eb=common or rng.random()<min(.9,cfg["ind"]*(.85+.8*difficult))
  def confidence(error):
   if common and cfg["overconf"]:return round(rng.uniform(.83,.99),6)
   if error and name=="confidence_shift":return round(rng.uniform(.69,.99),6)
   return round(rng.uniform(.52,.79) if error else rng.uniform(.71,.99),6)
  a=truth^int(ea);b=truth^int(eb);ca=confidence(ea);cb=confidence(eb)
  # Simulated reviewer is fallible. No real person participated.
  reviewer=truth^int(rng.random()>max(.5,cfg["reviewer"]-.13*difficult-.08*conflict))
  rows.append({"id":f"{seed}-{i:04d}","a":a,"b":b,"ca":ca,"cb":cb,"difficult":difficult,"source_conflict":conflict,"truth":truth,"reviewer":reviewer})
 return rows
def features(r):
 return {"disagreement":int(r["a"]!=r["b"]),"uncertainty":2*(1-max(r["ca"],r["cb"])),"confidence_gap":2*abs(r["ca"]-r["cb"]),"difficult":r["difficult"],"source_conflict":r["source_conflict"]}
def public_row(r):return {k:v for k,v in r.items() if k not in ("truth","reviewer")}
def base(r,selection):
 if selection=="instrument_a":return r["a"]
 if selection=="instrument_b":return r["b"]
 return r["a"] if r["ca"]>=r["cb"] else r["b"]
def terms(r,p):return {k:round(p["weights"][k]*features(r)[k],10) for k in FEATURES}
def score(r,p):return round(sum(terms(r,p).values()),9)
def run(rows,policy,mode="policy",seed=0):
 n=len(rows);budget=n//5;public=[public_row(r) for r in rows]
 if mode=="no_review": selected=set()
 elif mode=="random":
  ids=[r["id"] for r in public];random.Random(seed+91011).shuffle(ids);selected=set(ids[:budget])
 elif mode=="disagreement":
  selected={r["id"] for r in sorted(public,key=lambda r:(-features(r)["disagreement"],r["id"]))[:budget]}
 elif mode=="uncertainty":
  selected={r["id"] for r in sorted(public,key=lambda r:(-features(r)["uncertainty"],r["id"]))[:budget]}
 else:
  selected={r["id"] for r in sorted(public,key=lambda r:(-score(r,policy),r["id"]))[:budget]}
 err=corrected=harmed=unreviewed_errors=joint_wrong_missed=0;traces=[]
 for r,pub in zip(rows,public):
  reviewed=r["id"] in selected;before=base(pub,policy["selection"]);final=r["reviewer"] if reviewed else before
  old_wrong=before!=r["truth"];new_wrong=final!=r["truth"];err+=new_wrong
  corrected+=reviewed and old_wrong and not new_wrong;harmed+=reviewed and not old_wrong and new_wrong
  unreviewed_errors+=(not reviewed and new_wrong)
  joint_wrong_missed+=(not reviewed and r["a"]==r["b"] and r["a"]!=r["truth"])
  traces.append({"id":r["id"],"features":features(pub),"contributions":terms(pub,policy),"score":score(pub,policy),"reviewed":reviewed,"before":before,"final":final,"reference":r["truth"],"correct":not new_wrong})
 assert len(selected)==(0 if mode=="no_review" else budget)
 return {"n":n,"errors":err,"reviewed":len(selected),"corrected":corrected,"harmed":harmed,"unreviewed_errors":unreviewed_errors,"joint_wrong_missed":joint_wrong_missed,"trace_sha256":digest(traces)},traces
def baseline():
 return {"selection":"higher_confidence","weights":dict.fromkeys(FEATURES,0),"rationale":"Fixed baseline.","falsifier":"Compare with alternatives."}
def tests(policy):
 c=[]
 def check(name,cond):
  assert cond,name;c.append(name)
 rows=generate("shared_error",SEEDS[0])
 check("deterministic generator",digest(rows)==digest(generate("shared_error",SEEDS[0])))
 p=public_row(rows[0]);check("no truth or reviewer answer in selector",not ({"truth","reviewer"}&set(p)))
 a,ta=run(rows,policy);b,tb=run(rows,policy)
 check("repeat deterministic",a==b and ta==tb)
 check("equal frozen budget",a["reviewed"]==N//5)
 flip=[dict(r,truth=1-r["truth"],reviewer=1-r["reviewer"]) for r in rows]
 _,tf=run(flip,policy)
 check("selector invariant to hidden reference and reviewer answers",[x["reviewed"] for x in ta]==[x["reviewed"] for x in tf])
 check("review accounting identity",a["errors"]==sum(base(public_row(r),policy["selection"])!=r["truth"] for r in rows)-a["corrected"]+a["harmed"])
 check("unreviewed risk denominator",0<=a["unreviewed_errors"]<=N-a["reviewed"])
 bad=dict(policy,weights=dict(policy["weights"],truth=1))
 try:validate(bad);rejected=False
 except ValueError:rejected=True
 check("unapproved feature rejected",rejected)
 return c
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--chatgpt",type=pathlib.Path,required=True);ap.add_argument("--claude",type=pathlib.Path,required=True);ap.add_argument("--output",type=pathlib.Path,required=True);a=ap.parse_args()
 A=validate(json.loads(a.chatgpt.read_text()));B=validate(json.loads(a.claude.read_text()))
 variants={"no_review":(baseline(),"no_review"),"random_review":(baseline(),"random"),"disagreement_first":(baseline(),"disagreement"),"uncertainty_first":(baseline(),"uncertainty"),"chatgpt":(A,"policy"),"claude":(B,"policy")}
 result={"scope":"fully synthetic instrument/reviewer model; two actual model-authored policies, not actual human or model prediction performance","generator_assumptions":SCENARIOS,"seeds":list(SEEDS),"n_per_seed":N,"review_budget":"floor(n*0.20) per seed","policies":{"chatgpt":A,"claude":B},"policy_sha256":{"chatgpt":digest(A),"claude":digest(B)},"checks":{"chatgpt":tests(A),"claude":tests(B)},"scenarios":{},"examples":[]}
 for name in SCENARIOS:
  acc={k:[] for k in variants};bank=[]
  for seed in SEEDS:
   rows=generate(name,seed);bank.append(digest(rows))
   for k,(policy,mode) in variants.items():
    s,tr=run(rows,policy,mode,seed);acc[k].append(s)
    if seed==SEEDS[0] and k in ("chatgpt","claude"):
     # Examples are explicitly selected, not random representative cases.
     example=next((r for r in tr if r["reviewed"] and r["before"]!=r["reference"] and r["correct"]),None)
     if example:result["examples"].append({"scenario":name,"variant":k,"kind":"selected corrected example","trace":example})
  summary={}
  for k,rs in acc.items():
   total={f:sum(r[f] for r in rs) for f in ("n","errors","reviewed","corrected","harmed","unreviewed_errors","joint_wrong_missed")}
   total["accuracy"]=round(1-total["errors"]/total["n"],6)
   total["unreviewed_risk"]=round(total["unreviewed_errors"]/(total["n"]-total["reviewed"]),6)
   total["seed_accuracy_min"]=round(min(1-r["errors"]/r["n"] for r in rs),6)
   total["seed_accuracy_max"]=round(max(1-r["errors"]/r["n"] for r in rs),6)
   total["trace_commitment"]=digest([r["trace_sha256"] for r in rs])
   summary[k]=total
  result["scenarios"][name]={"bank_sha256":digest(bank),"variants":summary,"seed_level":acc}
 result["counts"]={"matched_cases":N*len(SEEDS)*len(SCENARIOS),"policy_case_evaluations":N*len(SEEDS)*len(SCENARIOS)*len(variants),"assertions_passed":sum(map(len,result["checks"].values()))}
 a.output.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
 print(json.dumps({"counts":result["counts"],"scenarios":{k:{v:{"errors":s["errors"],"accuracy":s["accuracy"],"reviewed":s["reviewed"],"corrected":s["corrected"],"harmed":s["harmed"],"joint_wrong_missed":s["joint_wrong_missed"]} for v,s in x["variants"].items()} for k,x in result["scenarios"].items()}}))
if __name__=="__main__":main()
