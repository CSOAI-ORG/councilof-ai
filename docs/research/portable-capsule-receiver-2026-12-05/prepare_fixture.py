"""Rebuild the exact public research fixture from a fixed Council revision.
The verifier runs offline; this separate preparation downloads the already public artifacts.
"""
import argparse, gzip, hashlib, json, pathlib, urllib.request
REV="6d83f5dbd573f0518a48087d152b3f98f975414a"
BASE=f"https://raw.githubusercontent.com/CSOAI-ORG/councilof-ai/{REV}/public/measurement-capsules/v0.2/"
def get(path,limit=2500000):
    with urllib.request.urlopen(BASE+path,timeout=20) as r:
        b=r.read(limit+1)
    if len(b)>limit:raise ValueError("artifact too large")
    return b
def h(b):return hashlib.sha256(b).hexdigest()
def main(out):
    idxraw=get("index.json");sig=get("index.signed.json")
    assert h(idxraw)=="6e70e0d1157f77ac6b1ef300e73dbcf3a3886481810024aa8deae51c543afa7e"
    idx=json.loads(idxraw);groups=[]
    for b in idx["batches"]:
        a=b["adapter"]
        slug=a+("-"+b["merkle_root"][:12] if sum(x["adapter"]==a for x in idx["batches"])>1 else "")
        leaves=json.loads(get(slug+"/leaves.json"))["leaves"]
        gz=get(slug+"/capsules.jsonl.gz");assert h(gz)==b["capsules_sha256"]
        assert len(leaves)==b["n_capsules"] and leaves==sorted(set(leaves))
        samples={}
        import io
        with gzip.GzipFile(fileobj=io.BytesIO(gz)) as f:
            for i,line in enumerate(f):
                if i in {0,len(leaves)//2,len(leaves)-1}:
                    raw=line.rstrip(b"\n").decode("utf-8")
                    assert json.loads(raw)["capsule_id"]==leaves[i]
                    samples[str(i)]=raw
        assert i+1==len(leaves)
        groups.append({"slug":slug,"leaves":leaves,"samples":samples})
    raw=json.dumps({"index_text":idxraw.decode(),"signature_text":sig.decode(),"groups":groups},separators=(",",":"),ensure_ascii=False).encode()
    assert h(raw)=="4217d1a07056e0cde5c8a4464bbdc8ee69bfd3fd3128ded901f898ce2237b143"
    with out.open("xb") as f:f.write(raw)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("out",type=pathlib.Path);main(p.parse_args().out)
