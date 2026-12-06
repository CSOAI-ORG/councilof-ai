"""Generate one local registration/receipt experiment over exact public artifacts.
Ephemeral ECDSA keys never written; only public vectors retained."""
import cbor2,hashlib,json, pathlib,sys,statistics
from cryptography.hazmat.primitives.asymmetric import ec,utils
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.exceptions import InvalidSignature
from verify_lab import H,enc,ISS,TS,LOG,root,path,check_statement,check_receipt,verify_bundle
base=pathlib.Path(sys.argv[1]);out=pathlib.Path('vectors');out.mkdir(exist_ok=False)
a=ec.generate_private_key(ec.SECP256R1());b=ec.generate_private_key(ec.SECP256R1())
def key(k):return k.public_key().public_bytes(serialization.Encoding.X962,serialization.PublicFormat.UncompressedPoint)
ak,bk=key(a),key(b)
def sign(k,h,unprotected,payload,detached=False):
 p=enc(h);signature=k.sign(enc(['Signature1',p,b'',payload]),ec.ECDSA(hashes.SHA256()))
 r,s=utils.decode_dss_signature(signature)
 return enc(cbor2.CBORTag(18,[p,unprotected,None if detached else payload,r.to_bytes(32,'big')+s.to_bytes(32,'big')]))
# Local preconfigured policy; artifact itself is registered first, with explicit lab scope.
regpolicy=enc({'profile':'csoai.scitt-local-lab-registration/0.1','issuer':ISS,'issuer_key_sha256':H(ak),'ts':TS,'ts_key_sha256':H(bk),'entry':'canonical tagged Sign1 with empty unprotected map','production_authority':False})
artifacts=[('registration-policy','policy',regpolicy)]
idx=json.loads((base/'index.json').read_bytes())
for x in idx['batches']:
 ad=x['adapter'];slug=ad+('-'+x['merkle_root'][:12] if sum(y['adapter']==ad for y in idx['batches'])>1 else '')
 raw=(base/'inputs'/slug/'record.json').read_bytes();assert H(raw).hex()==x['record_sha256']
 artifacts.append(('batch-record',slug,raw))
for n in ('prior-index.json','index.json'):
 raw=(base/'hardening'/n).read_bytes();artifacts.append(('index-checkpoint',n,raw))
entries=[];leaves=[]
for i,(kind,name,raw) in enumerate(artifacts):
 subject='urn:csoai:lab:artifact:'+name
 h={1:-7,3:'application/cbor',4:H(ak)[:16],15:{1:ISS,2:subject}}
 body=enc({'profile':'csoai.lab.hash-statement/0.1','hash_alg':'sha-256','digest':H(raw),'bytes':len(raw),'kind':kind,'production_authority':False})
 statement=sign(a,h,{},body);row={'position':i,'subject':subject,'kind':kind,'artifact_sha256':H(raw).hex(),'artifact_bytes':len(raw),'statement_sha256':H(statement).hex(),'statement_bytes':len(statement)}
 check_statement(statement,ak,row);assert statement not in leaves
 leaves.append(statement);entries.append(row);(out/f'statement-{i:02}.cbor').write_bytes(statement)
def receipt(items,i):
 h={1:-7,4:H(bk)[:16],15:{1:TS,2:LOG},395:1}
 proof=enc([len(items),i,path(items,i)])
 return sign(b,h,{396:{-1:[proof]}},root(items),True)
for i,r in enumerate(entries):
 raw=receipt(leaves,i);check_receipt(raw,leaves[i],bk,len(leaves),i,root(leaves));(out/f'receipt-{i:02}.cbor').write_bytes(raw)
 r.update(receipt_sha256=H(raw).hex(),receipt_bytes=len(raw))
 if i<13:(out/f'old-receipt-{i:02}.cbor').write_bytes(receipt(leaves[:13],i))
(out/'issuer-public.bin').write_bytes(ak);(out/'ts-public.bin').write_bytes(bk);(out/'registration-policy.cbor').write_bytes(regpolicy)
m={'schema':'csoai.cose-local-lab-vector-manifest/0.1','issuer_key_sha256':H(ak).hex(),'ts_key_sha256':H(bk).hex(),'old_root':root(leaves[:13]).hex(),'new_root':root(leaves).hex(),'entries':entries,'scope':'LOCAL_EPHEMERAL_KEYS_NOT_EXTERNAL_TS','production_authority':False}
(out/'manifest.json').write_text(json.dumps(m,indent=2)+'\n')
r=verify_bundle(out)
# Strict receiver controls; no accepted mutated input. Exact expected root and key independently configured in this lab.
controls=[]
def reject(name,fn):
 try:fn()
 except (ValueError,InvalidSignature,TypeError,KeyError,IndexError,cbor2.CBORDecodeError):controls.append(name);return
 raise AssertionError(name)
i=4;raw=(out/f'receipt-{i:02}.cbor').read_bytes();rr=cbor2.loads(raw)
reject('wrong_ts_key',lambda:check_receipt(raw,leaves[i],ak,15,i,root(leaves)))
reject('wrong_position',lambda:check_receipt(raw,leaves[i],bk,15,i+1,root(leaves)))
reject('wrong_size',lambda:check_receipt(raw,leaves[i],bk,16,i,root(leaves)))
reject('wrong_entry',lambda:check_receipt(raw,leaves[i+1],bk,15,i,root(leaves)))
reject('wrong_root',lambda:check_receipt(raw,leaves[i],bk,15,i,bytes(32)))
reject('trailing_cbor',lambda:check_receipt(raw+b'\x00',leaves[i],bk,15,i,root(leaves)))
reject('wrong_issuer_key',lambda:check_statement(leaves[i],bk,entries[i]))
bad=dict(entries[i]);bad['artifact_sha256']='00'*32;reject('wrong_artifact_digest',lambda:check_statement(leaves[i],ak,bad))
bad=dict(entries[i]);bad['subject']+=':other';reject('wrong_subject',lambda:check_statement(leaves[i],ak,bad))
x=cbor2.loads(raw);v=list(x.value);v[3]=bytes([v[3][0]^1])+v[3][1:];reject('altered_signature',lambda:check_receipt(enc(cbor2.CBORTag(18,v)),leaves[i],bk,15,i,root(leaves)))
x=cbor2.loads(raw);v=list(x.value);proof=cbor2.loads(v[1][396][-1][0]);proof[2][0]=bytes(32);v[1]={396:{-1:[enc(proof)]}}
reject('altered_proof',lambda:check_receipt(enc(cbor2.CBORTag(18,v)),leaves[i],bk,15,i,root(leaves)))
res={**r,'real_artifact_hash_statements':14,'local_policy_statement':1,'negative_controls_rejected':controls,'median_statement_bytes':statistics.median(e['statement_bytes'] for e in entries),'median_receipt_bytes':statistics.median(e['receipt_bytes'] for e in entries),'external_registration':'NOT_PERFORMED','production_authority':False}
(out/'result.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps(res,indent=2))
