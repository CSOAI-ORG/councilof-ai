#!/usr/bin/env bash
set -euo pipefail
umask 077
R=/evac-bulk/gspc-continuous/recovery-20261206/detached-mcd1
cd "$R"
mkdir -m 700 registry-study
cd registry-study
cp ../oci_bridge.py ../independent.py .
ln -s ../replay hardening
ln -s ../inputs inputs
PYTHONDONTWRITEBYTECODE=1 python3 -B oci_bridge.py > layout.log
SUBJECT=$(python3 -c 'import json;print(json.load(open("oci-result.json"))["subject_manifest"]["digest"])')
PORT=18767
# An isolated, loopback-only registry, not an external or production service.
python3 - "$PORT" <<'PY'
import socket,sys,pathlib
port=int(sys.argv[1])
with socket.socket() as s:s.bind(('127.0.0.1',port))
pathlib.Path('storage').mkdir(mode=0o700)
PY
cat > registry.yml <<EOF
version: 0.1
log:
  level: warn
storage:
  filesystem:
    rootdirectory: $PWD/storage
http:
  addr: 127.0.0.1:$PORT
  host: http://127.0.0.1:$PORT
EOF
../tools/registry serve registry.yml > registry.log 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true' EXIT
for n in $(seq 1 10); do
 if curl -fsS --max-time 2 "http://127.0.0.1:$PORT/v2/" >/dev/null; then break; fi
 sleep 1
done
curl -fsS --max-time 5 "http://127.0.0.1:$PORT/v2/" > registry-health.json
repo="127.0.0.1:$PORT/csoai/mcd1-lab"
../tools/oras cp --recursive --from-oci-layout --to-plain-http "oci-layout@$SUBJECT" "$repo:historical" > push.log
../tools/oras discover --plain-http --format json --depth 1 "$repo@$SUBJECT" > discovered.json
curl -fsS --max-time 8 "http://127.0.0.1:$PORT/v2/csoai/mcd1-lab/referrers/$SUBJECT" > referrers.json
python3 - "$SUBJECT" <<'PY'
import json,sys,pathlib
subject=sys.argv[1];loc=json.load(open('oci-layout/index.json'))['manifests'];refs=json.load(open('referrers.json'))['manifests']
expected={x['digest'] for x in loc if x['digest']!=subject}
assert len(expected)==len(refs)==12 and {x['digest'] for x in refs}==expected
print('ACTUAL_REGISTRY_REFERRERS_12_MATCH')
PY
../tools/oras cp --recursive --from-plain-http --to-oci-layout "$repo@$SUBJECT" "returned-layout:historical" > pull.log
PYTHONDONTWRITEBYTECODE=1 python3 - "$SUBJECT" <<'PY'
import pathlib,hashlib,json,gzip,sys
from independent import checkpoint,envelope,body_check
p=pathlib.Path('.');a=p/'oci-layout/blobs/sha256';b=p/'returned-layout/blobs/sha256';sub=sys.argv[1].split(':')[1]
H=lambda raw:hashlib.sha256(raw).hexdigest()
allfiles=list(a.iterdir());assert len(allfiles)==64
for f in allfiles:
 x=f.read_bytes();y=(b/f.name).read_bytes();assert x==y and H(y)==f.name
refs=json.load(open('referrers.json'))['manifests'];cat=json.load(open('hardening/catalog.json'));by={x['id']:x for x in cat}
idx=checkpoint((p/'hardening/index.json').read_bytes(),(p/'hardening/index.signed.json').read_bytes())
n=0
for r in refs:
 raw=(b/r['digest'].split(':')[1]).read_bytes();m=json.loads(raw);assert m['subject']['digest']=='sha256:'+sub
 for v in m['layers']:
  blob=(b/v['digest'].split(':')[1]).read_bytes();assert H(blob)==v['digest'].split(':')[1] and len(blob)==v['size']
  if v.get('annotations',{}).get('org.opencontainers.image.title')=='capsules.jsonl.gz':
   for line in gzip.decompress(blob).splitlines():
    x=json.loads(line);cid=x['capsule_id'];entry=by[cid];meta=envelope((p/'hardening/envelopes'/(cid+'.mcd')).read_bytes(),idx,cid);body_check(line,meta);assert line==(p/'hardening/objects'/(entry['digest']+'.json')).read_bytes();n+=1
assert n==10629
result={'schema':'csoai.detached-registry-roundtrip/0.1','registry':'Distribution 3.1.3 loopback only','client':'ORAS 1.4.0','subject':'sha256:'+sub,'referrers_discovered':len(refs),'original_blobs_byte_identical':len(allfiles),'original_capsule_bodies_retrieved_and_verified':n,'scope':'REAL_LOCAL_REGISTRY_REFERRERS_AND_ORAS_ROUNDTRIP_NOT_EXTERNAL_REGISTRY_OR_PRODUCTION_ADMISSION','production_authority':False}
(p/'registry-result.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
PY
