#!/usr/bin/env python3
"""E2 blinded audit: score public-trace-predicates 0.3.0 against two human auditors.

Pre-registered in ANALYSIS_PLAN.md (same folder). Standard library only.

Two stages, so that no one sees machine-vs-human results before disagreements are settled:

  Stage 1 (no adjudication file yet):
      python3 analyse_audit.py --sheet-1 filled_A.csv --sheet-2 filled_B.csv --out out/
    validates both sheets, writes inter-auditor agreement (agreement.csv) and, if any site x item
    needs a decision, adjudication_worklist.csv. The worklist carries NO machine labels and does not
    say which auditor gave which label. Machine metrics are NOT computed in this stage.

  Stage 2 (adjudication complete):
      python3 analyse_audit.py --sheet-1 ... --sheet-2 ... --adjudication adjudicated.csv --out out/
    writes consensus.csv, metrics.csv, crosstab.csv and report.md with the decision per predicate.

  --provisional computes metrics with unadjudicated rows left UNRESOLVED; every output is then
  marked PROVISIONAL and may not be used for the binding decision.

Before anything else the machine table is rebuilt from the committed results file and its
sha256 is compared with ANSWER_KEY_COMMITMENT.md; a mismatch stops the run.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import math
import os
import random
import re
import sys
from urllib.parse import urlsplit

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_RESULTS = os.path.join(HERE, "..", "results", "e2_results_v030_20261203.csv")
DEFAULT_FETCH_INDEX = os.path.join(HERE, "..", "results", "e2_fetch_index_20261203.csv")
DEFAULT_COMMITMENT = os.path.join(HERE, "ANSWER_KEY_COMMITMENT.md")

ITEMS = {"cvd": "cra-13-cvd", "gdpr13": "gdpr-13", "dpo": "gdpr-37"}  # sheet item -> predicate
OBSERVED = ("FOUND", "NOT_FOUND")
HUMAN_LABELS = ("FOUND", "NOT_FOUND", "UNREACHABLE", "BLOCKED")
REACH = ("OK", "UNREACHABLE", "BLOCKED")
ADJ_LABELS = ("FOUND", "NOT_FOUND", "UNRESOLVED", "UNREACHABLE", "BLOCKED")
ADJ_METHODS = ("THIRD_READER", "CONFER")
CVD_ROUTES = ("SECURITY_TXT", "SECURITY_TXT_EXPIRED", "POLICY_PAGE", "PLATFORM_LINK", "OTHER")
CONTACT_KINDS = ("EMAIL", "POSTAL", "PHONE", "FORM_ONLY", "NONE")
WHERE_KINDS = ("IN_NOTICE", "LINKED_FROM_NOTICE", "NA")
MACHINE_POS, MACHINE_NEG = "DETECTED", "NOT_DETECTED_BY_METHOD"
CANON_COLUMNS = ("site_id", "host", "entry_url", "predicate", "method_result", "outcome_strict",
                 "outcome_asrun_broad", "evidence_url")
SHEET_COLUMNS = ("row", "site_key", "organisation", "country", "entry_url", "auditor_id", "audit_date_utc",
                 "site_reach", "cvd_label", "cvd_route", "cvd_evidence_url", "cvd_quote",
                 "gdpr13_label", "gdpr13_contact", "gdpr13_where", "gdpr13_evidence_url", "gdpr13_quote",
                 "dpo_label", "dpo_evidence_url", "dpo_quote", "translated", "minutes_spent", "note")
SITE_KEY_SALT = "e2-audit-v1|"
Z = 1.959963984540054
PRECISION_LB_MIN, RECALL_MIN, KAPPA_WEAK = 0.80, 0.70, 0.60
KAPPA_BOOT_B, KAPPA_BOOT_SEED, WORKLIST_SEED = 10000, 20261205, 20261206
EMAIL_RX = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")


class AuditError(Exception):
    pass


# ----------------------------------------------------------------------------- identifiers and the key
def site_id(stratum: str, role: str, order) -> str:
    return f"{stratum}/{role}/{int(float(order)):03d}"


def site_key(sid: str) -> str:
    return "S" + hashlib.sha256((SITE_KEY_SALT + sid).encode()).hexdigest()[:8]


def sha256_file(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def canonical_machine_table(results_csv: str):
    """Rows (dicts) and canonical CSV bytes: analysis set, the three audited predicates, sorted by
    (site_id, predicate). This is the table whose sha256 ANSWER_KEY_COMMITMENT.md records."""
    with open(results_csv, newline="", encoding="utf-8") as f:
        src = list(csv.DictReader(f))
    preds = set(ITEMS.values())
    rows = []
    for r in src:
        if str(r.get("in_analysis_set", "")).strip().lower() != "true" or r["predicate"] not in preds:
            continue
        row = {"site_id": site_id(r["stratum"], r["role"], r["order"])}
        for c in CANON_COLUMNS[1:]:
            row[c] = (r.get(c) or "").strip()
        rows.append(row)
    rows.sort(key=lambda x: (x["site_id"], x["predicate"]))
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CANON_COLUMNS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    data = buf.getvalue().encode("utf-8")
    keys = [(x["site_id"], x["predicate"]) for x in rows]
    if len(keys) != len(set(keys)):
        raise AuditError("machine table has duplicate (site, predicate) rows")
    return rows, data


def committed_hashes(commitment_md: str) -> dict:
    """'name: <64 hex>' lines from the commitment file."""
    out = {}
    with open(commitment_md, encoding="utf-8") as f:
        for line in f:
            m = re.match(r"^\s*[-*]?\s*`?([a-z0-9_]+)`?\s*:\s*`?([0-9a-f]{64})`?\s*$", line)
            if m:
                out[m.group(1)] = m.group(2)
    return out


def verify_key(results_csv: str, commitment_md: str | None):
    rows, data = canonical_machine_table(results_csv)
    got = {"results_file_sha256": sha256_file(results_csv),
           "canonical_machine_label_table_sha256": hashlib.sha256(data).hexdigest()}
    if commitment_md:
        want = committed_hashes(commitment_md)
        for k, v in got.items():
            if k not in want:
                raise AuditError(f"commitment file has no {k}")
            if want[k] != v:
                raise AuditError(f"{k} mismatch: committed {want[k][:12]}..., computed {v[:12]}...; "
                                 "the machine labels changed after the commitment; stop")
    return rows, got


# ----------------------------------------------------------------------------- statistics
def wilson(x: int, n: int, z: float = Z):
    if n == 0:
        return (None, None, None)
    p = x / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (p, max(0.0, centre - half), min(1.0, centre + half))


def cohen_kappa(pairs):
    """pairs: list of (a, b) booleans. Returns (po, kappa, pabak); kappa None when pe == 1."""
    n = len(pairs)
    if n == 0:
        return (None, None, None)
    po = sum(a == b for a, b in pairs) / n
    pa = sum(a for a, _ in pairs) / n
    pb = sum(b for _, b in pairs) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    kappa = None if pe >= 1 - 1e-12 else (po - pe) / (1 - pe)
    return (po, kappa, 2 * po - 1)


def kappa_boot_ci(pairs, b: int = KAPPA_BOOT_B, seed: int = KAPPA_BOOT_SEED):
    """Percentile bootstrap over sites. Resamples with undefined kappa are dropped and counted."""
    n = len(pairs)
    if n < 2:
        return (None, None, 0)
    rng = random.Random(seed)
    ks, dropped = [], 0
    for _ in range(b):
        k = cohen_kappa([pairs[rng.randrange(n)] for _ in range(n)])[1]
        if k is None:
            dropped += 1
        else:
            ks.append(k)
    if not ks:
        return (None, None, dropped)
    ks.sort()
    lo = ks[int(math.floor(0.025 * (len(ks) - 1)))]
    hi = ks[int(math.ceil(0.975 * (len(ks) - 1)))]
    return (lo, hi, dropped)


# ----------------------------------------------------------------------------- sheets
def _norm_label(v: str) -> str:
    return re.sub(r"[\s\-]+", "_", (v or "").strip().upper())


def read_sheet(path: str, expected_keys: set):
    """Returns (auditor_id, {site_key: row}, problems, warnings)."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        rd = csv.DictReader(f)
        missing = [c for c in SHEET_COLUMNS if c not in (rd.fieldnames or [])]
        if missing:
            raise AuditError(f"{os.path.basename(path)}: missing columns {missing}")
        raw = list(rd)
    probs, warns, out, ids = [], [], {}, set()
    for i, r in enumerate(raw, start=2):
        k = (r["site_key"] or "").strip()
        where = f"{os.path.basename(path)} line {i} ({k})"
        if k in out:
            probs.append(f"{where}: duplicate site_key")
            continue
        if k not in expected_keys:
            probs.append(f"{where}: site_key not in the E2 analysis set")
            continue
        ids.add((r["auditor_id"] or "").strip())
        reach = _norm_label(r["site_reach"]) or "OK"
        if reach not in REACH:
            probs.append(f"{where}: site_reach '{r['site_reach']}' not in {REACH}")
        row = dict(r)
        row["site_reach"] = reach
        for it in ITEMS:
            lab = _norm_label(r[f"{it}_label"])
            if not lab and reach in ("UNREACHABLE", "BLOCKED"):
                lab = reach
            if lab not in HUMAN_LABELS:
                probs.append(f"{where}: {it}_label '{r[f'{it}_label']}' not in {HUMAN_LABELS}")
            if lab == "FOUND" and not (r[f"{it}_evidence_url"] or "").strip():
                probs.append(f"{where}: {it} is FOUND without an evidence URL")
            if EMAIL_RX.search(r.get(f"{it}_quote") or ""):
                warns.append(f"{where}: {it}_quote contains an email address; replace it with [email]")
            row[f"{it}_label"] = lab
        routes = [c for c in _norm_label(r["cvd_route"]).split("+") if c]
        if any(c not in CVD_ROUTES for c in routes):
            probs.append(f"{where}: cvd_route '{r['cvd_route']}' uses values outside {CVD_ROUTES}")
        if row["cvd_label"] == "FOUND" and not routes:
            probs.append(f"{where}: cvd FOUND needs a cvd_route")
        row["cvd_route"] = "+".join(routes)
        contact = [c for c in _norm_label(r["gdpr13_contact"]).split("+") if c]
        if any(c not in CONTACT_KINDS for c in contact):
            probs.append(f"{where}: gdpr13_contact '{r['gdpr13_contact']}' uses values outside {CONTACT_KINDS}")
        row["gdpr13_contact"] = "+".join(contact)
        wh = _norm_label(r["gdpr13_where"])
        if wh and wh not in WHERE_KINDS:
            probs.append(f"{where}: gdpr13_where '{r['gdpr13_where']}' not in {WHERE_KINDS}")
        if row["gdpr13_label"] == "FOUND" and wh not in ("IN_NOTICE", "LINKED_FROM_NOTICE"):
            probs.append(f"{where}: gdpr13 FOUND needs gdpr13_where IN_NOTICE or LINKED_FROM_NOTICE")
        if row["gdpr13_label"] == "FOUND" and not set(contact) & {"EMAIL", "POSTAL", "PHONE"}:
            probs.append(f"{where}: gdpr13 FOUND needs an EMAIL, POSTAL or PHONE contact")
        row["gdpr13_where"] = wh
        m = (r["minutes_spent"] or "").strip()
        try:
            row["minutes"] = float(m) if m else None
        except ValueError:
            row["minutes"] = None
            warns.append(f"{where}: minutes_spent '{m}' is not a number")
        out[k] = row
    absent = sorted(expected_keys - set(out))
    if absent:
        probs.append(f"{os.path.basename(path)}: {len(absent)} site_key(s) missing, e.g. {absent[:3]}")
    ids.discard("")
    if len(ids) != 1:
        probs.append(f"{os.path.basename(path)}: expected one auditor_id in the sheet, found {len(ids)}")
    return (next(iter(ids)) if len(ids) == 1 else None), out, probs, warns


# ----------------------------------------------------------------------------- consensus
def pair_status(a: str, b: str) -> str:
    oa, ob = a in OBSERVED, b in OBSERVED
    if oa and ob:
        return "agree" if a == b else "disagree"
    if oa or ob:
        return "single"
    return "unobserved"


def recode(label: str, row: dict, item: str, analysis: str) -> str:
    """Pre-registered sensitivity recodes of one auditor's label (S1, S2: gdpr-13; S5: cra-13-cvd)."""
    if analysis == "S5_expired_securitytxt_not_found" and item == "cvd" and label == "FOUND" \
            and row["cvd_route"] == "SECURITY_TXT_EXPIRED":
        return "NOT_FOUND"
    if item != "gdpr13":
        return label
    if analysis == "S1_in_notice_only" and label == "FOUND" and row["gdpr13_where"] == "LINKED_FROM_NOTICE":
        return "NOT_FOUND"
    if analysis == "S2_form_counts" and label == "NOT_FOUND" and "FORM_ONLY" in row["gdpr13_contact"].split("+"):
        return "FOUND"
    return label


def consensus(s1: dict, s2: dict, adj: dict, analysis: str = "primary"):
    """{(site_key, item): (label, source)}; label in FOUND/NOT_FOUND/UNRESOLVED/HUMAN_UNOBSERVED."""
    out = {}
    for k in s1:
        for it in ITEMS:
            a = recode(s1[k][f"{it}_label"], s1[k], it, analysis)
            b = recode(s2[k][f"{it}_label"], s2[k], it, analysis)
            st = pair_status(a, b)
            if st == "agree":
                out[(k, it)] = (a, "agree")
            elif st == "unobserved":
                out[(k, it)] = ("HUMAN_UNOBSERVED", "both auditors " + "/".join(sorted({a, b})))
            else:
                fin = adj.get((k, it))
                if fin is None:
                    out[(k, it)] = ("UNRESOLVED", st + ", not adjudicated")
                elif fin[0] in ("UNREACHABLE", "BLOCKED"):
                    out[(k, it)] = ("HUMAN_UNOBSERVED", f"{st}, adjudicator {fin[0]}")
                else:
                    out[(k, it)] = (fin[0], f"{st}, {fin[1]}")
    return out


def read_adjudication(path: str, needed: set):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    adj, probs = {}, []
    for i, r in enumerate(rows, start=2):
        key = ((r.get("site_key") or "").strip(), (r.get("item") or "").strip())
        lab, meth = _norm_label(r.get("final_label")), _norm_label(r.get("method"))
        if key not in needed:
            probs.append(f"adjudication line {i}: {key} was not on the worklist")
        if lab not in ADJ_LABELS:
            probs.append(f"adjudication line {i}: final_label '{r.get('final_label')}' not in {ADJ_LABELS}")
        if meth not in ADJ_METHODS:
            probs.append(f"adjudication line {i}: method '{r.get('method')}' not in {ADJ_METHODS}")
        if not (r.get("adjudicator_id") or "").strip():
            probs.append(f"adjudication line {i}: adjudicator_id is empty")
        adj[key] = (lab, meth)
    return adj, probs


def worklist(s1: dict, s2: dict, analysis: str = "primary"):
    """Machine-blind rows needing a decision; auditor order shuffled per row, no auditor ids."""
    rng = random.Random(WORKLIST_SEED)
    rows = []
    for k in sorted(s1):
        for it in ITEMS:
            a, b = s1[k][f"{it}_label"], s2[k][f"{it}_label"]
            st = pair_status(a, b)
            if st in ("disagree", "single"):
                pair = [s1[k], s2[k]]
                if rng.random() < 0.5:
                    pair.reverse()
                rows.append({"site_key": k, "entry_url": s1[k]["entry_url"], "item": it, "status": st,
                             "reader_x_label": pair[0][f"{it}_label"], "reader_x_url": pair[0][f"{it}_evidence_url"],
                             "reader_x_quote": pair[0][f"{it}_quote"], "reader_y_label": pair[1][f"{it}_label"],
                             "reader_y_url": pair[1][f"{it}_evidence_url"], "reader_y_quote": pair[1][f"{it}_quote"],
                             "final_label": "", "method": "", "adjudicator_id": "", "note": ""})
    return rows


# ----------------------------------------------------------------------------- metrics
def norm_url(u: str) -> str:
    u = (u or "").strip()
    if not u:
        return ""
    p = urlsplit(u if "://" in u else "https://" + u)
    host = (p.hostname or "").lower()
    host = host[4:] if host.startswith("www.") else host
    return host + (p.path.rstrip("/") or "") + ("?" + p.query if p.query else "")


def fetched_urls(fetch_index_csv: str | None):
    if not fetch_index_csv or not os.path.exists(fetch_index_csv):
        return None
    out = {}
    with open(fetch_index_csv, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            s = out.setdefault(r["site"], set())
            for c in ("requested_url", "final_url"):
                if r.get(c):
                    s.add(norm_url(r[c]))
    return out


def score(machine: dict, cons: dict, item: str, machine_col: str = "outcome_strict", keep=None):
    """Confusion counts for one item. keep(site_key) can restrict the rows."""
    c = {"TP": 0, "FP": 0, "FN": 0, "TN": 0, "machine_unobserved": 0, "human_unobserved": 0,
         "unresolved_machine_pos": 0, "unresolved_machine_neg": 0}
    for (k, it), (lab, _) in cons.items():
        if it != item or (keep and not keep(k)):
            continue
        m = machine[(k, ITEMS[item])][machine_col]
        if m not in (MACHINE_POS, MACHINE_NEG):
            c["machine_unobserved"] += 1
            continue
        if lab == "HUMAN_UNOBSERVED":
            c["human_unobserved"] += 1
        elif lab == "UNRESOLVED":
            c["unresolved_machine_pos" if m == MACHINE_POS else "unresolved_machine_neg"] += 1
        else:
            c[("T" if (lab == "FOUND") == (m == MACHINE_POS) else "F") + ("P" if m == MACHINE_POS else "N")] += 1
    return c


def summarise(c: dict):
    p = wilson(c["TP"], c["TP"] + c["FP"])
    r = wilson(c["TP"], c["TP"] + c["FN"])
    # machine-unfavourable assignment of unresolved rows
    pw = wilson(c["TP"], c["TP"] + c["FP"] + c["unresolved_machine_pos"])
    rw = wilson(c["TP"], c["TP"] + c["FN"] + c["unresolved_machine_neg"])

    def rule(prec, rec):
        return prec[1] is not None and rec[0] is not None and prec[1] >= PRECISION_LB_MIN and rec[0] >= RECALL_MIN

    return {"precision": p[0], "precision_lo": p[1], "precision_hi": p[2],
            "recall": r[0], "recall_lo": r[1], "recall_hi": r[2],
            "fn_rate_upper": (None if r[1] is None else 1 - r[1]),
            "precision_lo_worst": pw[1], "recall_worst": rw[0],
            "rule_primary": rule(p, r), "rule_worst_case": rule(pw, rw), "binds": rule(p, r) and rule(pw, rw)}


def fmt(v):
    if v is None:
        return "NA"
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, float):
        return f"{v:.3f}"
    return str(v)


def write_csv(path, rows, fields):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def agreement_rows(s1, s2):
    rows = []
    for it in ITEMS:
        pairs, st = [], {"agree": 0, "disagree": 0, "single": 0, "unobserved": 0}
        for k in s1:
            a, b = s1[k][f"{it}_label"], s2[k][f"{it}_label"]
            st[pair_status(a, b)] += 1
            if a in OBSERVED and b in OBSERVED:
                pairs.append((a == "FOUND", b == "FOUND"))
        po, kap, pabak = cohen_kappa(pairs)
        lo, hi, dropped = kappa_boot_ci(pairs)
        rows.append({"item": it, "predicate": ITEMS[it], "n_both_observed": len(pairs),
                     "found_1": sum(a for a, _ in pairs), "found_2": sum(b for _, b in pairs),
                     "percent_agreement": po, "kappa": kap, "kappa_ci_lo": lo, "kappa_ci_hi": hi,
                     "boot_dropped": dropped, "pabak": pabak, **{f"n_{k}": v for k, v in st.items()}})
    return rows


def run(args) -> int:
    os.makedirs(args.out, exist_ok=True)
    mrows, hashes = verify_key(args.machine, None if args.no_commitment else args.commitment)
    machine = {(site_key(r["site_id"]), r["predicate"]): r for r in mrows}
    sid_of = {site_key(r["site_id"]): r["site_id"] for r in mrows}
    host_of = {site_key(r["site_id"]): r["host"] for r in mrows}
    keys = set(sid_of)
    if len(keys) != len({r["site_id"] for r in mrows}):
        raise AuditError("site_key collision")
    id1, s1, p1, w1 = read_sheet(args.sheet_1, keys)
    id2, s2, p2, w2 = read_sheet(args.sheet_2, keys)
    probs = p1 + p2
    if id1 and id2 and id1 == id2:
        probs.append("both sheets carry the same auditor_id; the audits must be by two different people")
    for w in w1 + w2:
        print("WARNING:", w, file=sys.stderr)
    if probs:
        with open(os.path.join(args.out, "validation_problems.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(probs) + "\n")
        raise AuditError(f"{len(probs)} validation problem(s); see validation_problems.txt; first: {probs[0]}")

    agr = agreement_rows(s1, s2)
    write_csv(os.path.join(args.out, "agreement.csv"), agr, list(agr[0].keys()))
    wl = worklist(s1, s2)
    needed = {(r["site_key"], r["item"]) for r in wl}
    if wl:
        write_csv(os.path.join(args.out, "adjudication_worklist.csv"), wl, list(wl[0].keys()))
    adj = {}
    if args.adjudication:
        adj, ap = read_adjudication(args.adjudication, needed)
        if ap:
            raise AuditError(f"{len(ap)} adjudication problem(s); first: {ap[0]}")
    pending = needed - set(adj)
    provisional = bool(pending)
    if pending and not args.provisional:
        print(f"Stage 1 done: {len(needed)} site x item decisions needed, {len(pending)} pending. "
              "Machine metrics withheld until adjudication is complete (ANALYSIS_PLAN.md section 5).")
        return 3

    cons = consensus(s1, s2, adj)
    write_csv(os.path.join(args.out, "consensus.csv"),
              [{"site_key": k, "site_id": sid_of[k], "host": host_of[k], "item": it, "predicate": ITEMS[it],
                "consensus": v[0], "source": v[1]} for (k, it), v in sorted(cons.items())],
              ["site_key", "site_id", "host", "item", "predicate", "consensus", "source"])

    fetched = fetched_urls(args.fetch_index)
    strat = lambda k: sid_of[k].split("/")[0]
    analyses = [("primary", cons, "outcome_strict", None),
                ("S1_in_notice_only", consensus(s1, s2, adj, "S1_in_notice_only"), "outcome_strict", None),
                ("S2_form_counts", consensus(s1, s2, adj, "S2_form_counts"), "outcome_strict", None),
                ("S3_asrun_broad_blocked", cons, "outcome_asrun_broad", None),
                ("S5_expired_securitytxt_not_found", consensus(s1, s2, adj, "S5_expired_securitytxt_not_found"),
                 "outcome_strict", None)]
    for st in sorted({strat(k) for k in keys}):
        analyses.append((f"stratum_{st}", cons, "outcome_strict", (lambda s: lambda k: strat(k) == s)(st)))
    metrics = []
    for name, cn, col, keep in analyses:
        for it in ITEMS:
            if (name.startswith(("S1", "S2")) and it != "gdpr13") or (name.startswith("S5") and it != "cvd"):
                continue
            c = score(machine, cn, it, col, keep)
            metrics.append({"analysis": name, "predicate": ITEMS[it], **c, **summarise(c)})
    # S4: recall restricted to FOUND items whose evidence URL was among the URLs the method fetched
    if fetched is not None:
        for it in ITEMS:
            def in_scope(k, it=it):
                urls = {norm_url(s[k][f"{it}_evidence_url"]) for s in (s1, s2) if s[k][f"{it}_label"] == "FOUND"}
                return bool(urls & fetched.get(host_of[k], set()))
            c = score(machine, cons, it, "outcome_strict",
                      keep=lambda k, it=it: cons[(k, it)][0] != "FOUND" or in_scope(k))
            row = {"analysis": "S4_recall_in_fetched_scope", "predicate": ITEMS[it], **c, **summarise(c)}
            for f_ in ("precision", "precision_lo", "precision_hi", "precision_lo_worst", "rule_primary",
                       "rule_worst_case", "binds"):
                row[f_] = None  # recall-only analysis
            metrics.append(row)
    mfields = ["analysis", "predicate", "TP", "FP", "FN", "TN", "precision", "precision_lo", "precision_hi",
               "recall", "recall_lo", "recall_hi", "fn_rate_upper", "machine_unobserved", "human_unobserved",
               "unresolved_machine_pos", "unresolved_machine_neg", "precision_lo_worst", "recall_worst",
               "rule_primary", "rule_worst_case", "binds"]
    write_csv(os.path.join(args.out, "metrics.csv"), [{k: fmt(v) for k, v in m.items()} for m in metrics], mfields)

    # crosstab machine outcome_strict x human consensus
    cats_m = ("DETECTED", "NOT_DETECTED_BY_METHOD", "UNREACHABLE", "BLOCKED")
    cats_h = ("FOUND", "NOT_FOUND", "UNRESOLVED", "HUMAN_UNOBSERVED")
    ct = []
    for it in ITEMS:
        for mc in cats_m:
            row = {"predicate": ITEMS[it], "machine": mc}
            for hc in cats_h:
                row[hc] = sum(1 for (k, i2), v in cons.items()
                              if i2 == it and v[0] == hc and machine[(k, ITEMS[it])]["outcome_strict"] == mc)
            ct.append(row)
    write_csv(os.path.join(args.out, "crosstab.csv"), ct, ["predicate", "machine", *cats_h])

    # exploratory: machine evidence pointer equals an auditor's evidence URL, among TP
    ptr = []
    for it in ITEMS:
        tp = [k for (k, i2), v in cons.items() if i2 == it and v[0] == "FOUND"
              and machine[(k, ITEMS[it])]["outcome_strict"] == MACHINE_POS]
        hit = sum(1 for k in tp if norm_url(machine[(k, ITEMS[it])]["evidence_url"])
                  in {norm_url(s[k][f"{it}_evidence_url"]) for s in (s1, s2)} - {""})
        ptr.append((ITEMS[it], hit, len(tp)))

    mins = {aid: [s[k]["minutes"] for k in s if s[k]["minutes"] is not None] for aid, s in ((id1, s1), (id2, s2))}
    tag = "PROVISIONAL (adjudication incomplete; not usable for the binding decision)" if provisional else "FINAL"
    L = [f"# E2 blinded audit: analysis output ({tag})", "",
         f"- results file sha256: `{hashes['results_file_sha256']}`",
         f"- canonical machine-label table sha256: `{hashes['canonical_machine_label_table_sha256']}`"
         + (" (matches ANSWER_KEY_COMMITMENT.md)" if not args.no_commitment else " (commitment NOT checked)"),
         f"- sites: {len(keys)}; decisions needed: {len(needed)}; adjudicated: {len(set(adj) & needed)}; pending: {len(pending)}",
         "", "## Decision (rule: precision Wilson lower bound >= 0.80 AND recall >= 0.70, primary and worst case)", "",
         "| predicate | TP | FP | FN | TN | precision [95% CI] | recall [95% CI] | machine unobs. | human unobs. | unresolved | binds |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for m in metrics:
        if m["analysis"] != "primary":
            continue
        L.append(f"| {m['predicate']} | {m['TP']} | {m['FP']} | {m['FN']} | {m['TN']} | {fmt(m['precision'])} "
                 f"[{fmt(m['precision_lo'])}, {fmt(m['precision_hi'])}] | {fmt(m['recall'])} [{fmt(m['recall_lo'])}, "
                 f"{fmt(m['recall_hi'])}] | {m['machine_unobserved']} | {m['human_unobserved']} | "
                 f"{m['unresolved_machine_pos'] + m['unresolved_machine_neg']} | "
                 f"{'PROVISIONAL ' if provisional else ''}{fmt(m['binds'])} |")
    L += ["", "## Inter-auditor agreement (sites both auditors observed)", "",
          "| item | n | % agreement | Cohen's kappa [bootstrap 95% CI] | PABAK | disagree | single-reader |",
          "|---|---|---|---|---|---|---|"]
    for a in agr:
        L.append(f"| {a['predicate']} | {a['n_both_observed']} | {fmt(a['percent_agreement'])} | {fmt(a['kappa'])} "
                 f"[{fmt(a['kappa_ci_lo'])}, {fmt(a['kappa_ci_hi'])}] | {fmt(a['pabak'])} | {a['n_disagree']} | {a['n_single']} |")
    for a in agr:
        if a["kappa"] is None or a["kappa"] < KAPPA_WEAK:
            L.append(f"- FLAG: {a['predicate']} kappa {fmt(a['kappa'])} is below {KAPPA_WEAK}; the human reference for "
                     "this item is weak (ANALYSIS_PLAN.md section 6).")
    L += ["", "## Secondary and exploratory", "", "See metrics.csv (S1, S2, S3, S4, S5, per stratum) and crosstab.csv.", ""]
    for p_, h, n in ptr:
        L.append(f"- {p_}: machine evidence URL equals an auditor's evidence URL in {h}/{n} true positives (exploratory).")
    for aid, ms in mins.items():
        if ms:
            ms = sorted(ms)
            L.append(f"- auditor {aid}: {sum(ms):.0f} min over {len(ms)} sites, median {ms[len(ms)//2]:.1f} min.")
    L += ["", "Measurement, not certification. DETECTED does not mean compliant; NOT_FOUND does not mean non-compliant."]
    with open(os.path.join(args.out, "report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print(f"{tag}: wrote metrics.csv, crosstab.csv, consensus.csv, agreement.csv, report.md to {args.out}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sheet-1", required=True)
    ap.add_argument("--sheet-2", required=True)
    ap.add_argument("--machine", default=DEFAULT_RESULTS, help="committed e2_results_v030_20261203.csv")
    ap.add_argument("--commitment", default=DEFAULT_COMMITMENT)
    ap.add_argument("--no-commitment", action="store_true", help="tests only: skip the hash check")
    ap.add_argument("--fetch-index", default=DEFAULT_FETCH_INDEX)
    ap.add_argument("--adjudication")
    ap.add_argument("--provisional", action="store_true")
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    try:
        return run(args)
    except AuditError as e:
        print("ERROR:", e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
