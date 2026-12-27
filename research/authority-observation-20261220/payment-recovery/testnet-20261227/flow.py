from drill import *
import http.client
if not __debug__:raise RuntimeError()
def post(path,body):
 req=urllib.request.Request('http://127.0.0.1:38941/'+path,data=compact(body),headers={'Authorization':secret('buyer')})
 try:
  with urllib.request.urlopen(req,timeout=5) as r:return r.status,json.load(r)
 except urllib.error.HTTPError as e:return e.code,None
 except http.client.RemoteDisconnected:return 'lost',None
def get():
 status,r=post('get',dict(order='sale26'));assert status==200
 p,t=check('sale26')
 assert r['key']==Path('buyer.pub').read_text().strip() and verify(r)==dict(order='sale26',packet=p,tx=t,epoch=2,report=sha(Path('../report26.json').read_bytes()))
 return r
if __name__=='__main__':
 o='sale26';p,t=check(o);data=Path('../report26.json').read_bytes()
 assert sha(data)==json.load(open(o+'.json'))['responseSha256']
 assert post('get',dict(order=o))[0]==404
 votes=json.load(open('approved.json')); seen=set()
 for v in votes:
  msg=verify(dict(key=v['key'],msg=json.loads(base64.b64decode(v['messageB64'])),signature=v['signature']))
  assert v['key'] in pins and msg['result']==[2,True,{o:[p,2,'CLAIMED',t]}]
  seen.add(v['key'])
 assert len(seen)>=2
 state,proofs=read(o); assert state==[2,True,{o:[p,2,'CLAIMED',t]}]
 body=dict(order=o,packet=p,tx=t,proofs=proofs,data=base64.b64encode(data).decode(),drop=True)
 status,_=post('accept',body);print('delivery',status,flush=True);assert status=='lost'
 receipt=get();Path('buyer-receipt.json').write_bytes(compact(receipt))
 assert post('accept',dict(order=o))[0]==409
 assert post('get',dict(order='cancel26'))[0]==404
 assert act(0,'ack',o,p,compact(receipt).decode())=='ACK'
 assert act(1,'ack',o,p,compact(receipt).decode())=='HOLD'
 print('receipt recovered, duplicate held, revoked absent')

