#!/bin/sh
set -eu
base=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
cd "$work"
unzip -q "$base/responses.zip"
cp "$base/board-replay.mjs" .
folio=https://raw.githubusercontent.com/Shriniwas410/2026-Fall-MSAI-630-Project/551f7db408f5e78f0b9216f9a0b3dc36eb7efa93/server
curl -fsSL "$folio/sources.js" -o folio.mjs
curl -fsSL "$folio/http.js" -o http.js
curl -fsSL https://raw.githubusercontent.com/MVPuknowme/Aura-core/b8c474970df9b5436f5ece265c999d9d8d0ebbec/api/skygrid/gspc.mjs -o aura.mjs
echo '{"type":"module"}' > package.json
echo 'export function activeModel(){throw Error("unrelated finance path")}' > settings.js
node board-replay.mjs > observed.json
cmp observed.json "$base/board-result.json"
cmp rows.json "$base/rows.json"
echo "Matched both expected files. Replay directory $work"
