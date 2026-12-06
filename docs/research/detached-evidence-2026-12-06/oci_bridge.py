"""Local OCI image-layout candidate using original signed artifacts.
Tests local descriptor semantics and digest retrieval, not registry conformance."""
import copy,gzip,hashlib,json,pathlib
from independent import checkpoint,envelope,body_check
p=pathlib.Path('.');work=p/'hardening';out=p/'oci-layout';out.mkdir(mode=0o700)
blobs=out/'blobs/sha256';blobs.mkdir(parents=True)
H=lambda b:hashlib.sha256(b).hexdigest()
enc=lambda x:json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def need(ok,why):
 if not ok:raise ValueError(why)
def put(raw,media):
 d=H(raw);f=blobs/d
 if f.exists():need(f.read_bytes()==raw,'CAS_COLLISION')
 else:f.write_bytes(raw)
 return {'mediaType':media,'digest':'sha256:'+d,'size':len(raw)}
def get(d):
 need(set(d)>={'mediaType','digest','size'},'DESCRIPTOR')
 digest=d['digest'];need(digest.startswith('sha256:') and len(digest)==71 and all(c in '0123456789abcdef' for c in digest[7:]),'DIGEST')
 raw=(blobs/digest[7:]).read_bytes()
 need(len(raw)==d['size'] and H(raw)==digest[7:],'BLOB')
 return raw
def manifest(kind,layers,subject=None):
 o={'schemaVersion':2,'mediaType':'application/vnd.oci.image.manifest.v1+json','artifactType':kind,'config':put(b'{}','application/vnd.oci.empty.v1+json'),'layers':layers}
 if subject:o['subject']=subject
 return put(enc(o),'application/vnd.oci.image.manifest.v1+json')
idxraw=(work/'index.json').read_bytes();signed=(work/'index.signed.json').read_bytes();idx=checkpoint(idxraw,signed)
subject=manifest('application/vnd.csoai.historical-index.v1', [put(idxraw,'application/json'),put(signed,'application/json')])
catalog=json.loads((work/'catalog.json').read_bytes())
by_id={r['id']:r for r in catalog}
refs=[];n=0
for b in idx['batches']:
 a=b['adapter'];slug=a+('-'+b['merkle_root'][:12] if sum(z['adapter']==a for z in idx['batches'])>1 else '')
 folder=p/'inputs'/slug
 layers=[put((folder/f).read_bytes(),'application/gzip' if f.endswith('.gz') else 'application/json')|{'annotations':{'org.opencontainers.image.title':f}} for f in ('record.json','record.signed.json','capsules.jsonl.gz','leaves.json')]
 ref=manifest('application/vnd.csoai.historical-batch.v1',layers,subject)
 refs.append(ref)
 # Resolve exact original blob by digest; check every actual body under its receipt.
 m=json.loads(get(ref));need(m['subject']==subject,'SUBJECT')
 for d in m['layers']:get(d)
 records=json.loads(get(m['layers'][0]));need(H(get(m['layers'][0]))==b['record_sha256'],'RECORD_PIN')
 raw=get(m['layers'][2]);need(H(raw)==b['capsules_sha256'],'STREAM_PIN')
 for line in gzip.decompress(raw).splitlines():
  body=json.loads(line);cid=body['capsule_id'];entry=by_id[cid]
  meta=envelope((work/'envelopes'/(cid+'.mcd')).read_bytes(),idx,cid)
  body_check(line,meta);need(line==(work/'objects'/(entry['digest']+'.json')).read_bytes(),'BODY_PARITY');n+=1
need(n==10629 and len(refs)==12,'ROSTER')
(out/'oci-layout').write_bytes(enc({'imageLayoutVersion':'1.0.0'}))
(out/'index.json').write_bytes(enc({'schemaVersion':2,'mediaType':'application/vnd.oci.image.index.v1+json','manifests':[subject]+refs}))
controls={}
def refuse(name,fn):
 try:fn()
 except (ValueError,FileNotFoundError):controls[name]='REJECTED';return
 raise AssertionError(name)
bad=copy.deepcopy(refs[0]);bad['size']+=1;refuse('wrong_blob_size',lambda:get(bad))
bad=copy.deepcopy(refs[0]);bad['digest']='sha256:'+'0'*64;refuse('unknown_blob_digest',lambda:get(bad))
def check_ref(m):need(m['subject']==subject,'SUBJECT')
m=json.loads(get(refs[0]));m['subject']=refs[1];refuse('wrong_referrer_subject',lambda:check_ref(m))
# Use existing in-toto reference predicate shape, not a newly signed attestation.
b=next(x for x in idx['batches'] if x['adapter']=='tool_drift')
url='https://raw.githubusercontent.com/CSOAI-ORG/councilof-ai/a1e41afcf39abed35cc53ecfee18994fb4fcd709/public/measurement-capsules/v0.2/tool_drift/capsules.jsonl.gz'
statement={'_type':'https://in-toto.io/Statement/v1','subject':[{'name':'historical signed index artifact','digest':{'sha256':H(idxraw)}}],'predicateType':'https://in-toto.io/attestation/reference/v0.1','predicate':{'attester':{'id':'urn:csoai:research:detached-evidence-20261206'},'references':[{'downloadLocation':url,'digest':{'sha256':b['capsules_sha256']},'mediaType':'application/gzip'}]}}
(p/'unsigned-in-toto-reference.json').write_bytes(enc(statement)+b'\n')
res={'schema':'csoai.detached-oci-layout-study/0.1','subject_manifest':subject,'batch_referrers':len(refs),'local_blobs':len(list(blobs.iterdir())),'verified_original_bodies_from_oci_layers':n,'negative_controls':controls,'unsigned_reference_predicate':'CREATED_NOT_SIGNED','scope':'LOCAL_OCI_LAYOUT_AND_DESCRIPTOR_DIGEST_TEST_NOT_ORAS_REGISTRY_CONFORMANCE_OR_DEPLOYMENT','production_authority':False}
(p/'oci-result.json').write_text(json.dumps(res,indent=2)+'\n');print(json.dumps(res,indent=2))
