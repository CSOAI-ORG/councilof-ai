#!/usr/bin/env bash
# Run the lab from the Kubernetes YAML with podman kube play (local images from up.sh / compose build).
# Usage: bash kube/play-local.sh [sequences...]   then the in-pod e2e runs and its log is saved.
set -euo pipefail
cd "$(dirname "$0")/.."
for img in model python; do
  podman image exists "localhost/csoai-lab-$img:local" || { echo "missing image csoai-lab-$img; run: bash up.sh (or podman-compose build)"; exit 3; }
done
podman-compose -f compose.yaml down >/dev/null 2>&1 || true   # compose and kube play share 127.0.0.1 ports
podman kube play --replace kube/csoai-lab.yaml
podman pod ps --filter name=csoai-lab-pod
mkdir -p e2e-logs
LOG="e2e-logs/kube-play-$(date -u +%Y%m%dT%H%M%SZ).log"
{
  echo "$(date -u +%FT%TZ) | podman kube play kube/csoai-lab.yaml"
  podman ps --filter pod=csoai-lab-pod --format '{{.Names}}  {{.Image}}  {{.Status}}'
  podman exec csoai-lab-pod-engine python e2e_inpod.py "$@"
} 2>&1 | tee "$LOG"
echo "log: $LOG"
