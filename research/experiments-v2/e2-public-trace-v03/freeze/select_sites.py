#!/usr/bin/env python3
"""E2 held-out site selection: deterministic implementation of SELECTION_RULE.md (stdlib only).

Inputs (all hashed in FREEZE.txt):
  cordis-HORIZONprojects-csv.zip   (S1, organization.csv)
  osi_affiliates.html              (S2)
  exclusions_registrable.tsv       (earlier held-out runs, tuning and own domains)
  ineligible_declared_urls.tsv     (declared URLs judged stale or not the organisation's own site,
                                    with the reason; amendment A1 of SELECTION_RULE.md)
Output: e2_sites_frozen.csv (80 selected + 30 reserves), e2_replacements.csv.
No site is fetched.
"""
import csv
import io
import random
import re
import sys
import zipfile

EU27 = {"AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "EL", "HU", "IE", "IT", "LV", "LT", "LU",
        "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE"}
TWO = ("co.uk", "org.uk", "ac.uk", "gov.uk", "com.au", "co.jp", "com.br", "co.nz", "com.tr", "co.za", "com.cn")
PLAT = re.compile(r"(linkedin|facebook|twitter|(^|\.)x\.com|instagram|youtube|google|github|gitlab|wix|wordpress\.com|blogspot)", re.I)
SEED = 20261203


def host_of(u):
    u = re.sub(r"^[a-z]+://", "", str(u).strip().lower())
    return u.split("/")[0].split("?")[0].split("#")[0].split(":")[0].strip(".")


def reg(h):
    p = host_of(h).split(".")
    if len(p) >= 3 and ".".join(p[-2:]) in TWO:
        return ".".join(p[-3:])
    return ".".join(p[-2:]) if len(p) >= 2 else host_of(h)


def main(cordis_zip, osi_html, excl_tsv, inel_tsv, out_csv, repl_csv):
    excl = {r["registrable_domain"] for r in csv.DictReader(open(excl_tsv), delimiter="\t")}
    inel = {r["host"]: r["reason"] for r in csv.DictReader(open(inel_tsv), delimiter="\t")}
    z = zipfile.ZipFile(cordis_zip)
    rows = list(csv.DictReader(io.TextIOWrapper(z.open("organization.csv"), encoding="utf-8"), delimiter=";"))
    prc = [r for r in rows if r.get("activityType") == "PRC" and r.get("country") in EU27 and (r.get("organizationURL") or "").strip()]
    nproj, first, flags = {}, {}, {}
    for r in sorted(prc, key=lambda r: r["organisationID"]):
        nproj.setdefault(r["organisationID"], set()).add(r["projectID"])
        first.setdefault(r["organisationID"], r)
        flags.setdefault(r["organisationID"], set()).add(r.get("SME"))
    # Amendment A2: an organisation whose SME flag differs across its participations is excluded from both
    # CORDIS strata (its size class is ambiguous, and picking a row would depend on row order).
    mixed = sorted(o for o, f in flags.items() if len(f) > 1)
    for o in mixed:
        first.pop(o)
    skipped = []

    def eligible(url, stratum, ident):
        h = host_of(url)
        if not h or "." not in h or not re.match(r"^[a-z0-9.-]+$", h) or PLAT.search(h) or reg(h) in excl:
            return False
        if h in inel:
            skipped.append({"stratum": stratum, "id": ident, "host": h, "reason": inel[h]})
            return False
        return True

    def take(order, n, cap, stratum):
        out, seen, perc = [], set(), {}
        for oid in order:
            r = first[oid]
            if r["SME"] not in ("true", "false"):
                continue
            if not eligible(r["organizationURL"], stratum, oid):
                continue
            g = reg(r["organizationURL"])
            if g in seen or perc.get(r["country"], 0) >= cap:
                continue
            seen.add(g)
            perc[r["country"]] = perc.get(r["country"], 0) + 1
            out.append({"stratum": stratum, "org_id": oid, "name": r["name"], "country": r["country"],
                        "declared_url": r["organizationURL"].strip(), "host": host_of(r["organizationURL"]),
                        "registrable": g, "n_he_projects": len(nproj[oid]), "source": "CORDIS HE organization.csv"})
            if len(out) == n:
                break
        return out

    large = sorted((o for o in first if first[o]["SME"] == "false"), key=lambda o: (-len(nproj[o]), o))
    sme = sorted(o for o in first if first[o]["SME"] == "true")
    sme = random.Random(SEED).sample(sme, len(sme))
    A = take(large, 50, 4, "A_large")
    B = take(sme, 30, 3, "B_sme")
    html = open(osi_html, encoding="utf-8").read()
    links = [h for h, _ in re.findall(r'<a[^>]+href="(https?://[^"]+)"[^>]*>(.*?)</a>', html, re.S) if "opensource.org" not in h]
    pool = sorted({host_of(h) for h in links if not re.search(r"opensourcecongress|opentechresearch", h)})
    pool = [h for h in pool if not re.search(r"(\.edu$|\.edu\.|(^|\.)ac\.|(^|\.)edu\.|univ)", h)]
    C, seen = [], set()
    for h in random.Random(SEED).sample(pool, len(pool)):
        if eligible(h, "C_oss_nonprofit", h) and reg(h) not in seen:
            seen.add(reg(h))
            C.append({"stratum": "C_oss_nonprofit", "org_id": "", "name": "", "country": "",
                      "declared_url": next(u for u in links if host_of(u) == h), "host": h, "registrable": reg(h),
                      "n_he_projects": "", "source": "OSI affiliates"})
        if len(C) == 30:
            break
    out = []
    for lst, n in ((A, 40), (B, 20), (C, 20)):
        if len(lst) < n + 10:
            sys.exit(f"stratum short: {len(lst)}")
        for i, r in enumerate(lst):
            r["role"] = "selected" if i < n else "reserve"
            r["order"] = i + 1
            r["entry_url"] = "https://" + r["host"] + "/"
            out.append(r)
    cols = ["stratum", "role", "order", "name", "country", "declared_url", "entry_url", "host", "registrable",
            "n_he_projects", "source", "org_id"]
    with open(out_csv, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows({k: r[k] for k in cols} for r in out)
    with open(repl_csv, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["stratum", "id", "host", "reason"], lineterminator="\n")
        w.writeheader()
        w.writerows(skipped)
    print(f"selected {sum(r['role'] == 'selected' for r in out)}, reserves {sum(r['role'] == 'reserve' for r in out)}, "
          f"skipped as ineligible {len(skipped)}, mixed-SME organisations excluded {len(mixed)}")


if __name__ == "__main__":
    main(*sys.argv[1:7])
