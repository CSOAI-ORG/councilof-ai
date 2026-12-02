#!/usr/bin/env python3
"""Retrospective GSPC routing feasibility, 2026-12-02.
Research only; no model invocation, admission, production key, anchor, or authority.
Public source CC-BY-4.0 as declared by dataset; underlying rights separate.
"""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','VECLIB_MAXIMUM_THREADS','MKL_NUM_THREADS'): os.environ[k]='1'
import hashlib,json,sys,re,platform,warnings,urllib.request,subprocess,tempfile
from collections import defaultdict,Counter
from pathlib import Path
import numpy as np
import pandas as pd
import sklearn
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
from sklearn.metrics import brier_score_loss,log_loss
REV='d0605c2495bddae7956fec5c18403d8a49fd81ac'
BASE='https://huggingface.co/datasets/csoai/gspc-fact-table/resolve/'+REV+'/'
SEED=20261202
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=False)
def enc(x): return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(b): return hashlib.sha256(b).hexdigest()
def save(name,x):
 b=enc(x);(out/name).write_bytes(b);return sha(b)
def fetch(name,limit):
 with urllib.request.urlopen(BASE+name,timeout=25) as r: b=r.read(limit+1)
 if len(b)>limit: raise ValueError('source exceeds byte budget')
 (out/name).write_bytes(b);return b
mb=fetch('MANIFEST.json',20000); raw=fetch('gspc_measurements.parquet',1000000)
manifest=json.loads(mb);df=pd.read_parquet(out/'gspc_measurements.parquet')
assert len(df)==manifest['counts']['measurements']==20517
# Each exact prompt group is assigned to one partition globally, before fitting.
# This is a held-out split for a new router only, not unseen prompts for the original LLMs.
counts=Counter(); grouped=defaultdict(list)
for x in df.to_dict('records'):
 a,m,p,e,y=(x.get(k) for k in ('axis','model','prompt_sha256','expected','ok'))
 if not isinstance(m,str) or not m: counts['unattributed']+=1;continue
 if not isinstance(y,(bool,np.bool_)):counts['ungraded_named']+=1;continue
 if not isinstance(p,str) or not re.fullmatch('[0-9a-f]{64}',p) or not isinstance(a,str) or not isinstance(e,str):
  counts['malformed']+=1;continue
 grouped[(a,p,m)].append((e,int(y)))
labels=defaultdict(set)
for (a,p,m),vals in grouped.items():
 labels[a,p].update(e for e,y in vals)
data=[]
for (a,p,m),vals in sorted(grouped.items()):
 if len(labels[a,p])!=1: counts['inconsistent_expected_rows']+=len(vals);continue
 if len(set(vals))!=1: counts['conflicting_duplicate_rows']+=len(vals);continue
 counts['collapsed_duplicate_rows']+=len(vals)-1
 bucket=int(sha(('route-v1|'+p).encode())[:8],16)%5
 data.append((a,p,m,vals[0][1], 'test' if bucket==0 else 'validation' if bucket==1 else 'train'))
assert sum(counts.values())+len(data)==len(df)
parts={s:[r for r in data if r[-1]==s] for s in ('train','validation','test')}
assert all(parts.values())
assert not any(set(r[1] for r in parts[a])&set(r[1] for r in parts[b]) for a,b in [('train','test'),('validation','test'),('train','validation')])
def feat(r):
 a,p,m,y,s=r;return {'axis='+a:1,'model='+m:1,'pair='+a+'|'+m:1}
def y(s):return np.array([r[3] for r in parts[s]])
v=DictVectorizer();X={};X['train']=v.fit_transform([feat(r) for r in parts['train']])
for s in ('validation','test'):X[s]=v.transform([feat(r) for r in parts[s]])
prior=float(y('train').mean());pair=defaultdict(lambda:[0,0])
for a,p,m,o,s in parts['train']:pair[a,m][0]+=o;pair[a,m][1]+=1
def supported(r):return tuple((r[0],r[2])) in pair
models={'logistic':LogisticRegression(C=1,max_iter=200,random_state=SEED),'mlp':MLPClassifier(hidden_layer_sizes=(8,),solver='adam',max_iter=80,batch_size=128,learning_rate_init=.005,random_state=SEED,tol=1e-5)}
warn=[]
for name,model in models.items():
 with warnings.catch_warnings(record=True) as w:
  warnings.simplefilter('always');model.fit(X['train'],y('train'));warn.extend([name+': '+str(a.message) for a in w])
def predictions(s):
 return {'global':np.full(len(parts[s]),prior),'pair':np.array([(pair[a,m][0]+2*prior)/(pair[a,m][1]+2) if (a,m) in pair else prior for a,p,m,o,t in parts[s]]),**{n:z.predict_proba(X[s])[:,1] for n,z in models.items()}}
pred={s:predictions(s) for s in ('validation','test')}
def metric(s,z):
 yy=y(s);return {'n':len(yy),'brier':float(brier_score_loss(yy,z)),'log_loss':float(log_loss(yy,z,labels=[0,1])),'accuracy':float(np.mean((z>=.5)==yy))}
scores={s:{n:metric(s,z) for n,z in pred[s].items()} for s in pred}
chosen=min(('pair','logistic','mlp'),key=lambda n:(scores['validation'][n]['brier'],n))
# No threshold is fitted to the test set. Unsupported model/axis pairs are held.
def selective(s,z,t):
 mask=np.array([supported(r) for r in parts[s]])&(z>=t); yy=y(s)
 n=int(mask.sum());bad=int(((yy==0)&mask).sum())
 return {'accepted':n,'held':len(yy)-n,'false_accepts':bad,'known_incorrect':int((yy==0).sum()),'false_accept_fraction':bad/n if n else None}
grid=[.5,.6,.7,.8,.85,.9,.95,.975,.99]
feasible=[(t,selective('validation',pred['validation'][chosen],t)) for t in grid]
eligible=[(t,r) for t,r in feasible if r['accepted']>=20 and r['false_accept_fraction']<=.05]
threshold=max(eligible,key=lambda tr:(tr[1]['accepted'],-tr[0]))[0] if eligible else None
routegroups=defaultdict(list)
for i,r in enumerate(parts['test']):
 if supported(r):routegroups[r[:2]].append(i)
routegroups={k:v for k,v in routegroups.items() if len(v)>=3}
route={}
for name,z in pred['test'].items():
 chosenrows=[max(ix,key=lambda i:(float(z[i]),parts['test'][i][2])) for ix in routegroups.values()]
 route[name]={'groups':len(chosenrows),'observed_correct':int(sum(parts['test'][i][3] for i in chosenrows))}
route['uniform_expected_correct']=float(sum(np.mean([parts['test'][i][3] for i in ix]) for ix in routegroups.values()))
# Export non-pickle neural checkpoint and source-bound public decision record.
weights={'features':list(v.get_feature_names_out()),'mlp':{'layers':[z.tolist() for z in models['mlp'].coefs_],'biases':[z.tolist() for z in models['mlp'].intercepts_],'activation':'relu','output':'logistic'},'logistic':{'coef':models['logistic'].coef_.tolist(),'bias':models['logistic'].intercept_.tolist()}}
weights_sha=save('checkpoint.json',weights)
split_sha=sha(enc([list(r) for r in data]))
pred_sha=sha(enc([{'key':list(r[:3]),'predicted_grade_probability':float(pred['test'][chosen][i]),'observed_grade':r[3]} for i,r in enumerate(parts['test'])]))
metrics={'counts':dict(counts),'source_rows':len(df),'retained':len(data),'splits':{s:{'rows':len(rs),'prompt_groups':len(set(r[1] for r in rs))} for s,rs in parts.items()},'scores':scores,'chosen_on_validation':chosen,'validation_threshold_grid':feasible,'threshold':threshold,'selective_test':selective('test',pred['test'][chosen],threshold) if threshold is not None else {'accepted':0,'held':len(parts['test']),'false_accepts':0},'unsupported_test_rows':sum(not supported(r) for r in parts['test']),'retrospective_routing':route,'mlp_parameters':sum(z.size for z in models['mlp'].coefs_+models['mlp'].intercepts_),'warnings':warn}
metrics_sha=save('metrics.json',metrics)
receipt={'schema':'research-only.gspc-router-receipt/1','source':{'url':BASE,'revision':REV,'parquet_sha256':sha(raw),'manifest_sha256':sha(mb),'source_digest':manifest['source']['source_digest'],'declared_license':'CC-BY-4.0'},'method':{'script_sha256':sha(Path(__file__).read_bytes()),'split_sha256':split_sha,'seed':SEED,'feature_scope':['model_id','axis','model_axis_pair'],'validation_selection':'lowest Brier','no_new_model_invocations':True,'test_prediction_digest':pred_sha},'output':{'checkpoint_sha256':weights_sha,'metrics_sha256':metrics_sha},'policy':{'research_only':True,'authority':False,'public_admission':False,'issuer_identity':'DISPOSABLE_LOCAL_TEST_KEY','external_anchor':False},'runtime':{'python':platform.python_version(),'platform':platform.machine(),'numpy':np.__version__,'sklearn':sklearn.__version__}}
def oss(*a,check=True):return subprocess.run(['openssl',*map(str,a)],capture_output=True,check=check,timeout=25)
algos=['ED25519','ML-DSA-65','SLH-DSA-SHA2-128s']
controls=[]
with tempfile.TemporaryDirectory(dir=out) as tmp:
 t=Path(tmp);keys={}
 for a in algos:
  k=t/(a+'.pem');pub=out/(a+'.pub.pem')
  oss('genpkey','-algorithm',a,'-out',k);oss('pkey','-in',k,'-pubout','-out',pub);keys[a]=k
 receipt['public_key_sha256']={a:sha((out/(a+'.pub.pem')).read_bytes()) for a in algos}
 receipt_sha=save('receipt.json',receipt)
 changed=t/'altered.json';changed.write_bytes(enc({**receipt,'output':{**receipt['output'],'checkpoint_sha256':'0'*64}}))
 for a in algos:
  sig=out/(a+'.sig');pub=out/(a+'.pub.pem')
  oss('pkeyutl','-sign','-inkey',keys[a],'-rawin','-in',out/'receipt.json','-out',sig)
  def verify(p):return oss('pkeyutl','-verify','-pubin','-inkey',pub,'-rawin','-in',p,'-sigfile',sig,check=False).returncode==0
  controls.append({'algorithm':a,'signature_bytes':sig.stat().st_size,'valid':verify(out/'receipt.json'),'altered_rejected':not verify(changed)})
assert all(c['valid'] and c['altered_rejected'] for c in controls)
checks={'receipt_sha256':receipt_sha,'controls':controls,'checkpoint_hash_match':sha((out/'checkpoint.json').read_bytes())==weights_sha,'changed_checkpoint_hash_rejected':sha((out/'checkpoint.json').read_bytes()+b' ')!=weights_sha,'openssl':oss('version').stdout.decode().strip()}
save('verification.json',checks)
print(json.dumps({'metrics':metrics,'receipt':receipt,'verification':checks},indent=2))
