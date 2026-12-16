#!/usr/bin/env python3
"""Readback of published, human-annotated English PAWS-X validation data.
Separate fallback from unavailable PAWS-Wiki archive. No raw text publication.
"""
import io, json, re, hashlib, pathlib, urllib.request, collections, importlib.util, sys
import pandas as pd
root=pathlib.Path(__file__).resolve().parent
url="https://huggingface.co/datasets/google/xtreme/resolve/9bbaa7cc9806b860402a3dded4e62235006f6f63/PAWS-X.en/validation/0000.parquet"
expected="46f7bf3994c4f4caffc134118b2929de9240744bf05e0e43d05040f0f9d0f412"
def sha(b):return hashlib.sha256(b).hexdigest()
protocol={"source":url,"expected_sha256":expected,"test":"count historical human reference labels among pairs having the same normalized word multiset, compare with same token sequence, verify relation features under pair reversal","scope":"one English validation split, human-annotated constructed examples; no new human team, no LLM inference, no model ranking"}
p=root/"protocol.json";p.write_text(json.dumps(protocol,indent=2,sort_keys=True)+"\n")
print("FROZEN_SEMANTIC_PROTOCOL",sha(p.read_bytes()),flush=True)
if not (importlib.util.find_spec("pyarrow") or importlib.util.find_spec("fastparquet")):raise RuntimeError("No installed parquet reader")
with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"CSOAI-Research/1.0 public corpus"}),timeout=25) as r:
 b=r.read(2*1024*1024+1)
assert len(b)<=2*1024*1024 and sha(b)==expected, "dataset digest differs"
df=pd.read_parquet(io.BytesIO(b))
print("PUBLIC_SPLIT",len(df),list(df.columns),sha(b),flush=True)
assert len(df)==2000
assert {"sentence1","sentence2","label"}<=set(df.columns)
assert set(df.label)=={"0","1"}  # observed string encoding, no unknown labels
df["label"]=df["label"].map({"0":0,"1":1})
assert set(df.label)=={0,1}
def tokens(s):return re.findall(r"\w+(?:['’]\w+)*",s.casefold())
def relationship(a,b):
 return (collections.Counter(a)==collections.Counter(b),a==b)
counts={"same_bag":{"n":0,"paraphrase":0,"different":0},"same_order":{"n":0,"paraphrase":0,"different":0},"same_bag_different_order":{"n":0,"paraphrase":0,"different":0}}
for row in df.itertuples(index=False):
 a,b=tokens(row.sentence1),tokens(row.sentence2);bag,order=relationship(a,b);assert (bag,order)==relationship(b,a)
 for k,include in (("same_bag",bag),("same_order",order),("same_bag_different_order",bag and not order)):
  if include:counts[k]["n"]+=1;counts[k]["paraphrase" if row.label==1 else "different"]+=1
result={"scope":protocol["scope"],"source_sha256":expected,"protocol_sha256":sha(p.read_bytes()),"n":len(df),"pair_reversal_checks":len(df),"counts":counts,"limitations":"Tokenization discards punctuation/case. Annotations may disagree. Pair symmetry is a property of the constructed comparison, not proof of meaning or correctness."}
(root/"result.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
print("SEMANTIC_READBACK",json.dumps(result),flush=True)
