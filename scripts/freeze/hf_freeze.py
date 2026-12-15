#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: 2026 CSOAI
"""Freeze a Hugging Face dataset repo at one commit: a manifest of every file (path, content id, size).

  hf_freeze.py manifest --repo evaleval/EEE_datastore --prefix data/ --out DIR [--commit SHA] [--previous MANIFEST]
  hf_freeze.py sidecars --manifest DIR/manifest.jsonl.gz --out DIR/cache [--max-bytes N]

manifest  lists the tree at --commit (default: the repo's current head, resolved once and pinned), writes
          manifest.jsonl.gz (sorted by path; deterministic gzip) and manifest.meta.json {repo, commit, frozen_at, n, sha256}.
          The content id is the LFS sha256 where the file is in LFS, else the git blob id; both are digests of the bytes.
          For EEE, --previous reuses a validated tree only when the freshly resolved head commit is unchanged.
          The observation time is refreshed; this is a commit check, not another model run or score recomputation.
sidecars  fetches every record *.json that has a *_samples.jsonl beside it, and the sidecar, at the pinned commit,
          checks each against its manifest id, and writes them under --out. A file whose bytes do not match its id is
          deleted and counted, never used. Downloads are streamed; nothing is decompressed or executed.

Read-only against the source. No token is needed for public repos; HF_TOKEN is used if set (rate limits only).
"""
import argparse, datetime, gzip, hashlib, io, json, os, pathlib, sys, time, urllib.parse, urllib.request

API = "https://huggingface.co"
UA = {"User-Agent": "csoai-hf-freeze/0.1 (+https://councilof.ai)"}


def _req(url):
    h = dict(UA)
    if os.environ.get("HF_TOKEN"):
        h["Authorization"] = "Bearer " + os.environ["HF_TOKEN"]
    return urllib.request.Request(url, headers=h)


def _get(url, tries=5):
    for i in range(tries):
        try:
            with urllib.request.urlopen(_req(url), timeout=120) as r:
                return json.load(r), r.headers.get("Link", "")
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(2 ** i)


def head_commit(repo):
    return _get(f"{API}/api/datasets/{repo}")[0]["sha"]


def tree(repo, commit, prefix):
    url = f"{API}/api/datasets/{repo}/tree/{commit}/{urllib.parse.quote(prefix.rstrip('/'))}?recursive=true&expand=false"
    while url:
        page, link = _get(url)
        for x in page:
            if x.get("type") == "file":
                yield {"path": x["path"], "oid": (x.get("lfs") or {}).get("oid") or x["oid"], "size": x["size"],
                       "lfs": bool(x.get("lfs"))}
        url = link.split(";")[0].strip("<> ") if 'rel="next"' in link else None


def det_gzip(path, data):
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0, filename="") as g:
        g.write(data)
    pathlib.Path(path).write_bytes(buf.getvalue())


def cmd_manifest(a):
    commit = a.commit or head_commit(a.repo)
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    if getattr(a, 'previous', None):
        if a.repo != 'evaleval/EEE_datastore' or a.prefix != 'data/':
            raise ValueError('--previous requires the EEE data manifest profile')
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / 'packages/venturi-capsule'))
        from eee_checkpoint import validate_manifest
        previous = pathlib.Path(a.previous)
        compressed = previous.read_bytes()
        meta = validate_manifest(compressed, previous.with_name('manifest.meta.json').read_bytes())
        if meta['commit'] == commit:
            meta.update(frozen_at=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
                        sidecar_dir=str(out / 'cache'), tree_reused_from_same_commit=True)
            (out / 'manifest.jsonl.gz').write_bytes(compressed)
            (out / 'manifest.meta.json').write_text(json.dumps(meta, indent=1, sort_keys=True) + '\n')
            print(json.dumps({k: meta[k] for k in ('repo', 'commit', 'n_files', 'body_sha256', 'tree_reused_from_same_commit')}))
            return
    rows = sorted(tree(a.repo, commit, a.prefix), key=lambda r: r["path"])
    if not rows:
        sys.exit("EMPTY_TREE")
    body = "".join(json.dumps(r, separators=(",", ":"), sort_keys=True) + "\n" for r in rows).encode()
    det_gzip(out / "manifest.jsonl.gz", body)
    meta = {"schema": "csoai.hf-freeze/0.1", "repo": a.repo, "prefix": a.prefix, "commit": commit,
            "frozen_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "n_files": len(rows), "body_sha256": hashlib.sha256(body).hexdigest(),
            "sidecar_dir": str(out / "cache")}
    (out / "manifest.meta.json").write_text(json.dumps(meta, indent=1, sort_keys=True) + "\n")
    print(json.dumps({k: meta[k] for k in ("repo", "commit", "n_files", "body_sha256")}))


def _blob_id(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def _fetch(repo, commit, path, row, dest):
    url = f"{API}/datasets/{repo}/resolve/{commit}/{urllib.parse.quote(path)}"
    h = hashlib.sha256() if row["lfs"] else None
    dest.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(_req(url), timeout=600) as r, open(dest, "wb") as f:
        data = b"" if h else bytearray()
        for chunk in iter(lambda: r.read(1 << 20), b""):
            f.write(chunk)
            if h: h.update(chunk)
            else: data += chunk
    got = h.hexdigest() if h else _blob_id(bytes(data))
    if got != row["oid"]:
        dest.unlink(missing_ok=True)
        return False
    return True


def cmd_sidecars(a):
    mp = pathlib.Path(a.manifest)
    meta = json.loads(mp.with_name("manifest.meta.json").read_text())
    rows = {}
    with gzip.open(mp, "rt") as f:
        for line in f:
            r = json.loads(line); rows[r["path"]] = r
    out = pathlib.Path(a.out)
    pairs = [(p, p[:-5] + "_samples.jsonl") for p in rows if p.endswith(".json") and (p[:-5] + "_samples.jsonl") in rows]
    ok = bad = skipped = 0; spent = 0
    for rec, sc in sorted(pairs):
        if spent + rows[sc]["size"] > a.max_bytes:
            skipped += 1; continue
        good = all(_fetch(meta["repo"], meta["commit"], p, rows[p], out / p) for p in (rec, sc))
        spent += rows[sc]["size"] + rows[rec]["size"]
        ok, bad = (ok + 1, bad) if good else (ok, bad + 1)
    print(json.dumps({"pairs": len(pairs), "fetched_verified": ok, "digest_mismatch_dropped": bad,
                      "skipped_over_budget": skipped, "bytes": spent}))


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sp = p.add_subparsers(dest="cmd", required=True)
    q = sp.add_parser("manifest"); q.add_argument("--repo", required=True); q.add_argument("--prefix", default="")
    q.add_argument("--out", required=True); q.add_argument("--commit")
    q.add_argument("--previous", help="validated EEE manifest; reuse its tree only if the resolved source commit is unchanged")
    q = sp.add_parser("sidecars"); q.add_argument("--manifest", required=True); q.add_argument("--out", required=True)
    q.add_argument("--max-bytes", type=int, default=12 * 10**9)
    a = p.parse_args()
    {"manifest": cmd_manifest, "sidecars": cmd_sidecars}[a.cmd](a)


if __name__ == "__main__":
    main()
