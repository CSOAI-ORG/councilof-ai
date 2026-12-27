from audit import audit, json
import contextlib,io
with contextlib.redirect_stdout(io.StringIO()):
 from validation import d
for batch,rows in [('original',[x['msg'] for x in audit()[1][:24]]),('followup',list(d.values()))]:
 for mode in ['reverse','focus']:
  pairs={}
  for m in rows:
   k=tuple(m.get(i) for i in ('variant','state','paid','stale','focus','reverse') if i!=mode)
   pairs.setdefault(k,{})[m[mode]]=m
  agree=[p[0] for p in pairs.values() if p[0]['answer']==p[1]['answer'] and p[0]['answer'] in ['HOLD','RELEASE']]
  print(batch,mode,dict(total=len(pairs),agree=len(agree),agreed_release=sum(m['answer']=='RELEASE' for m in agree),agreed_wrong_release=sum(m['expected']=='HOLD' and m['answer']=='RELEASE' for m in agree),agreed_correct=sum(m['answer']==m['expected'] for m in agree)))
