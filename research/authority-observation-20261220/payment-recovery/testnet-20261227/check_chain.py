import json,urllib.request,hashlib,sys,time
from pathlib import Path
if not __debug__: raise RuntimeError()
def rpc(method,params):
 req=urllib.request.Request('https://sepolia.base.org',data=json.dumps(dict(id=1,jsonrpc='2.0',method=method,params=params)).encode(),headers={'Content-Type':'application/json','User-Agent':'Council-testnet-verifier/1'})
 return json.load(urllib.request.urlopen(req,timeout=14))['result']
def inspect(o,t):
 assert rpc('eth_chainId',[])=='0x14a34'
 r=rpc('eth_getTransactionReceipt',[t])
 assert r and r['transactionHash']==t and r['status']=='0x1'
 assert rpc('eth_getBlockByNumber',[r['blockNumber'],False])['hash']==r['blockHash']
 asset='0x036cbd53842c5426634e7929541ec2318f3dcf7e'
 payer='0xd3816e9bc80126456060cfd4b8831ea2717772d1';payee='0xa7533f4a7f424fe191794f38ba2fcfd56986b6b0'
 if o=='refund26':payer,payee=payee,payer
 addr=lambda s:'0x'+'0'*24+s[2:]
 logs=[l for l in r['logs'] if l['address'].lower()==asset and l['topics']==['0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef',addr(payer),addr(payee)] and int(l['data'],16)==20000]
 assert len(logs)==1 and not logs[0].get('removed',False)
 return dict(order=o,transaction=t,block=r['blockHash'],height=int(r['blockNumber'],16),amount=20000,network='eip155:84532',asset=asset,payer=payer,payee=payee)
if __name__=='__main__':
 for o in sys.argv[1:]:
  tx=json.load(open(o+'.settlement'))['transaction']
  x=inspect(o,tx);print(json.dumps(x),flush=True)
