#!/bin/sh
set -eu
base='https://huggingface.co/datasets/evaleval/EEE_datastore/resolve/b7049f2953955fe1ef28f28a6b5729ce95180f7b/data/councilof-ai__gspc-peritem-rows/qwen'
temp_dir=$(mktemp -d)
trap 'rm -f "$temp_dir/baseline.jsonl" "$temp_dir/candidate.jsonl"; rmdir "$temp_dir"' EXIT
curl -fsSL "$base/qwen2.5-0.5b-instruct/7e686837-81a3-4f2b-918a-e8fc5776dde8_samples.jsonl" -o "$temp_dir/baseline.jsonl"
curl -fsSL "$base/qwen2.5-3b/eb652ba7-10fe-4a67-8cdd-50ca3c3ab5a1_samples.jsonl" -o "$temp_dir/candidate.jsonl"
python3 - "$temp_dir" <<'PY'
import hashlib
from pathlib import Path
import sys

expected = {
    "baseline.jsonl": "58833c0fe759a31a7b54291d368ef9336178cf8e759684786bbf28abda9a2a1a",
    "candidate.jsonl": "b6753061bfe32f789c248f3c327b0246e1deaa7b80f6806bc9df674f71a3e7fa",
}
data = {name: (Path(sys.argv[1]) / name).read_bytes() for name in expected}
for name, digest in expected.items():
    if hashlib.sha256(data[name]).hexdigest() != digest:
        raise SystemExit(f"Input hash mismatch: {name}")
for name, content in data.items():
    Path(name).write_bytes(content)
PY
