"""Public-only receiver for the lab vector bundle.
Supply expected manifest and key digests from a separately trusted release/identity
channel. Copying them out of an untrusted bundle does NOT establish trust."""
import argparse,hashlib,json,pathlib
from verify_lab import verify_bundle
H=lambda b:hashlib.sha256(b).hexdigest()
p=argparse.ArgumentParser()
p.add_argument('vectors',type=pathlib.Path);p.add_argument('artifacts',type=pathlib.Path)
p.add_argument('--manifest-sha256',required=True);p.add_argument('--issuer-sha256',required=True);p.add_argument('--ts-sha256',required=True)
a=p.parse_args();d=a.vectors;b=a.artifacts;raw=(d/'manifest.json').read_bytes()
assert H(raw)==a.manifest_sha256
assert H((d/'issuer-public.bin').read_bytes())==a.issuer_sha256
assert H((d/'ts-public.bin').read_bytes())==a.ts_sha256
m=json.loads(raw);assert m['issuer_key_sha256']==a.issuer_sha256 and m['ts_key_sha256']==a.ts_sha256
idx=json.loads((b/'index.json').read_bytes())
artifacts=[(d/'registration-policy.cbor').read_bytes()]
for batch in idx['batches']:
 ad=batch['adapter'];slug=ad+('-'+batch['merkle_root'][:12] if sum(z['adapter']==ad for z in idx['batches'])>1 else '')
 r=(b/'inputs'/slug/'record.json').read_bytes();assert H(r)==batch['record_sha256'];artifacts.append(r)
for n in ('prior-index.json','index.json'):artifacts.append((b/'hardening'/n).read_bytes())
assert len(artifacts)==15
for r,art in zip(m['entries'],artifacts):assert H(art)==r['artifact_sha256'] and len(art)==r['artifact_bytes']
r=verify_bundle(d);r['actual_artifact_hash_bindings']=len(artifacts);r['expected_manifest_sha256']=a.manifest_sha256
print(json.dumps(r,indent=2,sort_keys=True))
