#!/usr/bin/env python3
"""Retrospective multiview study of real recorded UCI Multiple Features digits.
No new physical acquisition, human participants, LLM calls or production actions.
"""
import os
for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","VECLIB_MAXIMUM_THREADS"):os.environ[k]="1"
import pathlib, hashlib, json, urllib.request, zipfile, io, sys, time, platform
import numpy as np, sklearn
from sklearn.model_selection import StratifiedKFold
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.svm import SVC
from sklearn.metrics import accuracy_score, log_loss
from scipy.stats import binomtest
root=pathlib.Path(__file__).resolve().parent
url="https://archive.ics.uci.edu/static/public/72/multiple+features.zip"
def sha(b):return hashlib.sha256(b).hexdigest()
# Frozen analysis protocol: choose arms and models before downloading.
protocol={
 "dataset":"UCI Multiple Features, Robert Duin 1998, DOI 10.24432/C5HC70, CC BY 4.0",
 "source":url,"sample_unit":"recorded digit; 200 per class in source order",
 "primary":"logistic regression, compare aligned A+B+C against A+B on identical held-out rows",
 "views":{"A":"Fourier coefficients (76)","B":"morphological features (6)","C":"Zernike moments (47)"},
 "split":"5-fold stratified cross-validation, random_state=391; each digit is held out once; fit scaling and models on training rows only",
 "models":["logistic","knn5","rbf_svc"],
 "arms":["A","B","C","AB","AC","BC","ABC","AB_shuffled_C","all_six"],
 "negative_control":"C independently shuffled within training and test folds with fixed seed, without using class; A repeated as identical prediction is not extra information",
 "metrics":"out-of-fold accuracy; paired recovered/harmed count against AB; descriptive exact binomial p on discordances (CV dependence limits inference); logistic log loss difference",
 "limitations":"Same source glyph, derived views are not independent physical instruments. Public benchmark and fixed model choices, not external validation or a proof of causal synergy. No tuning on held-out rows.",
}
p=root/"protocol.json"
p.write_text(json.dumps(protocol,indent=2,sort_keys=True)+"\n")
print("FROZEN_PROTOCOL",sha(p.read_bytes()),flush=True)
cache=root/"multiple-features.zip"
if not cache.exists():
 req=urllib.request.Request(url,headers={"User-Agent":"CSOAI-Research/1.0 public dataset readback"})
 with urllib.request.urlopen(req,timeout=25) as r:
  b=r.read(12*1024*1024+1)
 if len(b)>12*1024*1024:raise RuntimeError("unexpected archive size")
 cache.write_bytes(b)
b=cache.read_bytes()
print("DATASET",len(b),sha(b),flush=True)
dims={"A":("mfeat-fou",76),"B":("mfeat-mor",6),"C":("mfeat-zer",47),"D":("mfeat-fac",216),"E":("mfeat-kar",64),"F":("mfeat-pix",240)}
X={};hashes={}
with zipfile.ZipFile(io.BytesIO(b)) as z:
 for k,(name,n) in dims.items():
  matches=[f for f in z.namelist() if f.rsplit("/",1)[-1]==name]
  assert len(matches)==1,(name,matches)
  raw=z.read(matches[0]);a=np.loadtxt(io.BytesIO(raw))
  assert a.shape==(2000,n) and np.isfinite(a).all(),(name,a.shape)
  X[k]=a;hashes[name]=sha(raw)
y=np.repeat(np.arange(10),200)
splits=list(StratifiedKFold(n_splits=5,shuffle=True,random_state=391).split(X["A"],y))
arms={"A":"A","B":"B","C":"C","AB":"AB","AC":"AC","BC":"BC","ABC":"ABC","AB_shuffled_C":"ABC","all_six":"ABCDEF"}
def model(name):
 if name=="logistic":return make_pipeline(StandardScaler(),LogisticRegression(C=1.0,max_iter=2000,random_state=391))
 if name=="knn5":return make_pipeline(StandardScaler(),KNeighborsClassifier(n_neighbors=5))
 return make_pipeline(StandardScaler(),SVC(C=3.0,gamma="scale",kernel="rbf"))
out={};rows={};fold_scores={}
for name in protocol["models"]:
 preds={arm:np.full(len(y),-1,dtype=int) for arm in arms}
 probs={arm:np.full((len(y),10),np.nan) for arm in arms} if name=="logistic" else {}
 for i,(tr,te) in enumerate(splits):
  rng=np.random.default_rng(9000+i)
  tr_c=rng.permutation(tr);te_c=rng.permutation(te)
  assert set(tr_c)==set(tr) and set(te_c)==set(te)
  for arm,ks in arms.items():
   a=np.concatenate([X[k][tr_c if arm=="AB_shuffled_C" and k=="C" else tr] for k in ks],axis=1)
   c=np.concatenate([X[k][te_c if arm=="AB_shuffled_C" and k=="C" else te] for k in ks],axis=1)
   m=model(name);m.fit(a,y[tr])
   preds[arm][te]=m.predict(c)
   if name=="logistic":probs[arm][te]=m.predict_proba(c)
  print("FOLD_DONE",name,i+1,flush=True)
 base=preds["AB"]==y
 summary={}
 for arm in arms:
  pr=preds[arm];assert (pr>=0).all()
  ok=pr==y
  recover=int((~base&ok).sum());harm=int((base&~ok).sum())
  assert int(ok.sum())-int(base.sum())==recover-harm
  val={"correct":int(ok.sum()),"accuracy":float(ok.mean()),"errors":int((~ok).sum()),"recovered_vs_AB":recover,"harmed_vs_AB":harm,"paired_p_descriptive":float(binomtest(recover,recover+harm).pvalue) if recover+harm else 1.0}
  if name=="logistic":val["log_loss"]=float(log_loss(y,probs[arm],labels=np.arange(10)))
  val["fold_correct"]=[int(ok[te].sum()) for tr,te in splits]
  summary[arm]=val
 both_wrong=(preds["A"]!=y)&(preds["B"]!=y)
 c_correct=preds["C"]==y
 out[name]={"arms":summary,"single_A_and_B_both_wrong":int(both_wrong.sum()),"C_correct_when_A_and_B_wrong":int((both_wrong&c_correct).sum()),"ABC_correct_when_AB_wrong":summary["ABC"]["recovered_vs_AB"]}
 rows[name]={k:v.tolist() for k,v in preds.items()}
 print("MODEL_SUMMARY",name,json.dumps({k:v["correct"] for k,v in summary.items()}),flush=True)
result={"scope":"real archived handwritten-character feature measurements, retrospective classifier analysis; not physical experiment, LLM ranking or human performance","protocol_sha256":sha(p.read_bytes()),"source_zip_sha256":sha(b),"source_zip_bytes":len(b),"feature_file_sha256":hashes,"python":sys.version.split()[0],"numpy":np.__version__,"sklearn":sklearn.__version__,"platform":platform.machine(),"n":len(y),"folds":5,"predictions_per_arm":len(y),"total_out_of_fold_predictions":len(y)*len(arms)*len(out),"results":out}
(root/"result.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
(root/"predictions.json").write_text(json.dumps({"labels":y.tolist(),"fold_test_indices":[te.tolist() for tr,te in splits],"predictions":rows},sort_keys=True,separators=(",",":"))+"\n")
print("COMPLETE",json.dumps(result),flush=True)
