#!/bin/sh
# Exact historical replay, not a live refresh or signing operation.
set -eu
unset PYTHONOPTIMIZE
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
work=$(mktemp -d "${TMPDIR:-/tmp}/csoai-precision.XXXXXX")
trap 'rm -rf -- "$work"' EXIT
cd "$work"
cp "$here/precision.py" "$here/verify-precision.mjs" "$here/continuity.py" .
cp "$here/current-corrections.json" "$here/live-legacy-corrections.json" .
cp "$here/../historical-replay.py" historical-verifier.py
printf '%s  %s\n' 98e0102b61d7fe9424cd72967021e627b5ddf75952b2395010d9e326f56ccbc1 historical-verifier.py | shasum -a 256 -c -
base=https://raw.githubusercontent.com/CSOAI-ORG/councilof-ai/fbb6ef1615679c9afbc7964c130e8f7c6509c86b/public/interop
curl -fsSL --max-time 30 "$base/wrapped-asset-parity-2026-09-14.json" -o wrapped.json
curl -fsSL --max-time 30 "$base/corrections-feed.json" -o corrections.json
curl -fsSL --max-time 30 https://raw.githubusercontent.com/CSOAI-ORG/councilof-ai/dc6f6e317f8037f2d450b3e976168d765bb8bae7/public/interop/corrections-feed.json -o master-corrections.json
mkdir indexes
base=https://huggingface.co/datasets/csoai/evidence-index/resolve/908d9c6ae2630d8cbc4bbcc687beb56e9d78e19a/measurement-index
for d in 2026-12-05 2026-12-06 2026-12-07 2026-12-08; do
 for s in json signed.json; do curl -fsSL --max-time 30 "$base/$d/measurement-index-v0.2-$d.$s" -o "indexes/$d.$s"; done
done
python3 precision.py
node verify-precision.mjs
python3 continuity.py
for f in precision-result.json node-result.json statements.jsonl continuity-result.json correction-candidate.json; do cmp "$f" "$here/$f"; done
echo 'Exact historical replay matched all five retained outputs.'
