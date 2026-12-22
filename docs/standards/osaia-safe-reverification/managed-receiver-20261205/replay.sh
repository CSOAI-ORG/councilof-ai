#!/bin/sh
set -eu
base=$(cd "$(dirname "$0")" && pwd)
mode=${1:-downstream}
case "$mode" in
  downstream|--offline) ;;
  *) echo "Usage: sh replay.sh [--offline]" >&2; exit 2 ;;
esac
if [ "$#" -gt 1 ]; then
  echo "Usage: sh replay.sh [--offline]" >&2
  exit 2
fi
snapshot_sha=e59e02bd26804f3b6d114ed5c05b56128de9f910f6b769d419b0aed34c52f8cf
sha256() {
  node -e 'console.log(require("node:crypto").createHash("sha256").update(require("node:fs").readFileSync(process.argv[1])).digest("hex"))' "$1"
}
actual_sha=$(sha256 "$base/responses.zip")
if [ "$actual_sha" != "$snapshot_sha" ]; then
  echo "Response archive SHA-256 mismatch" >&2
  exit 1
fi
work=$(mktemp -d)
echo "Replay directory $work"
cd "$work"
unzip -q "$base/responses.zip"
node "$base/projection-test.mjs" > projection-result.json

comparison=NOT_RUN
if [ "$mode" = downstream ]; then
  cp "$base/board-replay.mjs" .
  folio=https://raw.githubusercontent.com/Shriniwas410/2026-Fall-MSAI-630-Project/551f7db408f5e78f0b9216f9a0b3dc36eb7efa93/server
  aura=https://raw.githubusercontent.com/MVPuknowme/Aura-core/b8c474970df9b5436f5ece265c999d9d8d0ebbec/api/skygrid/gspc.mjs
  curl -fsSL --max-time 30 "$folio/sources.js" -o folio.mjs
  curl -fsSL --max-time 30 "$folio/http.js" -o http.js
  curl -fsSL --max-time 30 "$aura" -o aura.mjs
  if [ "$(sha256 folio.mjs)" != 0caa738c00f5eedd8b63e953354e8d90cb6c0660d25fbea46f304ea911f69af5 ] ||
     [ "$(sha256 http.js)" != e7261b8a1feeae050562b602d76e1189c81e3d0621ed4be4ec4f2373b90af9bd ] ||
     [ "$(sha256 aura.mjs)" != ed17d653a59a7617c8b874bf25cfb0110f7bf9927b649a19a4d18cdfffd7d673 ]; then
    echo "Pinned reader SHA-256 mismatch" >&2
    exit 1
  fi
  echo '{"type":"module"}' > package.json
  echo 'export function activeModel(){throw Error("unrelated finance path")}' > settings.js
  node board-replay.mjs > observed.json
  comparison=MATCHED
  if ! cmp -s observed.json "$base/board-result.json" || ! cmp -s rows.json "$base/rows.json"; then
    comparison=DIFFERENT
  fi
fi

node "$base/operator-return.mjs" "$actual_sha" "$comparison" > operator-return.draft.json
echo "Wrote unsigned draft $work/operator-return.draft.json"
if [ "$comparison" = DIFFERENT ]; then
  echo "Historical outputs differ. Inspect the saved files before returning the draft." >&2
  exit 1
fi
