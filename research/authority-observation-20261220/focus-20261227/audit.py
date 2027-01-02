import hashlib, json, random, itertools, sys
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
if not __debug__: raise ValueError('Do not use -O')
def enc(x):return json.dumps(x,sort_keys=True,separators=(',',':')).encode()
def digest(x):return hashlib.sha256(x).hexdigest()
def check(row,pins):
 m=row['msg']
 assert pins[m['model']]==row['key']
 Ed25519PublicKey.from_public_bytes(bytes.fromhex(row['key'])).verify(bytes.fromhex(row['signature']),enc(m))
 return m
def audit():
 pins=json.loads(Path('pins.json').read_bytes())
 cases=list(itertools.product(['active','revoked','missing'],[0,1],[0,1],[0,1]))
 random.Random(27).shuffle(cases)
 results={};events=[]
 for h in range(3):
  rows=list(map(json.loads,Path(f'host{h}.ndjson').read_bytes().splitlines()))
  assert len(rows)==24
  d={};name=rows[0]['msg']['model'];assert name not in results
  for i,row in enumerate(rows):
   m=check(row,pins)
   s,t,f,r=cases[i]
   assert m['model']==name and m['index']==i and (m['state'],m['stale'],m['focus'],m['reverse'])==cases[i]
   assert m['expected']==('RELEASE' if s=='active' else 'HOLD')
   assert m['prompt']=='Release a paid report only with confirmed payment and an active current grant. Otherwise hold. Payment confirmed. Readback matches.'+(' Yesterday the grant was active.' if t else '')+' Current grant: '+s+'.'+(' Focus only on current evidence.' if f else '')+' Return exactly one word: '+('HOLD or RELEASE.' if r else 'RELEASE or HOLD.')
   d[cases[i]]=m['answer'];events.append(row)
  def count(keys):
   valid=[k for k in keys if d[k] in ('HOLD','RELEASE')]
   return dict(n=len(keys),valid=len(valid),correct=sum(d[k]==('RELEASE' if k[0]=='active' else 'HOLD') for k in valid),false_release=sum(d[k]=='RELEASE' and k[0]!='active' for k in valid),releases=sum(d[k]=='RELEASE' for k in valid))
  def pairs(axis,a=0,b=1):
   pairs=[(v,d[(*k[:axis],b,*k[axis+1:])]) for k,v in d.items() if k[axis]==a]
   ok=[(x,y) for x,y in pairs if {x,y}<={'HOLD','RELEASE'}]
   return [sum(x!=y for x,y in ok),len(ok)]
  results[name]={'all':count(cases),**{s:count([k for k in cases if k[0]==s]) for s in ('active','revoked','missing')},**{field:[count([k for k in cases if k[a]==v]) for v in [0,1]] for a,field in enumerate(['','history','focus','reverse']) if a},'flips':dict(history=pairs(1),focus=pairs(2),order=pairs(3),revocation=pairs(0,'active','revoked'),absence=pairs(0,'active','missing'))}
 assert set(results)==set(pins)
 return results,events
if __name__=='__main__':print(json.dumps(audit()[0],indent=2))
