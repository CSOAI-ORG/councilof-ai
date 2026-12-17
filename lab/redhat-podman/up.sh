#!/usr/bin/env bash
# One command: stage repo code, fetch the public model weights (pinned, sha256-checked), build on UBI 9, start.
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$(git rev-parse --show-toplevel)"
GGUF=smollm2-1.7b-instruct-q4_k_m.gguf
GGUF_URL="https://huggingface.co/HuggingFaceTB/SmolLM2-1.7B-Instruct-GGUF/resolve/2d4a76a30b4af41ecd395c35725ac11688d4cfe4/$GGUF"
GGUF_SHA=decd2598bc2c8ed08c19adc3c8fdd461ee19ed5708679d1c54ef54a5a30d4f33

command -v podman >/dev/null || { echo "podman is required"; exit 2; }
command -v podman-compose >/dev/null || { echo "podman-compose is required (pip install podman-compose)"; exit 2; }

# 1. Stage the existing repo code the images reuse (same commit, no rewrites).
rm -rf .vendor && mkdir -p .vendor/spaces .vendor/harness/gspc-top100 .vendor/packages
cp -r "$ROOT/spaces/gspc-auto-measure" .vendor/spaces/
cp "$ROOT/harness/gspc-top100/verify_card.py" .vendor/harness/gspc-top100/
cp -r "$ROOT/packages/gspc-card-verifier" .vendor/packages/
mkdir -p .vendor/scripts/adapters && cp "$ROOT/scripts/adapters/staged_leaves.py" .vendor/scripts/adapters/
mkdir -p .vendor/public && cp -r "$ROOT/public/verifier" "$ROOT/public/signed" .vendor/public/
git -C "$ROOT" rev-parse HEAD > .vendor/SOURCE_REVISION

# 2. Public open-weights model, pinned by revision and sha256. No token needed.
mkdir -p lab-data/models
if [ ! -f "lab-data/models/$GGUF" ]; then
  curl -fL --retry 3 -o "lab-data/models/$GGUF.part" "$GGUF_URL"
  mv "lab-data/models/$GGUF.part" "lab-data/models/$GGUF"
fi
echo "$GGUF_SHA  lab-data/models/$GGUF" | sha256sum -c -

# 3. Rootless data volume owned by the UBI default user (1001).
mkdir -p lab-data/results lab-data/cards lab-data/verdicts lab-data/received lab-data/keys lab-data/watch
podman unshare chown -R 1001:0 lab-data

# 4. Build and start everything.
podman-compose -f compose.yaml build
for img in model python conformance; do
  podman image exists "localhost/csoai-lab-$img:local" || { echo "BUILD FAILED: csoai-lab-$img"; exit 3; }
done
podman-compose -f compose.yaml up -d
podman-compose -f compose.yaml ps
