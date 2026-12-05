#!/usr/bin/env python3
"""Read-only public root + signed capsule + correction attestation replay.
No signer keys, no writes to publisher, no legal conclusions. Sidecar proof
status is not independently verified by this tool.
"""
import json, hashlib, urllib.request, base64, sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
from datetime import datetime, timezone

UA={"User-Agent":"CSOAI-external-continuity-verifier/0.1"}
def get(url):
 req=urllib.request.Request(url,headers=UA)
 with urllib.request.urlopen(req,timeout=20) as r:
  return r.read()
def J(data): return json.dumps(data,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode('utf8')
def H(data): return hashlib.sha256(data).hexdigest()
def decode(s):return base64.urlsafe_b64decode(s+'='*((-len(s))%4))
def verify(pk,bytes_,signature):
 try:
  pk.verify(bytes.fromhex(signature),bytes_)
  return True
 except (InvalidSignature,ValueError):
  return False
data={}
sources={
"root":"https://councilof.ai/root.json",
"witness":"https://councilof.ai/interop/root-witness-latest.json",
"did":"https://councilof.ai/.well-known/did.json",
"corrections":"https://councilof.ai/api/corrections",
"batch_record":"https://councilof.ai/measurement-capsules/v0.2/a2a_card/record.json",
"batch_signed":"https://councilof.ai/measurement-capsules/v0.2/a2a_card/record.signed.json",
}
raw={k:get(u) for k,u in sources.items()}
for k,v in raw.items():data[k]=json.loads(v)
did=data['did'];root=data["root"];w=data["witness"];corr=data["corrections"];batch=data["batch_record"];sign=data["batch_signed"]
key=next(x for x in did['verificationMethod'] if x['id']=='did:web:csoai.org#board-attestation-1')
pk=Ed25519PublicKey.from_public_bytes(decode(key['publicKeyJwk']['x']))
pre={k:root[k] for k in ('kind','schema','as_of','merkle_root','card_count','did_intended')}
root_verified=verify(pk,J(pre),root['sig_ed25519'])
# Node rule from root, no RFC6962 domain separation or carry operation
def cards_root(leaves):
 nodes=[bytes.fromhex(x) for x in leaves]
 while len(nodes)>1:
  if len(nodes)%2: nodes.append(nodes[-1])
  nodes=[hashlib.sha256(nodes[i]+nodes[i+1]).digest() for i in range(0,len(nodes),2)]
 return nodes[0].hex()
root_recomputed=cards_root(root["card_sha256"])
assert root_recomputed==root['merkle_root'], "root tree mismatch"
assert len(root['card_sha256'])==root['card_count']==452
assert root_verified, "root Ed25519 failed"
assert w["artifact"]["sha256"]==H(raw['root']),"witness references wrong root bytes"
assert w["artifact"]["merkle_root"]==root["merkle_root"]
assert w["artifact"]["card_count"]==root["card_count"]
# Corrections signed attestation of content (not whole JSON wrappers)
sig=corr["signature"];att=sig['attestation']
excludes=["signature","signature_state","signature_check","correction_latency","note","fix_requires"]
ledgerbody={k:v for k,v in corr.items() if k not in excludes}
bodybytes=json.dumps(ledgerbody,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode('utf8')
contentid=H(bodybytes)
assert contentid==att['content_id']==sig['id']
assert att['entries']==len(corr['corrections'])==97
assert verify(pk,J(att),sig['signature'])
# Signed 33-capsule batch payload signature; source record hash as exact served bytes
sg=sign['signature']
assert sg['did']=='did:web:csoai.org#board-attestation-1'
assert H(raw["batch_record"])==sign['payload']['artifact']['sha256']
assert sign['payload']['n_capsules']==batch['n_capsules']==33
assert sign['payload']['merkle_root']==batch['merkle_root']
assert sg['payload_sha256']==H(J(sign['payload']))
assert verify(pk,J(sign['payload']),sg['sig_ed25519'])
# explicit mutations cause refusals
mut1=dict(pre);mut1['card_count']=453
mut2=dict(att);mut2['entries']=98
mut3=dict(sign['payload']);mut3['merkle_root']='0'*64
assert not verify(pk,J(mut1),root['sig_ed25519'])
assert not verify(pk,J(mut2),sig['signature'])
assert not verify(pk,J(mut3),sg['sig_ed25519'])
cs=next(x for x in corr['corrections'] if x.get('id')=='C-2026-1120-03')
result={
"schema":"csoai.readonly-continuity-ceremony-replay/0.1",
"observed_at":datetime.now(timezone.utc).isoformat(),
"source_bytes_sha256":{k:H(v) for k,v in raw.items()},
"root":{"card_count":root['card_count'],"as_of":root['as_of'],"root":root['merkle_root'],
"independent_merkle_recomputation":True,"ed25519_verified_against_served_did_key":root_verified,
"witness_artifact_digest_matches":True,"witness_attestation_status_reported":str(w['witnesses'].get('ots',{}).get('status')),
"independent_ots_or_bitcoin_verification":False},
"corrections":{"n":len(corr['corrections']),"content_id":contentid,
"signature_valid_under_served_did":True,"target_correction_id":cs["id"],
"target_status":cs["status"],"target_detected_at":cs.get("detected_at"),
"target_published_at":cs.get("published_at"),
"target_subject":"claim-maintenance axis 182 vs 91 distinct claims",
"upstream_source_authenticity_independently_established":False},
"capsule_batch":{"count":33,"batch_merkle_root":batch["merkle_root"],
"signed_payload_sha256_verified":True,"ed25519_verified_against_served_did_key":True},
"negative_controls":{"altered_root_count_rejected":True,"altered_correction_count_rejected":True,"altered_capsule_batch_root_rejected":True},
"limits":["Root, corrections, and capsule batch are different signed subjects; they cannot be merged into one proof without explicit inclusion/relationship receipts.","The served DID document supplies keys but its off-host authenticity and continuity weren't independently established.","Witness sidecar status is reported, not an independently validated Bitcoin/SPV or Rekor inclusion proof.","Correction source facts are publisher statements; legal/financial/operational authority and effect not demonstrated."]}
open('/tmp/continuity-ceremony-replay.json','wb').write(J(result)+b'\n')
print(json.dumps(result,indent=2))
