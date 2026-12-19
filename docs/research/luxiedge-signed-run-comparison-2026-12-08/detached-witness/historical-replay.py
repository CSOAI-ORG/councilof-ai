"""Read-only verification of two exact public index records; not a live signing/custody test."""
import hashlib,json,pathlib,copy,datetime
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
P=pathlib.Path('indexes')
KEY='9367cf59be9cb72bbc9796adf056201ec1c58adfeaa13f83b2c5b754d6c20170'
REV='b3baf128a6c98317ff1e905d3ac32339bff9cd02'
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
def merkle(leaves):
 if not leaves:return bytes.fromhex(sha(b''))
 if len(leaves)==1:return hashlib.sha256(b'\x00'+leaves[0]).digest()
 k=1<<((len(leaves)-1).bit_length()-1)
 return hashlib.sha256(b'\x01'+merkle(leaves[:k])+merkle(leaves[k:])).digest()
def require(b,msg):
 if not b:raise ValueError(msg)
def verify_index(raw,s):
 q=json.loads(raw);p=s['payload'];sig=s['signature']
 require(sig['did']=='did:web:csoai.org#board-attestation-1' and sig['alg']=='Ed25519','signer')
 b=canonical(p);require(sha(b)==sig['payload_sha256'],'preimage digest')
 Ed25519PublicKey.from_public_bytes(bytes.fromhex(KEY)).verify(bytes.fromhex(sig['sig_ed25519']),b)
 require(sha(raw)==p['artifact']['sha256'],'artifact digest')
 require(q['index_root']==p['index_root'],'declared root')
 require(len(q['batches'])==p['n_batches'],'batch count')
 require(sum(x['n_capsules'] for x in q['batches'])==q['n_capsules_total']==p['n_capsules_total'],'capsule count')
 require([[x['adapter'],x['n_capsules'],x['merkle_root'],x['record_sha256']] for x in q['batches']]==p['batches'],'batch list')
 root=merkle([bytes.fromhex(x['merkle_root']) for x in sorted(q['batches'],key=lambda b:b['merkle_root'])]).hex()
 require(root==q['root_over_batch_merkle_roots']==p['root_over_batch_merkle_roots'],'batch root')
 return q
def link(older,newer,oldraw):
 require(newer['prev_index_sha256']==sha(oldraw),'predecessor digest')
 require(newer['prev_index_root']==older['index_root'],'predecessor root')
 require(newer['prev_date']==older['date'] and newer['chain_seq']==older['chain_seq']+1,'predecessor sequence')
 require((datetime.date.fromisoformat(newer['date'])-datetime.date.fromisoformat(older['date'])).days-1==newer['gap_days'],'gap')
a,b=[(P/(d+'.json')).read_bytes() for d in ['2026-12-06','2026-12-07']]
sa,sb=[json.loads((P/(d+'.signed.json')).read_bytes()) for d in ['2026-12-06','2026-12-07']]
qa,qb=verify_index(a,sa),verify_index(b,sb);link(qa,qb,a)
negative={}
def reject(name,fn):
 try:fn()
 except (ValueError,InvalidSignature):negative[name]=True
 else:raise AssertionError(name)
reject('changed_old_bytes',lambda:verify_index(a+b' ',sa))
reject('wrong_predecessor',lambda:link(qa,qb,b))
alter=copy.deepcopy(sb);alter['payload']['n_capsules_total']+=1;alter['signature']['payload_sha256']=sha(canonical(alter['payload']))
reject('changed_payload_rehashed',lambda:verify_index(b,alter))
reject('reverse_order',lambda:link(qb,qa,b))
out={'source_revision':REV,'key_hex':KEY,'date_pair':[qa['date'],qb['date']],'sequences':[qa['chain_seq'],qb['chain_seq']],'raw_sha256':[sha(a),sha(b)],'signed_record_sha256':[sha((P/(d+'.signed.json')).read_bytes()) for d in ['2026-12-06','2026-12-07']],'valid_signatures':2,'backward_link_verified':True,'batch_roots_recomputed':2,'identical_all_capsule_root':qa['index_root']==qb['index_root'],'batch_count':len(qb['batches']),'historical_capsule_count':qb['n_capsules_total'],'freshness_states':qb['freshness']['adapters'],'negative_controls':negative,'scope':'Two adjacent historical index artifacts, signatures against documented pinned key, batch-root and predecessor checks. Not leaf-level verification, current key status, OTS block verification, new measurement, independent custody or authority.'}
pathlib.Path('historical-result.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');print(json.dumps(out,indent=2))
