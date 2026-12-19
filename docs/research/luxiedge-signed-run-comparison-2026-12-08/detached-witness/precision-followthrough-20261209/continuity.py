"""Read-only dated historical and correction evidence review. No publication authority."""
import contextlib,io,runpy,pathlib,json,hashlib,collections,datetime
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
p=pathlib.Path('.')
H=lambda b:hashlib.sha256(b).hexdigest()
with contextlib.redirect_stdout(io.StringIO()):
    v=runpy.run_path('historical-verifier.py')
dates=['2026-12-05','2026-12-06','2026-12-07','2026-12-08']
records=[]
for d in dates:
    b=(p/'indexes'/f'{d}.json').read_bytes()
    s=(p/'indexes'/f'{d}.signed.json').read_bytes()
    q=v['verify_index'](b,json.loads(s))
    if records:v['link'](records[-1][1],q,records[-1][0])
    records.append((b,q,s))
last=records[-1][1]
stale=[{'adapter':k,'state':a['state'],'last_good_date':a['last_good_date'],'age_days_at_index':(datetime.date.fromisoformat(last['date'])-datetime.date.fromisoformat(a['last_good_date'])).days,'review':'RECHECK_REQUIRED','authority':'NONE'} for k,a in last['freshness']['adapters'].items() if a['state']=='NOT_UPDATED']
# Distinct dated index nodes point to the same committed capsule root. Pending work is a derived view.
nodes=[{'id':'index:'+q['date'],'kind':'SIGNED_HISTORICAL_INDEX','source_sha256':H(b),'signature_file_sha256':H(s),'root':q['index_root'],'sequence':q['chain_seq']} for b,q,s in records]
nodes += [{'id':'root:'+r,'kind':'CAPSULE_ROOT'} for r in sorted({q['index_root'] for b,q,s in records})]
edges=[{'from':'index:'+q['date'],'to':'root:'+q['index_root'],'relation':'COMMITS_TO'} for b,q,s in records]
edges += [{'from':'index:'+dates[i],'to':'index:'+dates[i-1],'relation':'PREDECESSOR'} for i in range(1,len(dates))]
for x in stale:
    nodes.append({'id':'review:'+x['adapter'],'kind':'DERIVED_RECHECK',**x})
    edges.append({'from':'index:'+last['date'],'to':'review:'+x['adapter'],'relation':'DECLARES_NOT_UPDATED'})
raw=(p/'current-corrections.json').read_bytes()
c=json.loads(raw);a=c['signature']['attestation'];s=c['signature']
excluded={'signature','signature_state','signature_check','correction_latency','note','fix_requires'}
canon=lambda x:json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
body=canon({k:z for k,z in c.items() if k not in excluded})
assert H(body)==a['content_id']==s['id']
assert len(body)==a['ledger_canonical_bytes'] and len(c['corrections'])==a['entries']
assert len({r['id'] for r in c['corrections']})==len(c['corrections'])
key=v['KEY'];Ed25519PublicKey.from_public_bytes(bytes.fromhex(key)).verify(bytes.fromhex(s['signature']),canon(a))
legacy=(p/'live-legacy-corrections.json').read_bytes()
assert legacy==(p/'master-corrections.json').read_bytes()==(p/'corrections.json').read_bytes()
l=json.loads(legacy);ids=[r['refutation_id'] for r in l['corrections']]
assert l['total']==9 and len(ids)==len(set(ids))==10
fix={'kind':'CANDIDATE_ONLY','source_url':'https://councilof.ai/interop/corrections-feed.json','source_sha256':H(legacy),'declared_total':l['total'],'recomputed_distinct_entries':len(set(ids)),'recommended_display_total':len(set(ids)),'action':'derive count at presentation boundary and retain historical bytes; owner review before public correction','authority':'NONE','canonical_ledger_unchanged':True}
(p/'correction-candidate.json').write_text(json.dumps(fix,indent=2,sort_keys=True)+'\n')
out={'schema':'csoai.research.continuity-and-correction-readback/0.1','hf_revision':'908d9c6ae2630d8cbc4bbcc687beb56e9d78e19a','historical_indexes_verified':len(records),'predecessor_links_verified':len(records)-1,'distinct_capsule_roots':len({q['index_root'] for b,q,s in records}),'last_index_date':last['date'],'capsule_count':last['n_capsules_total'],'stale_sources':stale,'graph':{'nodes':nodes,'edges':edges},'corrections_api_readback':{'source':'https://councilof.ai/api/corrections','response_sha256':H(raw),'checked_at_reported':c['signature_check']['checked_at'],'canonical_body_sha256':H(body),'signature_verified_against_documented_public_key':True,'entries':len(c['corrections']),'scope':'Detached signature covers the canonical ledger body, not proof that every correction is resolved; no append-only guarantee.'},'legacy_count_candidate':fix,'authority':'NONE','limits':'No new GSPC measurements, current key revocation check, independent operator or correction admission. Graph branch labels are observed pending states, not physical fingerprints.'}
(p/'continuity-result.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print(json.dumps({k:z for k,z in out.items() if k!='graph'},indent=2))
print('graph',len(nodes),len(edges))
