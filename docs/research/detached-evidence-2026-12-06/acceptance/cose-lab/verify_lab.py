"""Bounded RFC 9052 COSE_Sign1 / RFC9942 receipt-shape lab verifier.
No private keys, no network, no external TS registration, no production approval.
Local profile defines the entry as exact canonical tagged COSE_Sign1 bytes with
empty unprotected header. Explicit trusted keys and expected size/position.
"""
import cbor2,hashlib,json,io,pathlib,sys
from collections.abc import Mapping
from cryptography.hazmat.primitives.asymmetric import ec,utils
from cryptography.hazmat.primitives import hashes
from cryptography.exceptions import InvalidSignature
H=lambda b:hashlib.sha256(b).digest()
enc=lambda x:cbor2.dumps(x,canonical=True)
ISS='urn:csoai:lab:detached-issuer:20261206';TS='urn:csoai:lab:detached-ts:20261206'
LOG='urn:csoai:lab:detached-log:20261206'
def need(x,m):
 if not x:raise ValueError(m)
def decode(raw):
 need(isinstance(raw,bytes) and 0<len(raw)<=1048576,'BOUND')
 f=io.BytesIO(raw);x=cbor2.CBORDecoder(f).decode();need(f.tell()==len(raw) and enc(x)==raw,'CBOR_CANONICAL')
 return x
def unpack(raw):
 x=decode(raw);need(isinstance(x,cbor2.CBORTag) and x.tag==18 and len(x.value)==4,'TAG')
 p,u,body,s=x.value;need(isinstance(p,bytes) and isinstance(u,Mapping) and len(s)==64,'SIGN1')
 ph=decode(p);need(isinstance(ph,dict) and ph.get(1)==-7 and isinstance(ph.get(4),bytes),'HEADER')
 return p,ph,u,body,s
def pub(raw):return ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(),raw)
def check_sig(p,s,body,key):
 r=int.from_bytes(s[:32],'big');t=int.from_bytes(s[32:],'big')
 pub(key).verify(utils.encode_dss_signature(r,t),enc(['Signature1',p,b'',body]),ec.ECDSA(hashes.SHA256()))
def check_statement(raw,key,expected):
 p,h,u,body,s=unpack(raw)
 need(set(h)=={1,3,4,15} and h[3]=='application/cbor' and h[4]==H(key)[:16] and h[15]=={1:ISS,2:expected['subject']},'ISSUER_BINDING')
 need(u=={} and isinstance(body,bytes),'EMPTY_UNPROTECTED')
 check_sig(p,s,body,key)
 claims=decode(body)
 need(claims=={'profile':'csoai.lab.hash-statement/0.1','hash_alg':'sha-256','digest':bytes.fromhex(expected['artifact_sha256']),'bytes':expected['artifact_bytes'],'kind':expected['kind'],'production_authority':False},'ARTIFACT_STATEMENT')
 return raw
def root(leaves):
 if len(leaves)==1:return H(b'\0'+leaves[0])
 k=1<<((len(leaves)-1).bit_length()-1)
 return H(b'\1'+root(leaves[:k])+root(leaves[k:]))
def path(leaves,i):
 if len(leaves)==1:return []
 k=1<<((len(leaves)-1).bit_length()-1)
 return path(leaves[:k],i)+[root(leaves[k:])] if i<k else path(leaves[k:],i-k)+[root(leaves[:k])]
def proof_root(entry,n,i,proof):
 need(type(n) is int and type(i) is int and 1<=n<=1024 and 0<=i<n,'PROOF_SIZE_INDEX')
 need(isinstance(proof,list) and len(proof)<=32 and all(isinstance(s,bytes) and len(s)==32 for s in proof),'PROOF')
 node=H(b'\0'+entry);w=n;pos=i;j=0
 while w>1:
  if (pos^1)<w:
   need(j<len(proof),'TRUNCATED');s=proof[j];j+=1;node=H(b'\1'+(s+node if pos%2 else node+s))
  w=(w+1)//2;pos//=2
 need(j==len(proof),'EXTRA_PROOF')
 return node
def check_receipt(raw,entry,key,expected_n,expected_i,expected_root):
 p,h,u,body,s=unpack(raw)
 need(set(h)=={1,4,15,395} and h[395]==1 and h[4]==H(key)[:16] and h[15]=={1:TS,2:LOG},'TS_BINDING')
 need(body is None and set(u)=={396} and set(u[396])=={-1} and len(u[396][-1])==1,'DETACHED_PROOF')
 n,i,proof=decode(u[396][-1][0]);need(n==expected_n and i==expected_i,'EXPECTED_LOG_POSITION')
 actual=proof_root(entry,n,i,proof);need(actual==expected_root,'EXPECTED_LOG_ROOT')
 check_sig(p,s,actual,key)
 return actual
def verify_bundle(d):
 m=json.loads((d/'manifest.json').read_bytes());need(m['production_authority'] is False and m['scope']=='LOCAL_EPHEMERAL_KEYS_NOT_EXTERNAL_TS','SCOPE')
 issuer=(d/'issuer-public.bin').read_bytes();ts=(d/'ts-public.bin').read_bytes()
 need(H(issuer).hex()==m['issuer_key_sha256'] and H(ts).hex()==m['ts_key_sha256'] and issuer!=ts,'KEY_PINS')
 leaves=[];rows=m['entries'];need(len(rows)==15,'ROSTER')
 for i,r in enumerate(rows):
  need(r['position']==i,'POSITION');raw=(d/f'statement-{i:02}.cbor').read_bytes();need(H(raw).hex()==r['statement_sha256'],'STATEMENT_HASH')
  check_statement(raw,issuer,r);leaves.append(raw)
 r0=root(leaves[:13]);r1=root(leaves);need(r0.hex()==m['old_root'] and r1.hex()==m['new_root'],'ROOTS')
 for i,r in enumerate(rows):
  raw=(d/f'receipt-{i:02}.cbor').read_bytes();need(H(raw).hex()==r['receipt_sha256'],'RECEIPT_HASH')
  check_receipt(raw,leaves[i],ts,len(leaves),i,r1)
 for i in range(13):
  check_receipt((d/f'old-receipt-{i:02}.cbor').read_bytes(),leaves[i],ts,13,i,r0)
 return {'schema':'csoai.cose-lab-public-replay/0.1','statements_verified':len(rows),'current_receipts_verified':len(rows),'older_receipts_verified':13,'prefix_entries_replayed':13,'root_old':m['old_root'],'root_new':m['new_root'],'scope':'PUBLIC_LAB_KEYS_AND_VECTORS_NOT_INDEPENDENT_TS_OR_FULL_SCITT_CONFORMANCE','production_authority':False}
if __name__=='__main__':
 print(json.dumps(verify_bundle(pathlib.Path(sys.argv[1])),indent=2,sort_keys=True))
