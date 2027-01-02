"""From this directory, python3 verify.py [--chain]. Python 3.10+ and cryptography."""
import base64,hashlib,json,sys
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
if not __debug__:raise RuntimeError('Assertions required')
def load(name):return json.loads(Path(name+'.json').read_bytes())
def rows(name):return list(map(json.loads,Path(name+'.ndjson').read_bytes().splitlines()))
def enc(v):return json.dumps(v,sort_keys=True,separators=(',',':')).encode()
def sha(v):return hashlib.sha256(v).hexdigest()
def signed(v,pins):
 assert v['key'] in pins
 Ed25519PublicKey.from_public_bytes(bytes.fromhex(v['key'])).verify(bytes.fromhex(v['signature']),enc(v['msg']))
 return v['msg']
def verify():
 data=load('orders');pins=data['pins'];assert pins==["3fffc6b277e2eb5e563588d4a2978e056d5c88dc8aeaa39f3ef23b44ab0aec8a","c60c18c1cd147d2b04cbd5d0274686c1a1944c7d6d544fe2c9dd214835411fb6","132ed4dab68acc0f6301a7f5fa943433fc2b3416f7c2f79869f765d8c2a76db0"]
 report=sha(Path('report26.json').read_bytes());assert report=='4d1c33a6e289a4676e38389661ee11dd3aa80e13fe419434f6989bc9d783b82d'
 assert sha(Path('models.ndjson').read_bytes())==load('report26')['sha256']
 for i,v in enumerate(rows('models')):signed(v,[pins[i//10]])
 assert len(rows('models'))==30
 a,b='sale26','cancel26';buyer='9ddc02ab55e4257d057699722b0b40ee48b93ff1442581138cde046679cc7fb7'
 obs=rows('observations');assert len(obs)==9
 tx={}
 for o in [a,b,'refund26']:
  block=[v for v in obs if v['msg']['order']==o]
  assert len(block)==3 and {v['key'] for v in block}==set(pins)
  d=block[0]['msg'];assert all(signed(v,pins)==d for v in block)
  assert d['amount']==20000 and d['network']=='eip155:84532'
  tx[o]=d['transaction']
  if o in [a,b]:
   assert data[o]==dict(order=o,transaction=tx[o],resource='https://example.invalid/experiment/'+o+'/'+report,responseSha256=report,epoch=2,buyer=buyer,payment=d,scope='testnet-only')
 assert list(tx.values())==["0xdf2aeb47cb76d5bad620e755922479c2d04ad2a2e2b6e769178af65a57072062","0x5cd2f7fc95c8ab82d35ca5ea35846dadd1995845fb25bc59fee4bdc4663dcebe","0x1be4a77a436a403df7151798c509294f814bd9c1603739b8a63df53212f9a7c0"]
 packet={o:sha(enc(data[o])) for o in [a,b]}
 receipt=data['buyer-receipt'];rh=sha(enc(receipt))
 assert signed(receipt,[buyer])==dict(order=a,packet=packet[a],tx=tx[a],epoch=2,report=report)
 inbox=signed(load('inbox'),[pins[1]])
 assert inbox['inbox_count']==1 and inbox['order']==a and inbox['integrity']=='ok' and inbox['report']==report and inbox['receipt_sha256']==rh
 route=signed(load('route'),[pins[1]])
 assert route['report']==report and route['replay']=='held'
 voters=rows('voters');assert len(voters)==95
 ms=[];challenges=set()
 for v in voters:
  m=signed(v,pins);i=pins.index(v['key']);ms.append(m)
  if 'slot' in m:assert m['slot']==i
  else:
   assert m['node']=='127.0.0.1:'+str(38910+i)
   assert m['challenge'] not in challenges;challenges.add(m['challenge'])
   op,o,p,t,e=m['request']
   if o in packet and op!='status':
    assert p==packet[o] and e==2
    if op=='ack':assert json.loads(t)==receipt
    elif op=='refunded':assert o==b and t==tx['refund26']
    elif op!='reserve':assert t==tx[o]
 def events(op,o):
  return [m['result'] for m in ms if m.get('request',[])[:2]==[op,o]]
 assert events('commit',a)==['GRANTED','HOLD','HOLD','HOLD','STALE']
 assert events('commit',b)==['HOLD','HOLD','HOLD','STALE']
 assert events('ack',a)==['ACK','HOLD'] and not events('ack',b)
 assert events('cancel',b)==['DUE','HOLD','HOLD']
 assert events('refunded',b)==['ACK','HOLD','HOLD']
 for o in [a,b]:
  assert events('paid',o)==['RECORDED','HOLD','HOLD','HOLD']
  assert events('reserve',o)==['RESERVED','HOLD','HOLD']
  assert events('prepare',o)==['READY','HOLD']
 assert events('pause','')==['UPDATED']
 claimed=[2,True,{a:[packet[a],2,'CLAIMED',tx[a]]}]
 assert len(data['approved'])==3 and {v['key'] for v in data['approved']}==set(pins)
 for v in data['approved']:
  m=signed(dict(v,msg=json.loads(base64.b64decode(v['messageB64']))),pins)
  assert m['result']==claimed and m['request']==['status',a,'','',2] and m['node']=='127.0.0.1:'+str(38910+pins.index(v['key']))
 state=[2,True,{a:[packet[a],2,'ACKED',tx[a],rh],b:[packet[b],2,'REFUND_DUE',tx[b]]}]
 def snapshot(idx):
  assert {v['key'] for v in voters[idx:idx+3]}==set(pins)
  assert all(m['request']==['status','','','',2] and m['result']==state for m in ms[idx:idx+3])
 for j,k in [(35,52),(66,86)]:
  if j==66:state[2][b]=[packet[b],2,'REFUNDED',tx[b],tx['refund26']]
  snapshot(j-3);snapshot(j+6);snapshot(k)
  assert [(r['op'],r['slot'],r['up']) for r in ms[j:j+6]]==[(op,i,op=='start') for op in ('stop','start') for i in range(3)]
  for i in range(3):
   assert ms[j-3+i]['at']<ms[j+i]['time']<ms[j+3+i]['time']<ms[j+6+i]['at']
  print('Restart snapshot',sha(enc(state)))
 state[:2]=[3,False];snapshot(92)
 print('PASS 95 voter records, 9 chain observations, 3 reader proofs, buyer, inbox, route. Test keys only.')
 if '--chain' in sys.argv:
  from check_chain import inspect,rpc
  n=load('nonces');assert len(set(n.values()))==4
  for o,t in tx.items():
   assert inspect(o,t)==next(v['msg'] for v in obs if v['msg']['order']==o)
   receipt=rpc('eth_getTransactionReceipt',[t])
   assert any(l['address'].lower()==data[a]['payment']['asset'] and l['topics'][0]=='0x98de503528ee59b575ef0c0a2576a82497bfc029a5685b209e9ec333479b10a5' and l['topics'][-1]==n['return27' if o=='refund26' else o] for l in receipt['logs'])
  d=data[a]['payment']
  def read(method,addr,tail=''):
   return int(rpc('eth_call',[{'to':d['asset'],'data':'0x'+method+'0'*24+addr[2:]+tail},hex(77093600)]),16)
  assert [read('70a08231',d[k]) for k in ('payer','payee')]==[19980000,20000]
  assert [read('e94a0102',d['payer' if k in (a,b) else 'payee'],n[k][2:]) for k in (a,b,'refund26','return27')]==[1,1,0,1]
  print('PASS Base Sepolia receipts, authorization events, historical balances and nonce states')
if __name__=='__main__':
 verify()
 import audit_models
