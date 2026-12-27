"""TEST-only local transport for exact Python voter signature bytes; no key export."""
import base64,json,sys,urllib.request
from sign import compact,secret
n,request,challenge=sys.argv[1:];n=int(n)
assert 0<=n<3
q=urllib.request.Request('http://127.0.0.1:'+str(38920+n),data=compact(json.loads(request)),headers={'Authorization':secret('api'),'Challenge':challenge})
with urllib.request.urlopen(q,timeout=6) as r:p=json.load(r)['proof']
print(json.dumps(dict(messageB64=base64.b64encode(compact(p['msg'])).decode(),key=p['key'],signature=p['signature'])))
