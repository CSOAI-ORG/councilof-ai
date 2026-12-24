#!/usr/bin/env bash
# Run both repository gates over exactly the bytes this batch would publish.
#   1. scripts/privacy/publication_gate.py --require-ids over hf/bundle and kaggle/
#      (needs THIRD_PARTY_GUARD_IDS; without it the gate reports UNCHECKABLE and exits non-zero,
#       so set GATE_NO_IDS=1 for a local pre-check without the private list)
#   2. scripts/brand-gate.mjs over a text mirror: the brand gate reads .html/.txt/.svg/.json,
#      so every published README.md / description.md is copied as .txt before the scan.
# Usage (repo root): bash ops/hub-fixes/gate_bundle.sh [mirror-dir]
set -euo pipefail
HF=ops/hub-fixes/hf/bundle
KG=ops/hub-fixes/kaggle
MIRROR="${1:-$(mktemp -d)}"
IDS="--require-ids"
if [ "${GATE_NO_IDS:-0}" = "1" ]; then IDS=""; fi
python3 scripts/privacy/publication_gate.py $IDS --label hub-card-batch "$HF" "$KG"
rm -rf "$MIRROR" && mkdir -p "$MIRROR"
find "$HF" "$KG" -type f \( -name README.md -o -name description.md -o -name dataset-metadata.json \) | while read -r f; do
  d="$MIRROR/$(dirname "$f")"; mkdir -p "$d"
  case "$f" in
    *.json) cp "$f" "$d/" ;;
    *) cp "$f" "$d/$(basename "$f").txt" ;;
  esac
done
node scripts/brand-gate.mjs "$MIRROR"
