#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: 2026 CSOAI
"""Re-fetch every subject in the frozen subject-axis banks and pin what each page serves today.

  subject_refetch.py --banks public/interop/axis-banks --out DIR [--axis NAME ...] [--workers 8]

Reads every bank file csoai.subject-axis-bank/1.x in --banks (the newest file per axis), and for each item fetches its
url twice, a few seconds apart, with a pinned reader and writes snapshot.jsonl.gz (sorted by axis, item_id; deterministic gzip) and
snapshot.meta.json. Per subject: http_status, final_url, bytes, content_sha256 and text_sha256 under READER below.

READER (pinned, v1): body decoded as UTF-8 with replacement; <script>, <style>, <noscript> and <template> blocks
removed; every remaining tag replaced by a space; HTML entities decoded; whitespace collapsed to single spaces;
stripped. text_sha256 = sha256 of those UTF-8 bytes. This is NOT the reader that produced the October banks (their own
frame note says so), so today's digests are compared only with earlier snapshots made by this same reader, never with
the bank's own content_sha256.

Never follows a link found in a page; fetches only the bank's url (redirects followed, max 5). GET only; no cookies,
no credentials, no JavaScript. A fetch error is recorded as UNREACHABLE with its error class, never retried into a
different answer more than twice.
"""
import argparse, concurrent.futures, datetime, gzip, hashlib, html, io, json, pathlib, re, ssl, sys, time, urllib.request

READER = "csoai.subject-refetch-reader/1"
UA = "csoai-subject-refetch/1 (+https://councilof.ai/methodology)"
_DROP = re.compile(r"<(script|style|noscript|template)\b[^>]*>.*?</\1\s*>", re.S | re.I)
_TAG = re.compile(r"<[^>]+>")
_WS = re.compile(r"\s+")


def page_text(raw):
    t = raw.decode("utf-8", "replace")
    t = _DROP.sub(" ", t)
    t = _TAG.sub(" ", t)
    t = html.unescape(t)
    return _WS.sub(" ", t).strip()


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fetch_twice(item):
    """Two fetches a few seconds apart. If the two page texts differ, the page varies per request (nonces, rotation,
    A/B) and its text digest cannot carry a day-to-day comparison: volatile=True."""
    a = fetch(item)
    if a["state"] != "REACHABLE":
        return a
    time.sleep(3)
    b = fetch(item)
    a["volatile"] = b.get("state") != "REACHABLE" or b.get("text_sha256") != a["text_sha256"]
    return a


def fetch(item, timeout=30, tries=3):
    url = item["url"]
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/xhtml+xml,*/*;q=0.5"})
            with urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()) as r:
                raw = r.read(8 * 1024 * 1024 + 1)
                truncated = len(raw) > 8 * 1024 * 1024
                raw = raw[: 8 * 1024 * 1024]
                return {"state": "REACHABLE", "http_status": r.status, "final_url": r.geturl(), "bytes": len(raw),
                        "truncated": truncated, "content_sha256": sha(raw), "text_sha256": sha(page_text(raw).encode())}
        except urllib.error.HTTPError as e:
            return {"state": "UNREACHABLE", "http_status": e.code, "error": "HTTP_" + str(e.code)}
        except Exception as e:
            last = type(e).__name__
            time.sleep(2 ** i)
    return {"state": "UNREACHABLE", "http_status": None, "error": last}


def newest_banks(d, only=None):
    by = {}
    for p in sorted(pathlib.Path(d).glob("*.json")):
        try:
            b = json.loads(p.read_text())
        except Exception:
            continue
        if not str(b.get("schema", "")).startswith("csoai.subject-axis-bank/1") or not isinstance(b.get("items"), list):
            continue
        ax = b.get("axis_id")
        if only and ax not in only:
            continue
        if ax not in by or str(b.get("generated_at")) > str(by[ax][1].get("generated_at")):
            by[ax] = (p, b)
    return by


def main():
    a = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    a.add_argument("--banks", required=True); a.add_argument("--out", required=True)
    a.add_argument("--axis", action="append"); a.add_argument("--workers", type=int, default=8)
    a = a.parse_args()
    banks = newest_banks(a.banks, set(a.axis or []))
    if not banks:
        sys.exit("NO_BANKS")
    jobs = [(ax, p, it) for ax, (p, b) in banks.items() for it in b["items"] if it.get("url")]
    rows = []
    with concurrent.futures.ThreadPoolExecutor(a.workers) as ex:
        for (ax, p, it), res in zip(jobs, ex.map(lambda j: fetch_twice(j[2]), jobs)):
            rows.append({"axis": ax, "item_id": it["item_id"], "subject": it.get("subject"), "url": it["url"],
                         "bank_file_sha256": sha(p.read_bytes()), "reader": READER,
                         "fetched_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), **res})
    rows.sort(key=lambda r: (r["axis"], r["item_id"]))
    body = "".join(json.dumps(r, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n" for r in rows).encode()
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0, filename="") as g:
        g.write(body)
    (out / "snapshot.jsonl.gz").write_bytes(buf.getvalue())
    meta = {"schema": "csoai.subject-refetch/0.1", "reader": READER,
            "taken_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "n": len(rows), "n_reachable": sum(r["state"] == "REACHABLE" for r in rows),
            "n_volatile": sum(bool(r.get("volatile")) for r in rows),
            "axes": {ax: {"bank": p.name, "items": len(b["items"])} for ax, (p, b) in sorted(banks.items())},
            "body_sha256": sha(body)}
    (out / "snapshot.meta.json").write_text(json.dumps(meta, indent=1, sort_keys=True) + "\n")
    print(json.dumps({k: meta[k] for k in ("n", "n_reachable", "n_volatile", "body_sha256")}))


if __name__ == "__main__":
    main()
