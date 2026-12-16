#!/usr/bin/env python3
"""Descriptive Williams-Beer I_min PID on categorical out-of-fold predictions.
Finite empirical distributions, one PID definition, not causal information or proof of novelty.
"""
import json, pathlib, hashlib, sys
import numpy as np
root=pathlib.Path(__file__).resolve().parent
source=root.parent/"uci-multiview"/"predictions.json"
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(n,x):(root/n).write_text(json.dumps(x,sort_keys=True,indent=2)+"\n")
protocol={"input":sha(source),"target":"published digit labels","sources":"out-of-fold A and B categorical predictions; separately A and C and B and C","estimator":"Williams-Beer I_min empirical specific-information redundancy in bits; no smoothing","control":"200 fixed-seed permutations of second prediction source across samples; breaks alignment and target relationship; descriptive finite-sample null, not a matched-marginal PID null or significance test","limitations":"one empirical estimator; categories and shared training induce dependence; already explored dataset; no generalization or causal claim"}
dump("protocol.json",protocol);print("FROZEN_PID",sha(root/"protocol.json"),flush=True)
x=json.loads(source.read_text());y=np.array(x["labels"],dtype=int);assert len(y)==2000
def specific(t,s):
 n=len(t);nt=int(t.max())+1;ns=int(s.max())+1
 joint=np.bincount(t*ns+s,minlength=nt*ns).reshape(nt,ns).astype(float)
 p=joint/n;pt=p.sum(1);ps=p.sum(0)
 cond=np.divide(p,pt[:,None],out=np.zeros_like(p),where=pt[:,None]>0)
 r=np.divide(cond,ps[None,:],out=np.ones_like(p),where=ps[None,:]>0)
 term=np.zeros_like(p);mask=cond>0;term[mask]=cond[mask]*np.log2(r[mask])
 return pt,term.sum(1)
def pid(y,a,b):
 pt,ia=specific(y,a);qt,ib=specific(y,b)
 assert np.allclose(pt,qt)
 _,ij=specific(y,a*(int(b.max())+1)+b)
 ma=float(pt@ia);mb=float(pt@ib);mj=float(pt@ij)
 red=float(pt@np.minimum(ia,ib));ua=ma-red;ub=mb-red;syn=mj-ma-mb+red
 assert abs(red+ua+ub+syn-mj)<1e-9
 assert min(red,ua,ub,syn)>-1e-8
 return {"I_A":ma,"I_B":mb,"I_joint":mj,"redundant":red,"unique_A":ua,"unique_B":ub,"synergy":syn}
rng=np.random.default_rng(2113);results={}
for name,preds in x["predictions"].items():
 results[name]={}
 for k,l in [("A","B"),("A","C"),("B","C")]:
  a,b=np.array(preds[k],dtype=int),np.array(preds[l],dtype=int)
  assert len(a)==len(b)==len(y)
  observed=pid(y,a,b)
  null=[pid(y,a,rng.permutation(b))["synergy"] for _ in range(200)]
  results[name][k+l]={"observed_bits":observed,"shuffled_second_synergy_bits":{"median":float(np.median(null)),"p95":float(np.quantile(null,.95)),"max":float(np.max(null))}}
out={"scope":protocol["limitations"],"protocol_sha256":sha(root/"protocol.json"),"source_sha256":sha(source),"n":len(y),"permutations_per_pair":200,"results":results}
dump("result.json",out);print("PID_RESULT",json.dumps(results),flush=True)
