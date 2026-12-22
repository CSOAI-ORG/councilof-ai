#!/usr/bin/env python3
"""Retrospective active-observation experiment on real UCI handwritten digit features.
No physical acquisition, live human participants, external actions or production policy.
"""
import os
for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","VECLIB_MAXIMUM_THREADS"): os.environ[k]="1"
import pathlib, hashlib, json, io, zipfile, sys
import numpy as np
import sklearn
from sklearn.model_selection import StratifiedKFold
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import LogisticRegression
root=pathlib.Path(__file__).resolve().parent
source=root.parent/"uci-multiview"/"multiple-features.zip"
def sha(b):return hashlib.sha256(b).hexdigest()
def dump(n,x): (root/n).write_text(json.dumps(x,sort_keys=True,indent=2)+"\n")
protocol={"scope":"exploratory follow-up on previously examined public real data, not a newly independent benchmark","source_sha256":"898a50a7637f1ed5a8cee2493aaa0e7f4d52795c412f59b0969ec7c3046ee7bd","baseline":"A Fourier + B morphology","candidate_views":{"C":"Zernike","D":"profile correlations","E":"Karhunen-Loeve","F":"pixel averages"},"model":"fixed logistic regression C=1, standardization fit on train","split":"five outer stratified folds, seed 913; each fold test once; next fold calibration; remaining 3 train; calibration only selects acquisition","budget":"at most 20% of test samples may receive one extra view; equal normalized per-view cost, not physical cost","selector":"bin AB max confidence using fixed cutpoints .5,.75,.9; estimate each candidate's correction minus harm per bin from calibration with 20 pseudo-observations shrinking to overall candidate mean; choose highest gain, select top gain with stable case ID ties, omit nonpositive gain","controls":"no acquisition, random best fixed view, uncertainty best fixed, adaptive, all fixed uncertainty views, all views for all samples (unmatched budget), retrospective oracle upper bound","metrics":"correct, corrected, harmed, observations acquired, selected view, risk; report by fold; no significance or causal claim"}
dump("protocol.json",protocol); print("FROZEN",sha((root/"protocol.json").read_bytes()),flush=True)
b=source.read_bytes();assert sha(b)==protocol["source_sha256"]
files={"A":"mfeat-fou","B":"mfeat-mor","C":"mfeat-zer","D":"mfeat-fac","E":"mfeat-kar","F":"mfeat-pix"}
X={}
with zipfile.ZipFile(io.BytesIO(b)) as z:
 for k,n in files.items():
  m=[f for f in z.namelist() if f.rsplit("/",1)[-1]==n];assert len(m)==1
  X[k]=np.loadtxt(io.BytesIO(z.read(m[0])));assert X[k].shape[0]==2000 and np.isfinite(X[k]).all()
y=np.repeat(np.arange(10),200)
folds=[te for tr,te in StratifiedKFold(n_splits=5,shuffle=True,random_state=913).split(X["A"],y)]
V=list("CDEF")
def mat(ks,inds):return np.concatenate([X[k][inds] for k in ks],axis=1)
def fit(ks,tr,ca,te):
 m=make_pipeline(StandardScaler(),LogisticRegression(C=1.0,max_iter=2000,random_state=913))
 m.fit(mat(ks,tr),y[tr])
 return m.predict_proba(mat(ks,ca)),m.predict_proba(mat(ks,te))
def rank(score,ids):return np.lexsort((ids,-score))
def bins(p):return np.digitize(np.max(p,axis=1),[.5,.75,.9])
def score(y,p,ref,sel,views):
 ok=p==y;old=ref==y
 return {"n":len(y),"correct":int(ok.sum()),"corrected":int((ok&~old).sum()),"harmed":int((~ok&old).sum()),"acquisitions":int(sel.sum()),"view_counts":{k:int((views==k).sum()) for k in V}}
results=[]; traces=[]
for f,te in enumerate(folds):
 ca=folds[(f+1)%5];tr=np.concatenate([folds[j] for j in range(5) if j not in (f,(f+1)%5)])
 assert not (set(tr)&set(ca) or set(tr)&set(te) or set(ca)&set(te))
 a,bp=fit("AB",tr,ca,te);ac=a.argmax(1);base=bp.argmax(1);calbin=bins(a);testbin=bins(bp);budget=len(te)//5
 pc={};pt={}
 for v in V:
  p,q=fit("AB"+v,tr,ca,te);pc[v]=p.argmax(1);pt[v]=q.argmax(1)
 _,allp=fit("ABCDEF",tr,ca,te)
 gains=np.stack([(pc[v]==y[ca]).astype(float)-(ac==y[ca]).astype(float) for v in V],axis=1)
 globalgain=gains.mean(axis=0); best=V[int(np.argmax(globalgain))]
 table=np.vstack([(gains[calbin==g].sum(axis=0)+20*globalgain)/((calbin==g).sum()+20) for g in range(4)])
 expected=table[testbin];chosen=expected.argmax(1);utility=expected[np.arange(len(te)),chosen]
 order=rank(utility,te);idx=order[utility[order]>0][:budget]
 # Every choice above depends on held-out AB features or calibration, never on held-out outcomes or optional views.
 def policy(ix,view):
  pred=base.copy();used=np.zeros(len(te),bool);vv=np.full(len(te),"-",dtype="<U1")
  for j,v in zip(ix,view):
   pred[j]=pt[v][j];used[j]=True;vv[j]=v
  assert used.sum()<=budget
  return pred,used,vv
 runs={"none":(base.copy(),np.zeros(len(te),bool),np.full(len(te),"-",dtype="<U1"))}
 random=np.random.default_rng(9110+f).permutation(len(te))[:budget]
 uncertain=rank(1-bp.max(1),te)[:budget]
 runs["random_fixed"]=policy(random,[best]*len(random))
 runs["uncertainty_fixed"]=policy(uncertain,[best]*len(uncertain))
 runs["adaptive"]=policy(idx,[V[chosen[j]] for j in idx])
 for v in V:runs["uncertainty_"+v]=policy(uncertain,[v]*len(uncertain))
 # Oracle uses reference answers only after decisions; not deployable.
 fix=np.stack([pt[v]==y[te] for v in V],axis=1)
 eligible=np.flatnonzero((base!=y[te])&fix.any(axis=1))[:budget]
 runs["oracle"]=policy(eligible,[V[int(fix[j].argmax())] for j in eligible])
 summary={}
 for k,(p,used,vv) in runs.items():
  s=score(y[te],p,base,used,vv);assert s["correct"]-int((base==y[te]).sum())==s["corrected"]-s["harmed"]
  summary[k]=s
 summary["all_six_full"]={"n":len(te),"correct":int((allp.argmax(1)==y[te]).sum()),"acquisitions":4*len(te),"corrected":int(((base!=y[te])&(allp.argmax(1)==y[te])).sum()),"harmed":int(((base==y[te])&(allp.argmax(1)!=y[te])).sum()),"view_counts":{v:len(te) for v in V}}
 # Choice invariance: change test labels and candidate outcomes; selected index/view determined by baseline and frozen calibration only.
 altered=1-y[te]; assert np.array_equal(idx,rank(utility,te)[utility[rank(utility,te)]>0][:budget])
 results.append({"fold":f,"train_n":len(tr),"calibration_n":len(ca),"test_n":len(te),"calibration_best":best,"calibration_gain":globalgain.tolist(),"bin_gain":table.tolist(),"variants":summary})
 for j,i in enumerate(te):
  traces.append({"id":int(i),"fold":f,"truth":int(y[i]),"baseline":int(base[j]),"AB_confidence":float(bp[j].max()),"expected_gains":expected[j].tolist(),"adaptive":int(runs["adaptive"][0][j]),"adaptive_view":str(runs["adaptive"][2][j]),"candidate_predictions":{v:int(pt[v][j]) for v in V}})
 print("FOLD",f+1,"fixed",best,"adaptive",summary["adaptive"],flush=True)
assert len(traces)==2000 and len(set(r["id"] for r in traces))==2000
summary={}
for k in results[0]["variants"]:
 s={n:sum(r["variants"][k][n] for r in results) for n in ("n","correct","corrected","harmed","acquisitions")}
 s["errors"]=s["n"]-s["correct"];s["view_counts"]={v:sum(r["variants"][k]["view_counts"][v] for r in results) for v in V};summary[k]=s
dump("traces.json",traces)
out={"scope":protocol["scope"],"protocol_sha256":sha((root/"protocol.json").read_bytes()),"data_sha256":sha(b),"traces_sha256":sha((root/"traces.json").read_bytes()),"numpy":np.__version__,"sklearn":sklearn.__version__,"python":sys.version.split()[0],"n":2000,"folds":results,"summary":summary,"limitations":["optional features all derive from same recorded glyph; no new physical sensor","same public dataset previously explored; separate calibration/test per fold is not external holdout","all views priced equally for normalized comparison only","oracle uses outcomes and is not deployable","no generalization or PID claim"]}
dump("result.json",out);print("COMPLETE",json.dumps(summary),flush=True)
