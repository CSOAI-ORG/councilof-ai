#!/bin/sh
# Offline replay and retrieval of already public evidence. No production credentials, keys, or payment.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
work=$(mktemp -d "${TMPDIR:-/tmp}/csoai-diamond.XXXXXX")
trap 'rm -rf -- "$work"' EXIT
cd "$work"
base=https://raw.githubusercontent.com/CSOAI-ORG/councilof-ai/fbb6ef1615679c9afbc7964c130e8f7c6509c86b/docs/research/luxiedge-signed-run-comparison-2026-12-08/archive-position-verification
for f in result.json replay.py reproduce.sh; do curl -fsSL --max-time 45 "$base/$f" -o "$f"; done
printf '%s  %s\n' 898e9d42eb21942d4994eb6be20fa02359dae040d1d13390b016a2db341333a2 result.json | shasum -a 256 -c -
sh reproduce.sh > reproduced.json
cmp result.json reproduced.json
mkdir indexes
base=https://huggingface.co/datasets/csoai/evidence-index/resolve/b3baf128a6c98317ff1e905d3ac32339bff9cd02/measurement-index
for d in 2026-12-06 2026-12-07; do for s in json signed.json; do curl -fsSL --max-time 45 "$base/$d/measurement-index-v0.2-$d.$s" -o "indexes/$d.$s"; done; done
python3 "$here/historical-replay.py"
cmp historical-result.json "$here/historical-result.json"
# Fixed public policy pin is for this one research run only, not a production trust anchor.
node "$here/verify-witness.mjs" result.json "$here/manifest.json" "$here/detached.json" "$here/test-policy.json" ec84f60c4ff6fc83f9e5f2addc3a3b1a97ee25be71d0a8c15755eb03b00b175c
echo 'Historical and retained detached witness replay completed.'
