#!/usr/bin/env python3
"""Re-render the Kaggle metadata batch from the live pages and the current generator.

READ-ONLY. Reads kaggle.com anonymously with curl (3 s spacing); never writes to Kaggle.

For every dataset in kaggle/kaggle_fix_manifest.csv:
  * not public any more (HTTP 403/404 on the metadata endpoint) -> dropped, folder removed;
  * held (needs_owner_ruling contains *_hold, wave hold-brand, an internal name in the slug, or
    content_holds() on the rendered text) -> folder removed;
  * otherwise kaggle/<slug>/dataset-metadata.json is rebuilt:
      description  = scripts/hf/kaggle_product_cards.py render() of the LIVE description,
                     the build_card_batch.py supplement scrub, and a dated board line copied
                     from GET https://councilof.ai/api/gspc
      title, licences, update frequency, collaborators = live values (no owner ruling needed)
      subtitle, keywords, sources = live values; the committed proposal only fills a field
                     that is empty on the live page
      resources    = committed file descriptions, only for files that exist live and only where
                     the description has no TODO(owner) placeholder
    and kaggle/<slug>/live-metadata-at-prep.json is the live page it was built from
    (push_kaggle.py refuses to publish if the live page has changed since).
Licence and update-frequency proposals are NOT applied; they stay listed in deferred_rulings.
Waves: at most 25 datasets each, by Kaggle downloads.

    python3 build_kaggle_batch.py [--live-cache live.json]     # run build_card_batch.py first
"""
from __future__ import annotations
import argparse, csv, json, re, shutil, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "hf"))
sys.path.insert(0, str(HERE))
import kaggle_product_cards  # noqa: E402
from build_card_batch import board, board_section, supplement_scrub, content_holds, CODENAMES, WAVE_SIZE  # noqa: E402

LIC = {"Attribution 4.0 International (CC BY 4.0)": "CC-BY-4.0"}
OLD_BOARD = re.compile(r"\n*## Live board\n\nBoard state read [^\n]*\n?")


def curl(url: str) -> tuple[int, str]:
    p = subprocess.run(["curl", "-s", "-w", "\n%{http_code}", url], capture_output=True, text=True, timeout=90)
    body, _, code = p.stdout.rpartition("\n")
    return int(code or 0), body


def fetch(ref: str) -> dict:
    rec = {"ref": ref}
    code, body = curl(f"https://www.kaggle.com/api/v1/datasets/metadata/{ref}")
    rec["meta_http"] = code
    try:
        rec["metadata"] = json.loads(body).get("info")
    except Exception:
        rec["metadata"] = None
    time.sleep(3)
    if code == 200 and rec["metadata"]:
        files, tok, ok = [], None, True
        for _ in range(20):
            c2, b2 = curl(f"https://www.kaggle.com/api/v1/datasets/list/{ref}" + (f"?pageToken={tok}" if tok else ""))
            time.sleep(3)
            if c2 != 200:
                ok = False
                break
            j = json.loads(b2)
            files += j.get("datasetFiles") or []
            tok = j.get("nextPageToken")
            if not tok:
                break
        rec["files"] = [{"name": f.get("name"), "totalBytes": f.get("totalBytes")} for f in files]
        rec["files_complete"] = ok and not tok
    return rec


def render_description(rec: dict, b: dict) -> str:
    meta = dict(rec["metadata"])
    if isinstance(meta.get("isPrivate"), str):
        meta["isPrivate"] = meta["isPrivate"].lower() == "true"
    row = {"ref": rec["ref"], "metadata": meta, "files": rec["files"], "files_complete": rec["files_complete"]}
    text = supplement_scrub(kaggle_product_cards.render(row))
    text = OLD_BOARD.sub("\n", text).rstrip("\n") + "\n\n" + board_section(b)
    if len(text) > 20000:
        raise ValueError("description exceeds 20,000 characters with the board line")
    return text


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", default=str(HERE / "kaggle" / "kaggle_fix_manifest.csv"))
    ap.add_argument("--bundle", default=str(HERE / "kaggle"))
    ap.add_argument("--live-cache", help="JSON {ref: record} from an earlier anonymous read (else fetch now)")
    a = ap.parse_args()
    b = board()
    bt = (HERE / "board_at_build.txt").read_text().splitlines()[:2] if (HERE / "board_at_build.txt").exists() else None
    if bt != [b["public_count"], b["separation_public_count"]]:
        sys.exit("board changed since build_card_batch.py ran (or it has not run); run it first")
    b["read_at"] = (HERE / "board_at_build.txt").read_text().splitlines()[2]
    cache = json.loads(Path(a.live_cache).read_text()) if a.live_cache else {}
    rows = list(csv.DictReader(open(a.manifest, newline="", encoding="utf-8")))
    fields = list(rows[0].keys())
    for extra in ("wave", "status", "reach_downloads", "deferred_rulings", "changes"):
        if extra not in fields:
            fields.append(extra)
    bundle = Path(a.bundle)
    for row in rows:
        ref = row["ref"]
        slug = ref.split("/")[1]
        folder = bundle / slug
        pend = [x for x in (row.get("needs_owner_ruling") or "").split(";") if x]
        deferred = sorted({x for x in pend if x in ("licence", "update_frequency")}
                          | {x for x in (row.get("deferred_rulings") or "").split(";") if x})
        pend = [x for x in pend if x not in deferred]
        row.update(deferred_rulings=";".join(deferred), needs_owner_ruling=";".join(pend))
        old = json.loads((folder / "dataset-metadata.json").read_text()) if (folder / "dataset-metadata.json").exists() else None
        if row.get("wave") in ("hold-brand", "hold-codename") and row.get("status") == "held":
            # sticky holds: brand gate (gate_bundle.sh) or internal names found in the text, the
            # 20 Nov file descriptions or the data; an owner clears the wave by hand after fixing
            shutil.rmtree(folder, ignore_errors=True)
            continue
        held = [x for x in pend if x.endswith("_hold")] + (["codename_hold"] if CODENAMES.search(slug) else [])
        rec = cache.get(ref) or fetch(ref)
        if rec.get("meta_http") != 200 or not rec.get("metadata"):
            row.update(status=f"dropped-not-public-{rec.get('meta_http')}", wave="none", changes="")
            shutil.rmtree(folder, ignore_errors=True)
            continue
        info = rec["metadata"]
        row["reach_downloads"] = str(info.get("totalDownloads", ""))
        if held:
            row.update(status="held", wave="hold-" + held[0].replace("_hold", ""), changes="")
            shutil.rmtree(folder, ignore_errors=True)
            continue
        try:
            desc = render_description(rec, b)
        except (ValueError, KeyError) as exc:
            row.update(status="review-required", wave="hold-review", changes=str(exc)[:200])
            shutil.rmtree(folder, ignore_errors=True)
            continue
        live_files = {f["name"] for f in rec["files"]}
        resources = [r for r in (old or {}).get("resources", [])
                     if r.get("path") in live_files and "TODO" not in json.dumps(r)]
        sources = info.get("userSpecifiedSources") or (old or {}).get("userSpecifiedSources", "")
        holds = content_holds(desc + "\n" + sources + "\n" + json.dumps(resources, ensure_ascii=False), (b["public_count"], b["separation_public_count"]))
        if holds:
            row.update(status="held", wave=holds[0], changes="content: " + ", ".join(holds))
            shutil.rmtree(folder, ignore_errors=True)
            continue
        new = {
            "title": info["title"],
            "id": ref,
            "id_no": int(info["datasetId"]),
            "subtitle": info.get("subtitle") or (old or {}).get("subtitle", ""),
            "description": desc,
            "isPrivate": False,
            "licenses": [{"name": LIC.get(l["name"], l["name"])} for l in info.get("licenses", [])],
            "keywords": info.get("keywords") or (old or {}).get("keywords", []),
            "collaborators": info.get("collaborators") or [],
            "expectedUpdateFrequency": info.get("expectedUpdateFrequency") or "not specified",
            "userSpecifiedSources": sources,
            "resources": resources,
        }
        changes = []
        if new["description"] != info.get("description"):
            changes.append("description re-rendered (kaggle_product_cards) + dated live-board line")
        if new["subtitle"] != (info.get("subtitle") or ""):
            changes.append("subtitle filled")
        if new["keywords"] != (info.get("keywords") or []):
            changes.append(f"keywords filled ({len(new['keywords'])})")
        if new["userSpecifiedSources"] != (info.get("userSpecifiedSources") or ""):
            changes.append("sources filled")
        if new["resources"]:
            changes.append(f"file descriptions ({len(new['resources'])})")
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "dataset-metadata.json").write_text(json.dumps(new, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        (folder / "live-metadata-at-prep.json").write_text(json.dumps(info, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        (folder / "description.md").write_text(desc, encoding="utf-8")
        row.update(status="changed" if changes else "unchanged", changes="; ".join(changes), wave="candidate" if changes else "none")
    elig = [r for r in rows if r.get("wave") == "candidate"]
    elig.sort(key=lambda r: (-int(r["reach_downloads"] or 0), r["ref"]))
    for i, r in enumerate(elig):
        r["wave"] = f"wave{i // WAVE_SIZE + 1}"
    with open(a.manifest, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fields})
    from collections import Counter
    print(json.dumps({"board": b, "status": Counter(r["status"] for r in rows), "wave": Counter(r["wave"] for r in rows)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
