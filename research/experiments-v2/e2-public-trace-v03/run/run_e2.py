#!/usr/bin/env python3
"""E2 run: public-trace-predicates 0.3.0 on the frozen 80-site list (read-only).

  python3 run_e2.py --pkg DIR --sites e2_sites_frozen.csv --out OUTDIR [--workers 6]

Fetch policy (FREEZE.txt): honest User-Agent, >= MIN_GAP seconds between requests to the same host,
one GET per URL per site (memoised across the 6 predicates), no retries, no identity changes. Any
401/403/429 answer or bot-challenge page is labelled BLOCKED and never evaded.

The method's own result (DETECTED / NOT_DETECTED_BY_METHOD / UNREACHABLE) is kept unchanged in
`method_result`. `outcome` adds one post-hoc label for reporting: BLOCKED when the row is not DETECTED and
an access-control answer (401/403/429) or a bot-challenge page was among the documents the method
fetched for it. Reserves replace a selected site only when its entry page was unobservable in this run,
taken in reserve order within the same stratum (SELECTION_RULE.md).
"""
import argparse
import csv
import datetime
import gzip
import json
import os
import platform
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

UA = "csoai-public-trace-predicates/0.3 (+https://councilof.ai/mechanism/; read-only check)"
MIN_GAP = 2.0
ACCESS_STATUSES = (401, 403, 429)
CHALLENGE_MARKERS = (b"cf-chl", b"challenge-platform", b"just a moment...", b"attention required! | cloudflare",
                     b"captcha", b"pardon our interruption", b"incapsula incident", b"request unsuccessful. incapsula",
                     b"access denied</title>", b"_incapsula_resource", b"perimeterx", b"px-captcha", b"datadome",
                     b"akamai bot manager", b"are you a robot", b"verify you are human")

_host_lock = threading.Lock()
_host_next = {}


def utcnow():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def wait_turn(url):
    h = (urlsplit(url).hostname or "").lower()
    while True:
        with _host_lock:
            now = time.monotonic()
            t = _host_next.get(h, 0.0)
            if now >= t:
                _host_next[h] = now + MIN_GAP
                return
            delay = t - now
        time.sleep(delay)


def make_fetcher(core):
    class PoliteFetcher(core.HttpFetcher):
        def __init__(self):
            super().__init__()
            self.session.headers["User-Agent"] = UA
            self.order = []

        def get(self, url):
            if url in self._cache:
                return self._cache[url]
            wait_turn(url)
            rec = super().get(url)
            # a redirect followed inside one GET counts as that request; the final host also gets its gap
            fh = (urlsplit(rec.final_url).hostname or "").lower() if rec.final_url else ""
            if fh and fh != (urlsplit(url).hostname or "").lower():
                with _host_lock:
                    _host_next[fh] = max(_host_next.get(fh, 0.0), time.monotonic() + MIN_GAP)
            self.order.append(url)
            return rec
    return PoliteFetcher


def challenge(rec):
    b = (rec.body or b"")[:200000].lower()
    return any(m in b for m in CHALLENGE_MARKERS)


def blocked_signal(fetch_dicts, cache):
    sig = []
    for f in fetch_dicts:
        rec = cache.get(f.get("requested_url"))
        st = f.get("status")
        if st in ACCESS_STATUSES:
            sig.append(f"{f.get('role')}:{st}")
        elif rec is not None and rec.body and challenge(rec):
            sig.append(f"{f.get('role')}:challenge-page")
    return sig


def run_site(P, core, Fetcher, site, outdir):
    fetcher = Fetcher()
    rows, raw = [], []
    for key, pred in P.PREDICATES.items():
        r = pred.measure(site["entry_url"], fetcher)
        raw.append(r)
        sig = blocked_signal(r.get("fetches", []), fetcher._cache)
        res = r["result"]
        outcome = "BLOCKED" if (res != "DETECTED" and sig) else res
        ev = (r.get("evidence") or [{}])[0]
        signals = r.get("signals") if isinstance(r.get("signals"), dict) else {}
        rows.append({
            "stratum": site["stratum"], "role": site["role"], "order": site["order"], "host": site["host"],
            "entry_url": site["entry_url"], "predicate": key, "method_result": res, "outcome": outcome,
            "blocked_signal": ";".join(sig), "reason": r.get("reason") or "",
            "path_fired": signals.get("path_fired", "") or "",
            "evidence_url": ev.get("url", ""), "evidence_kind": ev.get("kind", ""),
            "evidence_value": str(ev.get("value", ev.get("contacts", "")))[:200],
            "pointer_basis": ev.get("pointer_basis", "") or "",
            "n_fetches": len(r.get("fetches", [])), "method_version": r["method"]["version"],
            "method_source_sha256": r["method"]["source_sha256"], "pdf_extractor": r["method"].get("pdf_extractor", ""),
        })
    entry = fetcher._cache.get(core.normalise_target(site["entry_url"]))
    entry_unobserved = entry is None or entry.unobserved or entry.observed_absent
    os.makedirs(os.path.join(outdir, "measurements"), exist_ok=True)
    os.makedirs(os.path.join(outdir, "bodies"), exist_ok=True)
    with open(os.path.join(outdir, "measurements", site["host"] + ".json"), "w", encoding="utf-8") as fh:
        json.dump(raw, fh, indent=1, ensure_ascii=False)
    fx = []
    for url in fetcher.order:
        rec = fetcher._cache[url]
        if rec.body:
            p = os.path.join(outdir, "bodies", rec.sha256 + ".gz")
            if not os.path.exists(p):
                with gzip.open(p, "wb") as g:
                    g.write(rec.body)
        d = rec.to_dict()
        d.update({"site": site["host"], "challenge_page": challenge(rec) if rec.body else False})
        fx.append(d)
    return rows, fx, entry_unobserved


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg", required=True)
    ap.add_argument("--sites", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    sys.path.insert(0, a.pkg)
    import public_trace_predicates as P
    from public_trace_predicates import core
    import requests
    os.makedirs(a.out, exist_ok=True)
    meta = {"started": utcnow(), "user_agent": UA, "min_gap_s": MIN_GAP, "package_version": P.__version__,
            "python": platform.python_version(), "requests": requests.__version__, "platform": platform.platform(),
            "node": platform.node(), "pdf_extractor": core.pdf_extractor_info(), "self_test": {}}
    for k, p in P.PREDICATES.items():
        st = p.self_test()
        meta["self_test"][k] = {x: st[x] for x in ("ok", "cases_total", "cases_passed", "fixtures_sha256")}
        if not st["ok"]:
            sys.exit(f"self-test failed for {k}; refusing to measure")
    sites = list(csv.DictReader(open(a.sites, encoding="utf-8")))
    selected = [s for s in sites if s["role"] == "selected"]
    reserves = {}
    for s in sites:
        if s["role"] == "reserve":
            reserves.setdefault(s["stratum"], []).append(s)
    Fetcher = make_fetcher(core)
    all_rows, all_fx, entry_bad = [], [], {}

    def go(site):
        rows, fx, bad = run_site(P, core, Fetcher, site, a.out)
        print(f"{utcnow()} {site['stratum']} {site['role']} {site['order']} {site['host']} "
              f"{','.join(r['outcome'][:4] for r in rows)} entry_unobserved={bad}", flush=True)
        return site, rows, fx, bad

    with ThreadPoolExecutor(a.workers) as ex:
        for site, rows, fx, bad in ex.map(go, selected):
            all_rows += rows
            all_fx += fx
            entry_bad[site["host"]] = bad
    subs = []
    for stratum in sorted({s["stratum"] for s in selected}):
        need = [s for s in selected if s["stratum"] == stratum and entry_bad[s["host"]]]
        queue = list(reserves.get(stratum, []))
        for s in need:
            while queue:
                r = queue.pop(0)
                site, rows, fx, bad = go(r)
                all_rows += rows
                all_fx += fx
                entry_bad[r["host"]] = bad
                if not bad:
                    subs.append({"stratum": stratum, "replaced": s["host"], "by": r["host"], "reserve_order": r["order"]})
                    break
            else:
                subs.append({"stratum": stratum, "replaced": s["host"], "by": "", "reserve_order": "exhausted"})
    replaced = {x["replaced"] for x in subs if x["by"]}
    by = {x["by"] for x in subs if x["by"]}
    for r in all_rows:
        r["entry_unobserved"] = entry_bad.get(r["host"], "")
        r["in_primary_80"] = r["role"] == "selected"
        r["in_analysis_set"] = (r["role"] == "selected" and r["host"] not in replaced) or r["host"] in by
    cols = list(all_rows[0].keys())
    with open(os.path.join(a.out, "e2_results.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(all_rows)
    fcols = ["site", "role", "requested_url", "final_url", "status", "content_type", "sha256", "bytes", "truncated",
             "fetched_at", "redirects", "error", "parse_error", "challenge_page"]
    with open(os.path.join(a.out, "e2_fetch_index.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fcols, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        for f in all_fx:
            f = dict(f)
            f["redirects"] = " ".join(f.get("redirects") or [])
            w.writerow(f)
    with open(os.path.join(a.out, "e2_substitutions.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["stratum", "replaced", "by", "reserve_order"], lineterminator="\n")
        w.writeheader()
        w.writerows(subs)
    meta["finished"] = utcnow()
    meta["sites_run"] = len({r["host"] for r in all_rows})
    meta["fetches"] = len(all_fx)
    json.dump(meta, open(os.path.join(a.out, "run_meta.json"), "w"), indent=1)
    print("DONE", json.dumps({k: meta[k] for k in ("started", "finished", "sites_run", "fetches")}))


if __name__ == "__main__":
    main()
