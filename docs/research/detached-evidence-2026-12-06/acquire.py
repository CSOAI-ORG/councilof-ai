"""Acquire exact already-public artifacts at a fixed signed index revision."""
import json,hashlib,pathlib,subprocess,concurrent.futures
P=pathlib.Path('.');rev='a1e41afcf39abed35cc53ecfee18994fb4fcd709'
base='https://raw.githubusercontent.com/CSOAI-ORG/councilof-ai/'+rev+'/public/measurement-capsules/v0.2/'
def read(name,out):
 subprocess.run(['curl','-fsS','--max-time','25','--max-filesize','2500000',base+name,'-o',str(out)],check=True)
 return out.read_bytes()
for n in ('index.json','index.signed.json'):
 read(n,P/n)
r=(P/'index.json').read_bytes();assert hashlib.sha256(r).hexdigest()=='40724b682af9b8f052e60ba60c6630e7cb052b24c4acebaef5a6fbf3ba8a4d6d'
idx=json.loads(r)
def get(b):
 a=b['adapter'];slug=a+('-'+b['merkle_root'][:12] if sum(z['adapter']==a for z in idx['batches'])>1 else '')
 q=P/'inputs'/slug;q.mkdir(parents=True,exist_ok=False)
 for n in ('record.json','record.signed.json','capsules.jsonl.gz','leaves.json'):read(slug+'/'+n,q/n)
 assert hashlib.sha256((q/'record.json').read_bytes()).hexdigest()==b['record_sha256']
 assert hashlib.sha256((q/'capsules.jsonl.gz').read_bytes()).hexdigest()==b['capsules_sha256']
 print(slug,b['n_capsules'],flush=True)
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:list(pool.map(get,idx['batches']))
