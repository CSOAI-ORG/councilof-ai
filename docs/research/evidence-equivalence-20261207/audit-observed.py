import pathlib,json,hashlib,re,base64,gzip
from collections import Counter
p=pathlib.Path('.')
h=lambda x:hashlib.sha256(x).hexdigest()
def dump(name,obj): (p/name).write_text(json.dumps(obj,indent=2,sort_keys=True)+'\n')
bank=json.loads((p/'bank.json').read_bytes())
cases={c['case_id']:c for c in bank}
for c in bank:
 src=p/c['source_url'].split('/')[-1]
 assert h(src.read_bytes())==c['source_sha256']
 lo,hi=c['source_lines']
 # Source lines are 1-based, inclusive; the bank excerpt is whitespace-normalized.
 assert ' '.join(src.read_text().splitlines()[lo-1:hi]).split()==c['excerpt'].split()
result={}
allrows={}
for model in ('prelude','qwen'):
 data=[json.loads(l) for l in (p/f'{model}-observed.jsonl').read_text().splitlines()]
 start=data[0]; rows=[x for x in data if x['stage']=='OBSERVATION']
 assert start['realm']=='OBSERVED' and start['bank_sha256']==h((p/'bank.json').read_bytes()) and start['method_sha256']==h((p/'replay.py').read_bytes())
 assert len(rows)==14 and len({(r['case_id'],r['condition'],r['repeat']) for r in rows})==14
 for r in rows:
  c=cases[r['case_id']]; assert r['source_sha256']==c['source_sha256'] and r['expected']==c['expected'] and r['request']['prompt']==c['prompt']
  assert r['request_sha256']==h(json.dumps(r['request'],ensure_ascii=True,separators=(',',':')).encode())
  assert h(r['raw_response'].encode())==r['response_sha256'] and h(r['completion'].encode())==r['completion_sha256']
  raw=json.loads(r['raw_response']); assert raw['content']==r['completion']
  m=re.match(r'^\s*([AB])\b',raw['content']); choice=m.group(1) if m else None
  assert choice==r['choice'] and r['correct']==(choice==c['expected'] if c['expected'] is not None else None)
  assert bool(raw.get('completion_probabilities'))==r['probability_trace_present']
 groups=[]
 for cid in cases:
  g=[r for r in rows if r['case_id']==cid and r['condition']=='greedy']
  assert len(g)==3 and {r['repeat'] for r in g}=={0,1,2}
  assert len({r['request_sha256'] for r in g})==1
  raw=[json.loads(r['raw_response']) for r in g]
  keys=set().union(*(set(x) for x in raw))
  missing=object()
  diff=sorted(k for k in keys if any(x.get(k,missing)!=raw[0].get(k,missing) for x in raw))
  traces=[x.get('completion_probabilities') for x in raw]
  sam=[r for r in rows if r['case_id']==cid and r['condition']=='sampled']
  groups.append(dict(case_id=cid,unique_completion_hashes=len({r['completion_sha256'] for r in g}),unique_response_hashes=len({r['response_sha256'] for r in g}),changed_top_level_fields=diff,trace_available=sum(bool(t) for t in traces),trace_equal=all(bool(t) for t in traces) and all(t==traces[0] for t in traces),trace_length=len(traces[0] or []),correct=sum(r['correct'] is True for r in g) if cases[cid]['expected'] else None,sampled_unique=len({r['completion_sha256'] for r in sam})))
 result[model]={'start':start,'rows':len(rows),'correct':sum(r['correct'] is True for r in rows),'graded':sum(r['expected'] is not None for r in rows),'traces':sum(r['probability_trace_present'] for r in rows),'groups':groups}
 allrows[model]=rows
cross=[]
for cid in cases:
 a,b=[next(r for r in allrows[m] if r['case_id']==cid and r['condition']=='greedy') for m in ('prelude','qwen')]
 cross.append({'case_id':cid,'completion_identical':a['completion']==b['completion'],'choice_agreement':a['choice']==b['choice'] if a['expected'] else None})
dump('replay-audit.json',{'realm':'OBSERVED','models':result,'cross_model_first_repeat':cross,'scope':'Local integrity and comparison only; no signature, independent acceptance, full activations or general capability ranking.'})
data=[json.loads(l) for l in (p/'router-train.jsonl').read_text().splitlines()]
r=next(x for x in data if x['stage']=='TRAINED')
assert h((p/'train-router.py').read_bytes())==r['method_sha256'] and h((p/'nist-playbook.csv').read_bytes())==r['source_sha256']
chunks=sorted((x for x in data if x['stage']=='MODEL_CHUNK'),key=lambda x:x['index'])
assert [x['index'] for x in chunks]==list(range(len(chunks)))
# The emitter splits base64, not the uncompressed model.
model=gzip.decompress(base64.b64decode(''.join(x['data'] for x in chunks)))
assert h(model)==r['model_sha256']
(p/'router-model.json').write_bytes(model)
pred=[x for x in data if x['stage']=='PREDICTION']
assert len(pred)==r['test_rows']==len({x['id'] for x in pred})
assert sum(x['expected']==x['predicted'] for x in pred)==r['test_correct']
assert sum(x['expected']==r['majority_class'] for x in pred)==r['majority_correct']
r['promotion']='HOLD_BELOW_MAJORITY_BASELINE'
dump('router-report.json',r)
(p/'router-predictions.jsonl').write_text(''.join(json.dumps(x,sort_keys=True)+'\n' for x in pred))
print('AUDIT_OK',json.dumps({'rows':sum(x['rows'] for x in result.values()),'traces':sum(x['traces'] for x in result.values()),'cross':cross,'router':r['promotion']}))
