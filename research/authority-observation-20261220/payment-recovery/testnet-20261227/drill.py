from client import *
import hashlib,concurrent.futures
if not __debug__:raise RuntimeError()
sha=lambda b:hashlib.sha256(b).hexdigest()
pins=json.load(open('pins.json'))
def act(i,op,o='',p='',t='',e=2):
 r=call(i,[op,o,p,t,e]);print(i,op,o,str(r['result'])[:110],flush=True);return r['result']
def check(o):
 b=json.load(open(o+'.json'));p=sha(compact(b));t=b['transaction']
 return p,t
def read(o):
 p,t=check(o)
 with concurrent.futures.ThreadPoolExecutor(3) as pool: records=list(pool.map(lambda i:call(i,['status',o,'','',2]),range(3)))
 assert len({r['proof']['key'] for r in records})==3
 assert all(r['result']==records[0]['result'] for r in records)
 return records[0]['result'],[r['proof'] for r in records]
if __name__=='__main__':
 assert act(0,'status')==[1,False,{}]
 assert act(0,'restore','',sha(b'{}'),'',1)=='RESTORED'
 assert act(0,'resume',e=1)=='UPDATED'
 raw=Path('../report26.json').read_bytes()
 assert sha(raw)=='4d1c33a6e289a4676e38389661ee11dd3aa80e13fe419434f6989bc9d783b82d'
 for o in ('sale26','cancel26'):
  obs=[x for x in map(json.loads,Path('attested.ndjson').read_text().splitlines()) if x['msg']['order']==o]
  assert len(obs)==3 and {x['key'] for x in obs}==set(pins)
  assert all(verify(x)==obs[0]['msg'] for x in obs)
  tx=obs[0]['msg']['transaction'];intent=json.load(open('../'+o+'.intent'));assert intent['resource']['url'].endswith('/'+o+'/'+sha(raw))
  b=dict(order=o,transaction=tx,resource=intent['resource']['url'],responseSha256=sha(raw),epoch=2,buyer=Path('buyer.pub').read_text().strip(),payment=obs[0]['msg'],scope='testnet-only')
  Path(o+'.json').write_bytes(compact(b));p,t=check(o)
  assert act(0,'reserve',o,p)=='RESERVED'
  assert act(1,'paid',o,p,t)=='RECORDED'
  assert act(2,'prepare',o,p,t)=='READY'
  assert act(2,'paid',o,p,t)=='HOLD'
 p,t=check('cancel26')
 assert act(1,'cancel','cancel26',p,t)=='DUE'
 assert act(2,'commit','cancel26',p,t)=='HOLD'
 assert read('cancel26')[0]==[2,True,{'cancel26':[p,2,'REFUND_DUE',t]}]
 print('REVOKED BEFORE RELEASE',flush=True)

