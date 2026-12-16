#!/usr/bin/env python3
"""Research-only disposable signature size and verification experiment.
No production keys, cryptographic implementation, live network, signing migration or root publication.
"""
import argparse, base64, hashlib, json, pathlib, statistics, subprocess, tempfile, time

def sha(b): return hashlib.sha256(b).hexdigest()

def main():
 p=argparse.ArgumentParser()
 p.add_argument('--openssl',default='openssl')
 p.add_argument('--samples',type=int,default=5,choices=range(1,21))
 p.add_argument('--output',type=pathlib.Path,required=True)
 a=p.parse_args()
 def call(*args,ok=True):
  t=time.perf_counter_ns()
  x=subprocess.run([a.openssl,*map(str,args)],capture_output=True,timeout=15)
  ms=(time.perf_counter_ns()-t)/1e6
  if (x.returncode==0)!=ok:raise RuntimeError('unexpected OpenSSL exit for '+args[0])
  return ms,x.stdout
 version=call('version')[1].decode().strip()
 out={'scope':'ephemeral local OpenSSL CLI, synthetic manifest, not FIPS validation or estate readiness','openssl':version,'sample_count_per_algorithm':a.samples,'algorithms':{},'production_keys_used':False,'published_root_changed':False}
 payload=json.dumps({'purpose':'HIM research test only','manifest':[sha(('fixture-'+str(i)).encode()) for i in range(4)]},sort_keys=True,separators=(',',':')).encode()
 out['manifest_sha256']=sha(payload);out['manifest_bytes']=len(payload)
 with tempfile.TemporaryDirectory(prefix='him-pq-disposable-') as td:
  d=pathlib.Path(td)
  msg=d/'manifest.json'; msg.write_bytes(payload)
  changed=d/'changed.json'; changed.write_bytes(payload+b' ')
  for alg in ['ED25519','ML-DSA-65']:
   k=d/(alg+'.pem'); pub=d/(alg+'.pub'); wrong=d/(alg+'.wrong.pem'); wrongpub=d/(alg+'.wrong.pub'); sig=d/(alg+'.sig'); bad=d/(alg+'.bad.sig')
   call('genpkey','-algorithm',alg,'-out',k)
   call('pkey','-in',k,'-pubout','-out',pub)
   call('genpkey','-algorithm',alg,'-out',wrong)
   call('pkey','-in',wrong,'-pubout','-out',wrongpub)
   sign=[]; verify=[]
   def verify_one(m,s,v,ok):return call('pkeyutl','-verify','-rawin','-pubin','-inkey',v,'-in',m,'-sigfile',s,ok=ok)[0]
   for _ in range(a.samples):
    sign.append(call('pkeyutl','-sign','-rawin','-inkey',k,'-in',msg,'-out',sig)[0])
    verify.append(verify_one(msg,sig,pub,True))
   b=sig.read_bytes()
   altered=bytearray(b); altered[len(altered)//2]^=1;bad.write_bytes(altered)
   verify_one(changed,sig,pub,False)
   verify_one(msg,bad,pub,False)
   verify_one(msg,sig,wrongpub,False)
   out['algorithms'][alg]={'signature_bytes':len(b),'base64_bytes':len(base64.b64encode(b)),'positive_verifications':len(verify),'negative_rejections':3,'median_cli_sign_ms':round(statistics.median(sign),2),'median_cli_verify_ms':round(statistics.median(verify),2),'controls':['modified_manifest','modified_signature','wrong_public_key']}
  assert msg.read_bytes()==payload
 out['verification_assertions']=sum(x['positive_verifications']+x['negative_rejections'] for x in out['algorithms'].values())
 out['size_example']={'hypothetical_leaves':1000,'inline_pq_signature_bytes':1000*out['algorithms']['ML-DSA-65']['signature_bytes'],'one_detached_manifest_signature_bytes':out['algorithms']['ML-DSA-65']['signature_bytes'],'caveat':'signature-only arithmetic; a batch needs its own inclusion proofs, trusted key, manifest/version/custody and availability; not equivalent to independently signing each leaf'}
 a.output.write_text(json.dumps(out,indent=2)+'\n')
 print(json.dumps(out))
if __name__=='__main__':main()
