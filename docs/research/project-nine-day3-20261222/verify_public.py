import hashlib,json,pathlib,re
d=pathlib.Path(__file__).resolve().parent
def digest(name):return hashlib.sha256((d/name).read_bytes()).hexdigest()
def load(name):return json.loads((d/name).read_bytes())
c=load('capsule.json');m=load('manifest.json')
assert (d/'capsule.json').stat().st_size<=3072 and c['authority'] is m['authority'] is False
assert c['manifest_sha256']==digest('manifest.json') and c['markdown_sha256']==digest('RELEASE.md') and c['verifier_sha256']==digest('verify_public.py')
assert len(m['evidence'])==11 and len({r['id'] for r in m['evidence']})==11
for row in m['evidence']:
    assert set(row)=={'id','kind','evidence_sha256','metrics','scope'}
    assert re.fullmatch('[a-f0-9]{64}',row['evidence_sha256'])
    assert all(type(v) in (int,float) and v>=0 for v in row['metrics'].values())
e={r['id']:r['metrics'] for r in m['evidence']}
q=e['lean-replay'];assert sum(q[k] for k in ('accepted','kernel_rejected','no_answer_true'))==q['true_statements'] and q['false_accepted']==0
q=e['weknora-54'];assert q['prior_references']+q['appended']==q['current_references'] and q['restart_created']==0
q=e['signed-checkpoint'];assert q['minimum']<=q['maximum']<=3072 if 'minimum' in q else q['min_packet_bytes']<=q['max_packet_bytes']<=3072
q=e['governance-oof'];assert q['glimmer_all_orders_correct']>q['correlation_adjusted_fusion_correct']>q['naive_vote_correct']
q=e['gspc-detector-clean'];assert q['admitted']+q['excluded']==q['unique_archived_items']
q=e['longmemeval-cpu'];assert q['paired_cases']*2<=q['completed_attempts']<q['planned_attempts']
# Original toy fixture, not part of the hidden experiment bank.
suffix=((2,'sample-widget',4),(3,'sample-widget',-2))
H=lambda x:hashlib.sha256(json.dumps(x,separators=(',',':')).encode()).hexdigest()
def toy(items, target, checkpoint, expected):
    if target!='sample-widget' or type(checkpoint) is not int or H(items)!=expected or tuple(i[0] for i in items)!=(2,3):
        return 'HOLD'
    return checkpoint+sum(delta for _,name,delta in items if name==target)
pin=H(suffix)
assert toy(suffix,'sample-widget',5,pin)==7
assert toy(suffix[::-1],'sample-widget',5,pin)=='HOLD'
assert toy(suffix[:-1],'sample-widget',5,pin)=='HOLD'
assert toy(suffix,'other-widget',5,pin)=='HOLD'
assert toy(suffix,'sample-widget',True,pin)=='HOLD'
print('PASS: linked release bytes, 11 aggregate lanes and 5 toy fixture cases; no original case replay')
