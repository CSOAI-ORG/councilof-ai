"""Train a small multinomial NB route classifier from real NIST Playbook actions.
No language-model training or production decision authority."""
import csv,re,json,math,hashlib,collections,os,sys,pathlib,gzip,base64
from collections import Counter
h=lambda x:hashlib.sha256(x).hexdigest()
source=pathlib.Path(sys.argv[1]).read_bytes(); assert h(source)=="3cee552201b18192e042fb94b72fe8da9395c91d36877ac7d9afb9cccb352b3a"
import io
r=csv.DictReader(io.StringIO(source.decode("utf-8-sig")))
data=next(x for x in r if x[""]=="section_actions")
items=[]
for section,value in data.items():
 if not section:continue
 label=section.split()[0]; assert label in ("GOVERN","MAP","MEASURE","MANAGE")
 # Top-level bullets only. Continuation and indented sub-bullets stay with their parent.
 for i,t in enumerate(re.split(r"(?m)^-\s+",value)[1:]):
  t=re.sub(r"\b(?:GOVERN|MAP|MEASURE|MANAGE)[\s-]+\d+(?:\.\d+)?\b"," ",t,flags=re.I)
  t=" ".join(t.split())
  if len(t)<25:continue
  items.append({"group":section,"label":label,"id":section+":"+str(i),"text":t,"sha256":h(t.lower().encode())})
by=collections.defaultdict(list)
for x in items:by[x["sha256"]].append(x)
# Exclude all exact duplicate groups (not just duplicate test examples).
items=[xs[0] for xs in by.values() if len(xs)==1]
labels=sorted({x["label"] for x in items})
groups={label:sorted({x["group"] for x in items if x["label"]==label},key=lambda s:h(("split-v1:"+s).encode())) for label in labels}
testgroups={g for label,gs in groups.items() for g in gs[:max(1,round(len(gs)*.25))]}
train=[x for x in items if x["group"] not in testgroups];test=[x for x in items if x["group"] in testgroups]
assert not ({x["group"] for x in train}&{x["group"] for x in test})
assert not ({x["sha256"] for x in train}&{x["sha256"] for x in test})
tok=lambda x:re.findall(r"[a-z][a-z'-]{1,}",x.lower())
freq=Counter(t for x in train for t in tok(x["text"]))
vocab=sorted(t for t,n in freq.items() if n>=2)
vs=set(vocab);counts={l:Counter(t for x in train if x["label"]==l for t in tok(x["text"]) if t in vs) for l in labels}
prior=Counter(x["label"] for x in train)
params={"schema":"csoai.research.nist-routing-nb/0.1","source_sha256":h(source),"train_groups":sorted({x["group"] for x in train}),"test_groups":sorted(testgroups),"vocab":vocab,"counts":{l:dict(counts[l]) for l in labels},"class_count":dict(prior),"alpha":1.0}
model_bytes=json.dumps(params,sort_keys=True,separators=(",",":")).encode()
def predict(t):
 ts=Counter(t for t in tok(t) if t in vs)
 scores={l:math.log(prior[l]/len(train))+sum(n*math.log((counts[l][w]+1)/(sum(counts[l].values())+len(vocab))) for w,n in ts.items()) for l in labels}
 return max(labels,key=lambda l:scores[l])
predictions=[{"id":x["id"],"group":x["group"],"source_text_sha256":x["sha256"],"expected":x["label"],"predicted":predict(x["text"])} for x in test]
conf={l:{p:0 for p in labels} for l in labels}
for x in predictions:conf[x["expected"]][x["predicted"]]+=1
correct=sum(x["expected"]==x["predicted"] for x in predictions);majority=max(labels,key=lambda l:prior[l])
report={"stage":"TRAINED","realm":"OBSERVED","source":"https://airc.nist.gov/docs/playbook.csv","source_sha256":h(source),"method_sha256":h(pathlib.Path(__file__).read_bytes()),"model_sha256":h(model_bytes),"method":"Multinomial naive Bayes; alpha=1; training-only vocabulary; group split by NIST subcategory; exact duplicates excluded; explicit numbered function references masked","train_rows":len(train),"test_rows":len(test),"train_groups":len({x["group"] for x in train}),"test_groups":len(testgroups),"vocabulary":len(vocab),"test_correct":correct,"test_accuracy":correct/len(test),"majority_class":majority,"majority_correct":sum(x["label"]==majority for x in test),"confusion":conf,"per_class_recall":{l:conf[l][l]/sum(conf[l].values()) for l in labels if sum(conf[l].values())},"claim_boundary":"Small supervised routing model trained on real public guidance. NIST functions are not GSPC pillars. No external dataset validation, LLM training, or authority. Related subcategories and paraphrases can overlap."}
print(json.dumps(report),flush=True)
for x in predictions:print(json.dumps({"stage":"PREDICTION",**x}),flush=True)
encoded=base64.b64encode(gzip.compress(model_bytes,mtime=0)).decode()
for i in range(0,len(encoded),4000):print(json.dumps({"stage":"MODEL_CHUNK","index":i//4000,"data":encoded[i:i+4000]}),flush=True)
