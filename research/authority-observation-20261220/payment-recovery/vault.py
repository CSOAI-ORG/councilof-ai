"""Experimental local report release. Synthetic roles. No key exports."""
import sqlite3,hashlib,json,secrets,time,base64
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from cryptography.exceptions import InvalidTag,InvalidSignature
ROLES=('owner','reviewer','custodian')
PROFILE='m3c-research-1'
def enc(v):return json.dumps(v,separators=(',',':'),sort_keys=True,allow_nan=False).encode()
def digest(v):return hashlib.sha256(v).hexdigest()
def b64(x):return base64.b64encode(x).decode()
def un(x):return base64.b64decode(x,validate=True)
def require(x):
 if not x:raise ValueError('hold')
def create_roles():
 return [(Ed25519PrivateKey.generate(),AESGCM.generate_key(bit_length=256)) for r in ROLES]
def public(roles):return [p.public_key() for p,k in roles]
def trust(pubs):
 a=[k.public_bytes(Encoding.Raw,PublicFormat.Raw) for k in pubs]
 require(len(a)==len(set(a))==3)
 return digest(enc([[r,b64(k)] for r,k in zip(ROLES,a)]))
def connect(path):
 return sqlite3.connect(path.resolve().as_uri()+'?mode=rw',uri=True,timeout=8)
def ceremony(path,pubs):
 path.touch(mode=0o600,exist_ok=False)
 root=secrets.token_hex(16)
 db=connect(path)
 try:
  with db:
   db.execute('create table current_state(root text, epoch integer, pin text, active integer)')
   db.execute('insert into current_state values(?,1,?,1)',(root,trust(pubs)))
   db.execute('create table spent(id text primary key, digest text, epoch integer, moment integer)')
 finally:db.close()
 return root
def change(path,active):
 db=connect(path)
 try:
  with db:db.execute('update current_state set active=?, epoch=epoch+1',(int(active),))
 finally:db.close()
def msg(role,h,c):return enc([PROFILE,'approve',role,h,digest(c)])
def check_keys(keys):
 require(len(keys)==len(set(keys))==3 and all(len(x)==32 for x in keys))
def seal(data,roles,root,epoch,now,ttl=120):
 pubs=public(roles);check_keys([k for p,k in roles])
 require(type(data)==bytes and 0<len(data)<=3000 and 0<ttl<=300)
 h=[PROFILE,root,trust(pubs),epoch,'local-report','inspect-once',now,now+ttl,secrets.token_hex(16),len(data)]
 c=data
 for role,(_,key) in zip(ROLES,roles):
  nonce=secrets.token_bytes(12)
  c=nonce+AESGCM(key).encrypt(nonce,c,enc([h,role]))
 signatures=[b64(sk.sign(msg(r,h,c))) for r,(sk,_) in zip(ROLES,roles)]
 wire=enc([h,b64(c),signatures]);require(len(wire)<=3000)
 return wire
def inspect_once(path,wire,pubs,keys,clock=time.time):
 db=None
 try:
  require(type(wire)==bytes and 0<len(wire)<=3000)
  h,blob,sigs=json.loads(wire)
  require(enc([h,blob,sigs])==wire and type(h)==list and len(h)==10 and type(sigs)==list and len(sigs)==3)
  require(h[0]==PROFILE and h[4:6]==['local-report','inspect-once'] and h[2]==trust(pubs))
  require(all(type(h[i])==int for i in (3,6,7,9)) and 0<h[7]-h[6]<=300 and type(h[8])==str and len(h[8])==32)
  c=un(blob);check_keys(keys)
  for r,pk,s in zip(ROLES,pubs,sigs):
   signature=un(s);require(b64(signature)==s);pk.verify(signature,msg(r,h,c))
  require(b64(c)==blob)
  db=connect(path)
  with db:
   db.execute('BEGIN IMMEDIATE')
   require(db.execute('select * from current_state').fetchall()==[(h[1],h[3],h[2],1)])
   require(h[6]<=clock()<h[7])
   db.execute('insert into spent values(?,?,?,?)',(h[8],digest(wire),h[3],int(clock())))
   for r,k in reversed(list(zip(ROLES,keys))):
    c=AESGCM(k).decrypt(c[:12],c[12:],enc([h,r]))
   require(len(c)==h[9] and h[6]<=clock()<h[7])
  return c
 except (ValueError,TypeError,IndexError,KeyError,OverflowError,sqlite3.Error,InvalidSignature,InvalidTag,RecursionError,UnicodeError,AttributeError,OSError):
  return None
 finally:
  if db is not None:db.close()
