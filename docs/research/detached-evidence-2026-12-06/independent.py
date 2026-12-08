"""Independent receiver implementation for MCD1. Validates exact historical
index signature, position-bound inclusion, body digest and the original capsule
ID using raw JSON top-level member spans (preserving number lexemes).
Does not claim a general RFC8785 canonicalizer, legal appraisal or authority.
"""
import argparse,collections,hashlib,json,pathlib,re,struct
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
H=lambda b:hashlib.sha256(b).digest()
PIN='40724b682af9b8f052e60ba60c6630e7cb052b24c4acebaef5a6fbf3ba8a4d6d'
KEY=bytes.fromhex('9367cf59be9cb72bbc9796adf056201ec1c58adfeaa13f83b2c5b754d6c20170')
MAX=1048576
def req(ok,msg):
 if not ok:raise ValueError(msg)
def pairs(items):
 d={}
 for k,v in items:
  req(k not in d,'DUPLICATE_KEY');d[k]=v
 return d
def strict(x):
 return json.loads(x,object_pairs_hook=pairs,parse_constant=lambda s:(_ for _ in ()).throw(ValueError('NONFINITE')))
def checkpoint(raw,side):
 req(H(raw).hex()==PIN,'PIN');idx=strict(raw);s=strict(side);p=s['payload'];sig=s['signature']
 req(sig['did']=='did:web:csoai.org#board-attestation-1' and sig['alg']=='Ed25519','SIGNER')
 msg=json.dumps(p,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
 req(H(msg).hex()==sig['payload_sha256'] and H(raw).hex()==p['artifact']['sha256'],'SIGNATURE_PREIMAGE')
 Ed25519PublicKey.from_public_bytes(KEY).verify(bytes.fromhex(sig['sig_ed25519']),msg)
 req(p['batches']==[[b['adapter'],b['n_capsules'],b['merkle_root'],b['record_sha256']] for b in idx['batches']],'SIGNED_ROSTER')
 req(p['index_root']==idx['index_root'] and p['n_capsules_total']==idx['n_capsules_total'] and p['n_batches']==len(idx['batches']),'SIGNED_INDEX')
 return idx
def envelope(b,idx,expected):
 req(116<=len(b)<=1140 and b[:4]==b'MCD1' and b[4:36].hex()==PIN,'ENVELOPE')
 batch,pos,n=struct.unpack('>HII',b[36:46]);cid=b[46:78].hex();digest=b[78:110].hex();length,k=struct.unpack('>IH',b[110:116])
 req(cid==expected and batch<len(idx['batches']) and n==idx['batches'][batch]['n_capsules'] and pos<n,'POSITION')
 req(0<length<=MAX and k<=32 and len(b)==116+32*k,'LENGTH')
 node=H(b'\0'+bytes.fromhex(cid));used=0;w=n;i=pos
 while w>1:
  if (i^1)<w:
   req(used<k,'PATH');s=b[116+32*used:148+32*used];used+=1
   node=H(b'\1'+(s+node if i%2 else node+s))
  i//=2;w=(w+1)//2
 req(used==k and node.hex()==idx['batches'][batch]['merkle_root'],'ROOT')
 return digest,length,cid
def raw_identity(body,expected):
 # Extract exact original member spans, requiring compact JSON and distinct keys.
 # This is NOT a general independent JCS number validator; it preserves source lexemes.
 req(not body.startswith(b'\xef\xbb\xbf') and 0<len(body)<=MAX,'BODY_BYTES')
 t=body.decode('utf8');o=strict(t);req(type(o) is dict and t[0]=='{' and t[-1]=='}','BODY')
 req(o['schema'] in ('csoai.measurement-capsule/0.2','csoai.measurement-capsule/0.3'),'SCHEMA')
 req(o['capsule_id']==expected and o['authority_state']=='NONE: measurement only; this capsule grants and records no execution authority','IDENTITY_OR_AUTHORITY')
 dec=json.JSONDecoder(object_pairs_hook=pairs);i=1;fields=[];keys=[]
 while i<len(t)-1:
  start=i;k,j=dec.raw_decode(t,i);req(type(k) is str and t[j]==':','MEMBER');_,end=dec.raw_decode(t,j+1)
  keys.append(k)
  if k!='capsule_id':fields.append(t[start:end])
  i=end
  if i==len(t)-1:break
  req(t[i]==',','COMPACT_MEMBER');i+=1
 req(i==len(t)-1 and keys==sorted(keys,key=lambda s:s.encode('utf-16-be')),'KEY_ORDER')
 req(H(('{' + ','.join(fields)+'}').encode()).hex()==expected,'CAPSULE_ID')
def body_check(body,meta):
 digest,n,cid=meta;req(len(body)==n and H(body).hex()==digest,'BODY_HASH');raw_identity(body,cid)
def main(p):
 idx=checkpoint((p/'index.json').read_bytes(),(p/'index.signed.json').read_bytes())
 cat=strict((p/'catalog.json').read_bytes());req(len(cat)==idx['n_capsules_total']==10629 and len({r['id'] for r in cat})==len(cat),'ROSTER')
 checks=0;controls={}
 for r in cat:
  e=(p/'envelopes'/(r['id']+'.mcd')).read_bytes();meta=envelope(e,idx,r['id']);req(meta==(r['digest'],r['length'],r['id']),'CATALOG')
  body=(p/'objects'/(meta[0]+'.json')).read_bytes();body_check(body,meta);checks+=1
 x=cat[0];e=(p/'envelopes'/(x['id']+'.mcd')).read_bytes();body=(p/'objects'/(x['digest']+'.json')).read_bytes();m=envelope(e,idx,x['id'])
 def refuse(name,fn):
  try:fn()
  except (ValueError,InvalidSignature,KeyError,IndexError):controls[name]='REJECTED';return
  raise AssertionError(name)
 refuse('mutated_raw_body',lambda:body_check(body+b' ',m))
 refuse('wrong_index_pin',lambda:envelope(e[:4]+bytes(32)+e[36:],idx,x['id']))
 refuse('wrong_count',lambda:envelope(e[:42]+struct.pack('>I',0)+e[46:],idx,x['id']))
 refuse('rehashed_body_claim',lambda:raw_identity(body.replace(b'"authority_state":',b'"authority_state":"FAKE","authority_state":',1),x['id']))
 out={'schema':'csoai.detached-independent-replay/0.1','checkpoint_pin':PIN,'verified_receipts_and_original_ids':checks,'controls':controls,'scope':'SEPARATE_PYTHON_IMPLEMENTATION_ON_SAME_OWNER_M2_RAW_LEXICAL_ID_REPLAY_NOT_GENERAL_JCS_OR_INDEPENDENT_OPERATOR','production_authority':False}
 print(json.dumps(out,indent=2,sort_keys=True))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('directory',type=pathlib.Path);main(p.parse_args().directory)
