"""Two-device TEST reviewer using existing local encrypted capsule vault."""
import base64, hashlib, json, time, sys, tempfile
from pathlib import Path
from cryptography.hazmat.primitives.serialization import load_pem_private_key,load_pem_public_key,Encoding,PublicFormat
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from vault import create_roles,public,ceremony,seal,inspect_once,digest
def sha(b): return hashlib.sha256(b).hexdigest()
def require(b):
 if not b: raise ValueError("HOLD")
def authorize(ch,report,k,pin):
 raw=base64.b64decode(ch["body"],validate=True)
 op=ch["operatorPub"].encode()
 require(sha(op)==pin)
 load_pem_public_key(op).verify(base64.b64decode(ch["operatorSig"],validate=True),raw)
 b=json.loads(raw)
 require(b["profile"]=="split-test-1" and b["action"]=="release-local-report" and b["audience"]=="private-test-receiver" and b["chain"]==1337 and b["amount"]=="1")
 require(b["operator"]==pin and b["reviewer"]==sha(k.public_key().public_bytes(Encoding.PEM,PublicFormat.SubjectPublicKeyInfo)))
 require(b["digest"]==sha(report) and int(time.time()*1000)<b["expires"])
 require(json.loads(report)["authority"] is False)
 with tempfile.TemporaryDirectory() as d:
  db=Path(d)/"vault";roles=create_roles();pubs=public(roles);keys=[key for _,key in roles];root=ceremony(db,pubs);now=int(time.time());wire=seal(report,roles,root,1,now)
  data=inspect_once(db,wire,pubs,keys,lambda:now)
  require(data==report and digest(data)==b["digest"])
  require(inspect_once(db,wire,pubs,keys,lambda:now) is None)
 return {"body":ch["body"],"reviewerSig":base64.b64encode(k.sign(raw)).decode(),"capsuleDigest":sha(report),"capsuleReplayHeld":True}
if __name__=="__main__":
 d=Path(__file__).resolve().parent
 ch=json.loads((d/"challenge.json").read_text()); pin=(d/"operator-pin.txt").read_text().strip()
 k=load_pem_private_key((d/"reviewer.pem").read_bytes(),None); report=(d.parent/"report.json").read_bytes()
 for bad in [dict(ch,body=base64.b64encode(b"{}").decode()),dict(ch,operatorSig=base64.b64encode(bytes(64)).decode())]:
  try: authorize(bad,report,k,pin)
  except Exception: pass
  else: raise AssertionError("bad challenge accepted")
 try: authorize(ch,report+b"!",k,pin)
 except Exception: pass
 else: raise AssertionError("bad report accepted")
 r=authorize(ch,report,k,pin); r["reviewerNegativeControls"]=3
 with (d/"review.json").open("x") as f: json.dump(r,f)
 print("REVIEW "+json.dumps(r,separators=(",",":")))
