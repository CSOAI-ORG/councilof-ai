from flow import *
def snapshot():
 with concurrent.futures.ThreadPoolExecutor(3) as pool: rows=list(pool.map(lambda i: call(i,['status','','','',2])['result'],range(3)))
 assert isinstance(rows[0],list) and all(r==rows[0] for r in rows)
 return rows[0]
if __name__=='__main__':
 before=snapshot();print('before',sha(compact(before)),flush=True)
 for op in ['stop','start']:
  for i in range(3):
   r=call(i,op,True);assert r['up']==(op=='start');print(i,op,flush=True)
  if op=='stop':
   for i in range(3):assert call(i,['status','','','',2])['result']=='UNAVAILABLE'
 time.sleep(6)
 assert snapshot()==before
 for o in ['sale26','cancel26']:
  p,t=check(o)
  for op in ['reserve','paid','commit','cancel']:
   assert act(1,op,o,p,t)=='HOLD'
 assert get()==json.load(open('buyer-receipt.json'))
 assert post('accept',dict(order='sale26'))[0]==409
 assert post('get',dict(order='cancel26'))[0]==404
 assert snapshot()==before
 print('after',sha(compact(before)),flush=True)

