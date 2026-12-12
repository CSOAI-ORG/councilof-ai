#!/usr/bin/env python3
"""Reduce repeated legacy page inserts while preserving repository-specific content.

Rendering only. Publication uses reviewed parent commits and the existing guarded
publisher. No data files, licences, repository visibility or signed bytes change.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

BLOCKS = (
    ("csoai-capability-densify-2026-09-14-tui7", "/csoai-capability-densify-2026-09-14-tui7"),
    ("csoai-archive-by-axis:start 2026-10-06", "csoai-archive-by-axis:end 2026-10-06"),
    ("csoai-smithery-connect-honest-2026-10-05", "/csoai-smithery-connect-honest-2026-10-05"),
    ("csoai-wave-e-openapi-2026-09-07", "/csoai-wave-e-openapi-2026-09-07"),
)
MARKER = "<!-- council-product-guide:v1 -->"

# Reviewed README-only repairs. Neither repository distributes weights. The
# pinned public input and exact output prevent this exception becoming a broad
# rewrite of unrelated model cards or newly published training artifacts.
MODEL_RECORD_FILES = frozenset({".gitattributes", "README.md"})
MODEL_RECORD_REPAIRS = {
    "csoai/council-safe": {
        "parent": "1edbca00b7dc4dd5e8341b259e1e0fb7d3d605a8",
        "before_sha256": "dbd2c4ba8c2ba5a91d1563bd08dd0c1b82f639047586ad332d32a4ae2951c9f7",
        "after_sha256": "1cb67fc5405d59c71092cdfe60d22cf75df919e6d82c86ed164be137d174b768",
    },
    "csoai/clan-csoai-plain": {
        "parent": "82ed7db574ac22d0c39b0e7499831dee07fc6eae",
        "before_sha256": "4bbf6257b3c62a8b4843dd7125956947c76830980c6ac482589b37266ef7b199",
        "after_sha256": "12c54fb0d40c8cf49768b7b5ee813764c2f640d91b1d229e5041eec8ff8bf0be",
    },
}


def render_model_record(row: dict) -> str:
    repair = MODEL_RECORD_REPAIRS[row["id"]]
    current = row["readme"]
    if (row["kind"] != "model" or row.get("private") is not False
            or set(row.get("files", [])) != MODEL_RECORD_FILES
            or not re.fullmatch(r"[0-9a-f]{40}", row["sha"])):
        raise ValueError("reviewed public model-record inventory required")
    digest = hashlib.sha256(current.encode()).hexdigest()
    if digest == repair["after_sha256"]:
        return current
    if row["sha"] != repair["parent"] or digest != repair["before_sha256"]:
        raise ValueError("model record changed since review; review a new pinned source")
    fm = re.match(r"\A---\n.*?\n---(?:\n|$)", current, re.S)
    if not fm:
        raise ValueError("reviewed metadata missing")
    prefix, body = fm.group(0), current[fm.end():]
    prefix, count = re.subn(r"(?m)^pipeline_tag: text-generation\n", "", prefix)
    if count != 1:
        raise ValueError("unexpected task metadata")
    title = row["id"].split("/")[1] + " — measurement record"
    prefix, count = re.subn(r"(?m)^pretty_name: [^\n]+", lambda _: "pretty_name: " + json.dumps(title, ensure_ascii=False), prefix)
    if count != 1:
        raise ValueError("unexpected display-name metadata")
    heading = re.search(r"(?m)^# [^\n]+\n", body)
    retained = body.index("> **No weights are published in this repository.**")
    if not heading or retained < heading.end():
        raise ValueError("reviewed introduction missing")
    intro = (
        f"# {title}\n\n"
        f"This is a measurement record for the historical subject `{row['id'].split('/')[1]}`.\n"
        "It links to retained GSPC results, not downloadable model weights or a runnable inference model.\n"
        "This repository does not establish a training run or fine-tuning. Read the dated records and the current board separately; weak results remain in the table below.\n\n"
    )
    result = prefix + body[:heading.start()] + intro + body[retained:]
    if hashlib.sha256(result.encode()).hexdigest() != repair["after_sha256"]:
        raise ValueError("rendered model-record bytes differ from review")
    return result


def remove_block(text: str, start: str, end: str, replacement=None) -> tuple[str, int]:
    a, b = f"<!-- {start} -->", f"<!-- {end} -->"
    if text.count(a) != text.count(b):
        raise ValueError(f"unbalanced legacy markers: {start}")
    pattern = re.escape(a) + r"(.*?)" + re.escape(b)
    return re.subn(pattern, replacement or "", text, flags=re.S)


def keep_inventory_and_citation(match) -> str:
    """The old shared insert also carried a useful per-repository inventory."""
    block = match.group(1)
    start = block.find("## What is in this repository")
    if start < 0:
        start = block.find("## Citation")
    if start < 0:
        return ""
    retained = block[start:]
    # Drop only the shared, dated footer after the retained inventory/citation.
    retained = re.split(r"\n---\n\n\*\*Measurement, not certification\.\*\*", retained, maxsplit=1)[0]
    return retained.strip() + "\n\n"


def clean_body(text: str) -> tuple[str, int]:
    count = 0
    text, n = remove_block(text, "csoai-hubcard-v2", "/csoai-hubcard-v2", keep_inventory_and_citation)
    count += n
    for start, end in BLOCKS:
        text, n = remove_block(text, start, end)
        count += n
    return re.sub(r"\n{4,}", "\n\n\n", text).rstrip() + "\n", count


def first_artifact(files: list[str]) -> str | None:
    ordinary = [f for f in files if Path(f).name not in ('manifest.json', 'manifest.jsonl')]
    for suffix in (".parquet", ".csv", ".jsonl", ".json", ".safetensors", ".gguf"):
        choices = [f for f in ordinary if f.endswith(suffix) and not f.startswith(("history/", "archive/", "."))]
        if choices:
            return sorted(choices, key=lambda f: (f.count("/"), f in ("manifest.jsonl", "manifest.json"), len(f), f))[0]
    return next((f for f in files if f in ('manifest.jsonl', 'manifest.json')), None)
    return None


def render_hf(row: dict) -> tuple[str, int]:
    current = row["readme"]
    if row.get("private") is not False:
        raise ValueError("only verified public repositories may enter this renderer")
    if row.get("id") in MODEL_RECORD_REPAIRS:
        return render_model_record(row), 0
    if MARKER in current:
        return current, 0
    # YAML is retained byte for byte. No broad brand/identifier replacement.
    fm = re.match(r"\A---\n.*?\n---(?:\n|$)", current, re.S)
    prefix = fm.group(0) if fm else ""
    body, count = clean_body(current[len(prefix):])
    if not count:
        return current, 0
    kind, repo, revision = row["kind"], row["id"], row["sha"]
    if kind not in ("dataset", "model", "space") or not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("a supported repository type and immutable revision are required")
    base = "https://huggingface.co/" + {"dataset": "datasets/", "space": "spaces/", "model": ""}[kind] + repo
    guide = [MARKER, "## Reuse and provenance", ""]
    artifact = first_artifact(row.get("files", []))
    if kind == "model" and not any(f.endswith((".safetensors", ".gguf", ".bin")) for f in row.get("files", [])):
        guide += ["This repository contains a model record and supporting material; it does not distribute model weights.", ""]
    if kind == "dataset" and artifact:
        guide += ["Download one published file at the recorded revision:", "", "```python", "from huggingface_hub import hf_hub_download", "path = hf_hub_download(", f"    repo_id={repo!r}, repo_type='dataset',", f"    filename={artifact!r},", f"    revision={revision!r},", ")", "print(path)", "```", ""]
    guide += [
        "Use the file's observation date, scope and licence when reusing it. Repository updates and downloads are not new measurements.", "",
        "- [Current GSPC board](https://councilof.ai/api/gspc) and [methodology](https://councilof.ai/methodology/).",
        "- [Verify supported signed records](https://councilof.ai/gspc-verify/) and [read corrections](https://councilof.ai/claim-maintenance).",
        f"- [Earlier page notes and dated integration announcements]({base}/blob/{revision}/README.md).",
        "", "Measurement is not certification. A repository, signed record or passing software test does not by itself establish current board admission, product acceptance or benchmark leadership.",
        "<!-- /council-product-guide:v1 -->", "",
    ]
    return prefix + body.rstrip() + "\n\n" + "\n".join(guide), count


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--audit", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--model-records-only", action="store_true",
                    help="require the two reviewed model-record repairs, with no skipped entries")
    args = ap.parse_args()
    rows = {(r["kind"], r["id"]): r for r in (json.loads(l) for l in args.audit.read_text().splitlines())}
    if args.model_records_only and set(rows) != {("model", repo) for repo in MODEL_RECORD_REPAIRS}:
        raise ValueError("exactly the two reviewed model-record inputs are required")
    args.out.mkdir(parents=True, exist_ok=True)
    entries = []
    for key, row in sorted(rows.items()):
        if row.get("error"):
            entries.append({"kind": key[0], "id": key[1], "status": "READ_FAILED"}); continue
        try:
            body, blocks = render_hf(row)
        except ValueError as exc:
            entries.append({"kind": key[0], "id": key[1], "status": "REVIEW_REQUIRED", "reason": str(exc)}); continue
        changed = body != row["readme"]
        if changed:
            file = args.out / (row["kind"] + "--" + row["id"].replace("/", "--") + ".md")
            file.write_text(body)
        entries.append({"kind": row["kind"], "id": row["id"], "parent": row["sha"],
                        "status": "PREVIEW" if changed else "UNCHANGED", "blocks_removed": blocks,
                        "before_bytes": len(row["readme"].encode()), "after_bytes": len(body.encode()),
                        "before_sha256": hashlib.sha256(row["readme"].encode()).hexdigest(),
                        "after_sha256": hashlib.sha256(body.encode()).hexdigest()})
        if row["id"] in MODEL_RECORD_REPAIRS:
            entries[-1].update(record_role=True, expected_files=sorted(MODEL_RECORD_FILES))
    if args.model_records_only and any(e["status"] != "PREVIEW" for e in entries):
        raise ValueError("all reviewed model-record previews must be complete")
    (args.out / "manifest.json").write_text(json.dumps(entries, indent=2) + "\n")
    print(json.dumps({"audited": len(entries), "changed": sum(x["status"] == "PREVIEW" for x in entries),
                      "review_required": [x for x in entries if x["status"] in ("REVIEW_REQUIRED", "READ_FAILED")]}))


if __name__ == "__main__":
    main()
