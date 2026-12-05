import os, json, re, subprocess, sys, sqlite3, time, uuid
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from replay import run_worker
account=os.environ['CLOUDFLARE_ACCOUNT_ID']
token=os.environ['CLOUDFLARE_API_TOKEN']
url='https://api.cloudflare.com/client/v4/accounts/'+account+'/queues'
def api(method,path,body=None):
 req=Request(url+path,method=method,data=json.dumps(body).encode() if body is not None else None,headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
 try:
  with urlopen(req,timeout=25) as r: data=json.load(r)
 except HTTPError as e:
  raise RuntimeError(method,path.split('/')[-1],e.code,json.load(e).get('errors')) from None
 if not data['success']: raise RuntimeError(data['errors'])
 return data.get('result')
name='council-receiver-trial-'+uuid.uuid4().hex[:12]
q='/'+api('POST','',{'queue_name':name})['queue_id']
consumer=None
start=time.monotonic()
def log(event,**fields):
 print(json.dumps(dict(event=event,seconds=round(time.monotonic()-start,2),**fields)),flush=True)
def take():
 for _ in range(50):
  try: batch=api('POST',q+'/messages/pull',{'batch_size':1,'visibility_timeout_ms':5000})['messages']
  except RuntimeError as exc:
   if 'unless http_pull mode is enabled' not in str(exc): raise
   time.sleep(2)
   continue
  if batch:return batch[0]
  time.sleep(2)
 raise RuntimeError('redelivery timeout')
try:
 consumer=api('POST',q+'/consumers',{'type':'http_pull','settings':{'max_retries':4,'visibility_timeout_ms':5000}})['consumer_id']
 db=Path(name+'.sqlite')
 with sqlite3.connect(db) as cx:
  cx.executescript('CREATE TABLE seen(key TEXT PRIMARY KEY,payload TEXT);CREATE TABLE effects(key TEXT,payload TEXT);')
 def count():
  with sqlite3.connect(db) as cx:return cx.execute('SELECT count(*) FROM effects').fetchone()[0]
 api('POST',q+'/messages',{'content_type':'text','body':'council-fixture-v1'})
 log('broker-accepted',effects=count())
 first=take()
 state=run_worker(db,first['id'],str(first['body']),'crash-after')
 assert state=='crash-72' and count()==1
 log('after-commit-no-ack',attempt=first.get('attempts'),effects=count(),worker=state)
 second=take()
 assert first['id']==second['id'] and first['body']==second['body'] and first['lease_id']!=second['lease_id']
 state=run_worker(db,second['id'],str(second['body']),'guarded')
 assert state=='duplicate' and count()==1
 log('redelivery',attempt=second.get('attempts'),same_id=True,new_lease=True,effects=count(),worker=state)
 api('POST',q+'/messages/ack',{'acks':[{'lease_id':second['lease_id']}],'retries':[]})
 time.sleep(6)
 batch=api('POST',q+'/messages/pull',{'batch_size':1,'visibility_timeout_ms':5000})['messages']
 assert not batch
 log('after-ack',effects=count(),returned=len(batch))
finally:
 if consumer: api('DELETE',q+'/consumers/'+consumer)
 api('DELETE',q)
 log('temporary-queue-deleted')
