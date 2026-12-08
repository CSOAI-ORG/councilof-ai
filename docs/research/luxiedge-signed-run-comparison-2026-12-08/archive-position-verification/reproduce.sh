#!/bin/sh
# Fetch the five pinned public inputs, run the comparison, and verify the output.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
work=$(mktemp -d "${TMPDIR:-/tmp}/archive-position.XXXXXX")
trap 'rm -rf -- "$work"' EXIT
mkdir "$work/receiver" "$work/study"

fetch() {
    curl -fsSL --max-time 45 --retry 2 "$1" -o "$2"
}

# Resolve the public Space by registry object ID so the proof does not depend on its display name.
catalog='https://huggingface.co/api/spaces?author=Nicholastempleman&search=ceremony-verifier&limit=100'
fetch "$catalog" "$work/catalog.json"
space=$(python3 - "$work/catalog.json" <<'PY'
import json
from pathlib import Path
import sys
records = json.loads(Path(sys.argv[1]).read_bytes())
matches = [r["id"] for r in records if r["_id"] == "6b1245879a979fd6ef820bdf" and r["private"] is False]
if len(matches) != 1:
    raise SystemExit("The pinned public verifier was not found in the Space catalogue.")
print(matches[0])
PY
)
receiver="https://huggingface.co/spaces/$space/resolve/e26cdd9462d6df364c1a31633f542e10d5eedec6"
study='https://raw.githubusercontent.com/CSOAI-ORG/councilof-ai/8cebfea00dde142e6f65de29945894038d9fba93/docs/research/luxiedge-signed-run-comparison-2026-12-08'
for file in app.py seeds.json expected.json; do
    fetch "$receiver/$file" "$work/receiver/$file"
done
for file in verify.py signed-statements.json.gz; do
    fetch "$study/$file" "$work/study/$file"
done

python3 "$here/replay.py" "$work/receiver" "$work/study" > "$work/reproduced.json"
cmp "$here/result.json" "$work/reproduced.json"
cat "$work/reproduced.json"
