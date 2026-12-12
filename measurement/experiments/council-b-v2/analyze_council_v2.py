#!/usr/bin/env python3
"""Council Experiment B v2: pre-registered analysis (protocol councilof-ai/council-b/2026-12-02/v2).

Written and hashed BEFORE any v2 model output exists (see ANALYSIS_HASHES_v2.txt). Endpoints,
decision rules and integrity rules are documented in ANALYSIS_PLAN_v2.md. Every number this
script reports is computed from the runner's raw outputs (run_council_v2.py) parsed by the frozen
parser (parse_council_v2.py). The sealed key is joined only AFTER the cost-matched k is fixed.

Inputs (paths default to files next to this script):
    --out-dir   directory written by run_council_v2.py (default ./out)
    --run       run tag used by the runner (default run1)
    --bank / --key / --seal / --audit / --protocol
    --smoke     format-only report on the 24-item smoke run (no key, no accuracy)
Outputs:
    --report    analysis_v2.json (smoke: analysis_smoke_v2.json); canonical JSON, sorted keys
    --log       analysis_log_v2.txt; ordered step log (cost-matched k recorded before the key join)
Both outputs are deterministic: the same inputs give the same bytes (no clock values are written).

Exit codes: 0 analysis written; 2 refused (a hash does not match the pre-registration, or a
required input is missing). The report never contains claim text, source text or key detail.
"""
import argparse
import hashlib
import json
import math
import os
import random
import sys
from collections import Counter
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

PROTOCOL_ID = "councilof-ai/council-b/2026-12-02/v2"
PROTOCOL_SHA256 = "1a10d1a6ae5c2102dd22b7ddb494afe440d063800992542e0ffe480243ce41fc"
PARSER_SHA256 = "bf8972efbdfc4f1bd6c3c06fab7223d2469e20c2f64dac17d5c3a0aed8cdcb23"
AUDIT_SHA256 = "e1d8c6f0300b596442d615c2c5482dde2eee86f2ecd8e32d49c1c30841f176c5"   # key_audit_v2.json, commit 62255a89

LABELS = ("TRUE", "FALSE", "UNCHECKABLE")
CHECKABLE = ("TRUE", "FALSE")
MODELS = ("M1", "M2", "M3", "M4")
SAMPLES = {"M1": 16, "M2": 4, "M3": 4, "M4": 4}
REF_ARMS = ("R0", "R_b", "R_c", "R_e")
K_ALL = (12, 13, 14, 15, 16)
K_TOK = (13, 14, 15, 16)
B12 = tuple(("M1", s) for s in range(12))
C12 = tuple((m, s) for m in MODELS for s in range(3))
C_ROTATION = (("M1", 3), ("M2", 3), ("M3", 3), ("M4", 3))
ALPHA = 0.05
Z95 = 1.959963984540054          # two-sided 95% normal quantile for Wilson intervals
INVALID_FLAG = 0.10              # protocol stopping_rule: an arm with > 10% INVALID is flagged
NEARMISS_MODES = ("nearmiss_excerpt", "nearmiss_sibling", "nearmiss_board_field")
SANITY_MODE = "sanity_withheld"
ABSENCE_MODE = "absence"
CEILING_STRATA = ("T1_TRUE", "T1_FALSE", "T2_TRUE", "T2_FALSE", "T3_TRUE", "T3_FALSE", "T4_TRUE", "T4_FALSE")
ELSEWHERE_STRATA = ("G1_TRUE", "G1_FALSE", "SIB_UNCHECKABLE")


class Refused(Exception):
    pass


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def canon(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


# ----------------------------------------------------------------------------- statistics

def mcnemar_exact(n10, n01):
    """Exact McNemar: two-sided binomial test on the discordant pairs, p = 0.5.
    p = min(1, 2 * P(X <= min(n10, n01))), X ~ Bin(n10 + n01, 0.5); exact rational arithmetic."""
    n = n10 + n01
    if n == 0:
        return 1.0
    k = min(n10, n01)
    s = sum(math.comb(n, i) for i in range(k + 1))
    return float(min(Fraction(2 * s, 2 ** n), Fraction(1)))


def holm(pvals, family):
    """Holm step-down adjusted p-values over a FIXED family. A member that could not be computed
    enters with p = 1, so the family size m never shrinks (conservative)."""
    ps = [(1.0 if pvals.get(h) is None else pvals[h], h) for h in family]
    ps.sort(key=lambda x: (x[0], x[1]))
    m = len(ps)
    out, run = {}, 0.0
    for i, (p, h) in enumerate(ps):
        run = max(run, min(1.0, (m - i) * p))
        out[h] = run
    return {h: (out[h] if pvals.get(h) is not None else None) for h in family}


def wilson(k, n, z=Z95):
    if n == 0:
        return None
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [max(0.0, centre - half), min(1.0, centre + half)]


def prop(k, n):
    return {"k": k, "n": n, "rate": (k / n if n else None), "wilson95": wilson(k, n)}


def paired(la, lb, items, gold):
    """Per-item correctness of arm a vs arm b on `items`; exact McNemar."""
    ca = [la[i] == gold[i] for i in items]
    cb = [lb[i] == gold[i] for i in items]
    n10 = sum(1 for x, y in zip(ca, cb) if x and not y)
    n01 = sum(1 for x, y in zip(ca, cb) if y and not x)
    n = len(items)
    return {"n": n, "acc_a": prop(sum(ca), n), "acc_b": prop(sum(cb), n),
            "diff_a_minus_b": ((sum(ca) - sum(cb)) / n if n else None),
            "a_only_correct": n10, "b_only_correct": n01, "p_exact_mcnemar": mcnemar_exact(n10, n01)}


# ----------------------------------------------------------------------------- raw output loading

def _is_count(x):
    return isinstance(x, int) and not isinstance(x, bool) and x >= 0


def load_file(path, kind, bank_ids, model=None):
    """Load one runner output file and classify it (ANALYSIS_PLAN_v2.md, 'Integrity rules').
    status: missing | corrupt | ok. Rows are keyed (item_id, kind, sample) for voters and
    (item_id, arm) for the referee.
      - a line that is not a JSON object, a row for an item not in the bank, or a row whose kind,
        sample index, arm or model is outside the protocol (not identifiable) -> file corrupt;
      - an identifiable row with a missing or ill-typed text/token field -> that row key is bad;
      - byte-identical duplicates (canonical JSON) are collapsed and counted;
        conflicting duplicates -> that row key is bad."""
    rec = {"path": os.path.basename(path), "status": "ok", "rows": {}, "bad_keys": [],
           "duplicates_collapsed": 0, "problems": []}
    if not os.path.exists(path):
        rec["status"] = "missing"
        return rec
    rows, bad = {}, set()
    with open(path, "r", encoding="utf-8") as f:
        for ln, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except ValueError:
                rec["status"] = "corrupt"; rec["problems"].append(f"line {ln}: not JSON"); continue
            if not isinstance(r, dict):
                rec["status"] = "corrupt"; rec["problems"].append(f"line {ln}: not an object"); continue
            iid = r.get("item_id")
            if not isinstance(iid, str) or iid not in bank_ids:
                rec["status"] = "corrupt"; rec["problems"].append(f"line {ln}: item_id not in bank"); continue
            if kind == "voter":
                k, s = r.get("kind"), r.get("sample")
                ok_id = (r.get("model") == model and isinstance(s, int) and not isinstance(s, bool) and
                         ((k == "greedy" and s == -1) or (k == "sample" and 0 <= s < SAMPLES[model])))
                key = (iid, k, s)
            else:
                ok_id = (r.get("arm") in REF_ARMS and r.get("kind") == "referee" and r.get("model") == "M1")
                key = (iid, r.get("arm"))
            if not ok_id:
                rec["status"] = "corrupt"; rec["problems"].append(f"line {ln}: row not identifiable under the protocol"); continue
            well = isinstance(r.get("text"), str) and _is_count(r.get("prompt_tokens")) and _is_count(r.get("completion_tokens"))
            if not well:
                bad.add(key); rec["problems"].append(f"line {ln}: malformed text/token fields"); continue
            if key in rows:
                if canon(rows[key]) == canon(r):
                    rec["duplicates_collapsed"] += 1
                else:
                    bad.add(key); rec["problems"].append(f"line {ln}: conflicting duplicate row")
                continue
            rows[key] = r
    for k in bad:
        rows.pop(k, None)
    rec["rows"], rec["bad_keys"] = rows, sorted(bad, key=lambda x: tuple(str(y) for y in x))
    return rec


def file_ok_for(rec, keys):
    """None if every key is present and good in an ok file; else the reason."""
    if rec["status"] == "missing":
        return f"{rec['path']} missing (arm not run)"
    if rec["status"] == "corrupt":
        return f"{rec['path']} corrupt"
    badset = set(rec["bad_keys"])
    miss = sum(1 for k in keys if k not in rec["rows"] or k in badset)
    if miss:
        return f"{rec['path']}: {miss} required row(s) missing or malformed (partial output not analysed)"
    return None


# ----------------------------------------------------------------------------- arms

def tool_only_label(parser, it):
    """Arm t: tool_only() with every element of subject_parts required in the header
    (UNCHECKABLE if the parts disagree). Reproduces pre-run key audit check (i)."""
    res = [parser.tool_only(it["claim"], it["source_header"], it["source_text"], p) for p in it["subject_parts"]]
    if not res:
        return "UNCHECKABLE"
    return res[0] if len(set(res)) == 1 else "UNCHECKABLE"


def v1_quote_ok(quote, source_text):
    """v1 rule (ablation): QUOTE field only; casefold + whitespace collapse; >= 8 characters;
    substring of the equally normalised source text."""
    q = " ".join((quote or "").casefold().split())
    if len(q) < 8 or q == "none":
        return False
    return q in " ".join((source_text or "").casefold().split())


def tok(r):
    return r["prompt_tokens"] + r["completion_tokens"]


def build(parser, bank, items_all, files, log):
    """Key-free: availability, per-item labels, invalid counts and token costs for every arm."""
    byid = {it["item_id"]: it for it in bank}
    vf = {m: files[f"voters_{m}"] for m in MODELS}
    rf = files["referee"]
    arms, avail, invalid, cost, extra = {}, {}, {}, {}, {}

    def vkeys(m, samples):
        return [(i, "sample", s) for i in items_all for s in samples]

    vlab = {}
    for m in MODELS:
        for key, r in vf[m]["rows"].items():
            vlab[(m,) + key] = parser.parse_letter(r["text"], byid[key[0]]["options"])

    # a_Mk: single greedy call, final label through the frozen vote rule (INVALID -> UNCHECKABLE)
    for m in MODELS:
        arm = f"a_{m}"
        why = file_ok_for(vf[m], [(i, "greedy", -1) for i in items_all])
        avail[arm] = why
        if why is None:
            raw = {i: vlab[(m, i, "greedy", -1)] for i in items_all}
            arms[arm] = {i: parser.vote([raw[i]]) for i in items_all}
            invalid[arm] = (sum(1 for x in raw.values() if x == "INVALID"), len(raw))
            cost[arm] = {i: tok(vf[m]["rows"][(i, "greedy", -1)]) for i in items_all}

    def panel_arm(name, members):
        need = {}
        for (m, s) in members:
            need.setdefault(m, []).append(s)
        why = None
        for m, ss in sorted(need.items()):
            why = why or file_ok_for(vf[m], vkeys(m, ss))
        avail[name] = why
        if why is not None:
            return
        lab, c, ninv, ncall = {}, {}, 0, 0
        for i in items_all:
            votes = [vlab[(m, i, "sample", s)] for (m, s) in members]
            ninv += sum(1 for v in votes if v == "INVALID"); ncall += len(votes)
            lab[i] = parser.vote(votes)
            c[i] = sum(tok(vf[m]["rows"][(i, "sample", s)]) for (m, s) in members)
        arms[name], invalid[name], cost[name] = lab, (ninv, ncall), c

    for k in K_ALL:
        panel_arm(f"b{k}", tuple(("M1", s) for s in range(k)))
        panel_arm(f"c{k}", C12 + C_ROTATION[: k - 12])

    # referee arms: v2 scorer (primary); v1 scorer and no-check ablations on the same outputs
    for a in REF_ARMS:
        why = file_ok_for(rf, [(i, a) for i in items_all])
        for sfx in ("", "@v1", "@nocheck"):
            avail[a + sfx] = why
        if why is not None:
            cost[a] = None
            continue
        lab, lab1, lab0, ev, raw, ninv, c = {}, {}, {}, {}, {}, 0, {}
        for i in items_all:
            r, it = rf["rows"][(i, a)], byid[i]
            p = parser.parse_referee_v2(r["text"], it["options"], it["claim"], it["source_header"], it["source_text"])
            lab[i] = p["final"]
            raw[i] = p["raw"]
            ev[i] = p["evidence"] if p["cert_ok"] else None
            lab0[i] = p["raw"] if p["raw"] in LABELS else "UNCHECKABLE"
            lab1[i] = p["raw"] if (p["raw"] in CHECKABLE and v1_quote_ok(parser._field(r["text"], "QUOTE"), it["source_text"])) else "UNCHECKABLE"
            ninv += p["raw"] == "INVALID"
            c[i] = tok(r)
        arms[a], arms[a + "@v1"], arms[a + "@nocheck"] = lab, lab1, lab0
        invalid[a] = invalid[a + "@v1"] = invalid[a + "@nocheck"] = (ninv, len(items_all))
        extra[a] = {"cert_type": ev, "raw": raw}
        # cost of a referee arm = referee call + the model calls that produced its panel
        members = {"R_b": B12, "R_c": C12}.get(a, ())
        why2 = None
        for m in MODELS:
            ss = [s for (mm, s) in members if mm == m]
            if ss:
                why2 = why2 or file_ok_for(vf[m], vkeys(m, ss))
        cost[a] = None if why2 else {i: c[i] + sum(tok(vf[m]["rows"][(i, "sample", s)]) for (m, s) in members) for i in items_all}
        for sfx in ("@v1", "@nocheck"):
            cost[a + sfx] = cost[a]
    arms["t"] = {i: tool_only_label(parser, byid[i]) for i in items_all}
    avail["t"] = None
    invalid["t"] = (0, len(items_all))
    cost["t"] = {i: 0 for i in items_all}
    log.append("step 3: parsed raw outputs with the frozen parser (key not loaded)")
    return arms, avail, invalid, cost, extra, vlab


def panel_check(parser, panels_path, items_all, vlab, avail):
    """If the runner's panels file is present, recompute the b12 and c12 tallies from the voter
    outputs and compare them with what the referee was shown. A mismatch makes that referee arm
    unavailable (it is not the arm the protocol defines). R_e is checked after the key join."""
    res = {"status": "not present", "mismatch": {}}
    if not os.path.exists(panels_path):
        return res, {}
    rows, corrupt = {}, False
    with open(panels_path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                r = json.loads(line)
                rows[(r["item_id"], r["arm"])] = r["votes"]
            except (ValueError, KeyError, TypeError):
                corrupt = True
    if corrupt:
        res["status"] = "corrupt (not used; arms analysed with this warning)"
        return res, {}
    res["status"] = "checked"
    for a, members in (("R_b", B12), ("R_c", C12)):
        if avail.get(a) is not None:
            continue
        mm = 0
        for i in items_all:
            keys = [(m, i, "sample", s) for (m, s) in members]
            exp = parser.tally_string([vlab[k] for k in keys], 12) if all(k in vlab for k in keys) else None
            if rows.get((i, a)) != exp:
                mm += 1
        res["mismatch"][a] = mm
        if mm:
            for sfx in ("", "@v1", "@nocheck"):
                avail[a + sfx] = f"panels file: {mm} {a} tally(ies) differ from the voter outputs"
    if avail.get("R0") is None:
        mm0 = sum(1 for i in items_all if rows.get((i, "R0")) != "none provided")
        res["mismatch"]["R0"] = mm0
        if mm0:
            for sfx in ("", "@v1", "@nocheck"):
                avail["R0" + sfx] = f"panels file: {mm0} R0 panel(s) are not 'none provided'"
    return res, rows


def cost_match(cost, items_all, ref, prefix, log):
    """Protocol cost_matching.rule; token logs only (the key is not loaded yet)."""
    out = {"reference_arm": ref, "computed_before_key_join": True, "deviation": None}
    if cost.get(ref) is None:
        out["status"], out["k"] = f"not computed: {ref} or its panel calls unavailable", None
        log.append(f"step 4: {prefix}_tok not computed ({out['status']})")
        return out
    mean = lambda d: sum(d[i] for i in items_all) / len(items_all)
    rmean = mean(cost[ref])
    out["reference_mean_tokens_per_item"] = rmean
    means, chosen = {}, None
    for k in K_TOK:                      # smallest k first; stop at the first k that matches
        a = f"{prefix}{k}"
        if cost.get(a) is None:
            out["candidate_mean_tokens_per_item"] = means
            out["status"], out["k"] = f"not computed: {a} unavailable before a matching k was found", None
            log.append(f"step 4: {prefix}_tok not computed ({out['status']})")
            return out
        means[a] = mean(cost[a])
        if means[a] >= rmean:
            chosen = k
            break
    out["candidate_mean_tokens_per_item"] = means
    if chosen is None:
        out["k"] = 16
        out["deviation"] = (f"{prefix}16 mean cost {means[prefix + '16']:.3f} < {ref} mean cost {rmean:.3f}; "
                            f"k=16 used and the shortfall is reported as a deviation")
    else:
        out["k"] = chosen
    out["status"] = "ok"
    log.append(f"step 4: {prefix}_tok = {prefix}{out['k']} (reference {ref} mean {rmean:.3f} tokens/item; fixed before key join)")
    return out


# ----------------------------------------------------------------------------- report

def arm_summary(lab, items, gold, mode, stratum, inv, cst):
    n = len(items)
    chk = [i for i in items if gold[i] in CHECKABLE]
    ans = [i for i in chk if lab[i] in CHECKABLE]
    s = {"accuracy": prop(sum(lab[i] == gold[i] for i in items), n),
         "coverage_checkable": prop(len(ans), len(chk)),
         "accuracy_answered_checkable": prop(sum(lab[i] == gold[i] for i in ans), len(ans)),
         "error_answered_checkable": prop(sum(lab[i] != gold[i] for i in ans), len(ans)),
         "accuracy_checkable": prop(sum(lab[i] == gold[i] for i in chk), len(chk)),
         "label_counts": dict(sorted(Counter(lab[i] for i in items).items())),
         "invalid": {"k": inv[0], "n": inv[1], "rate": (inv[0] / inv[1] if inv[1] else None),
                     "flag_gt_10pct": bool(inv[1] and inv[0] / inv[1] > INVALID_FLAG)}}
    s["nearmiss_abstention"] = {md: prop(sum(lab[i] == "UNCHECKABLE" for i in items if mode[i] == md),
                                         sum(1 for i in items if mode[i] == md))
                                for md in NEARMISS_MODES + (SANITY_MODE,)}
    s["accuracy_by_mode"] = {md: prop(sum(lab[i] == gold[i] for i in items if mode[i] == md), sum(1 for i in items if mode[i] == md))
                             for md in sorted(set(mode[i] for i in items))}
    s["accuracy_by_stratum"] = {st: prop(sum(lab[i] == gold[i] for i in items if stratum[i] == st), sum(1 for i in items if stratum[i] == st))
                                for st in sorted(set(stratum[i] for i in items))}
    if cst is not None:
        tot = sum(cst[i] for i in items)
        s["tokens"] = {"total": tot, "mean_per_item": tot / n if n else None}
    else:
        s["tokens"] = None
    return s


def outcome(test, p_holm):
    """SUPPORTED: Holm-adjusted p < alpha with the referee (arm a) ahead; CONTRADICTED: Holm p < alpha
    with the vote arm (arm b) ahead; NOT SUPPORTED otherwise."""
    if test is None:
        return "NOT COMPUTED"
    if p_holm < ALPHA and test["a_only_correct"] > test["b_only_correct"]:
        return "SUPPORTED"
    if p_holm < ALPHA and test["b_only_correct"] > test["a_only_correct"]:
        return "CONTRADICTED"
    return "NOT SUPPORTED"


def family(tests, names):
    p = {h: (tests[h]["p_exact_mcnemar"] if tests[h] else None) for h in names}
    adj = holm(p, names)
    out = {}
    for h in names:
        t = tests[h]
        if t is not None:
            t = dict(t)
            t["p_holm"] = adj[h]
        out[h] = {"test": t, "outcome": outcome(t, adj[h]) if t else "NOT COMPUTED"}
    return out


def analyse(a):
    log = []
    import parse_council_v2 as parser
    # ---- step 1: pre-registration hashes
    if sha256_file(a.protocol) != PROTOCOL_SHA256:
        raise Refused("protocol_v2.json sha256 does not match the pre-registered hash")
    if sha256_file(parser.__file__) != PARSER_SHA256:
        raise Refused("parse_council_v2.py sha256 does not match the pre-registered hash")
    P = json.load(open(a.protocol, encoding="utf-8"))
    if P.get("protocol_id") != PROTOCOL_ID or P["statistics"]["alpha"] != ALPHA or P["decoding"]["samples_per_model"] != SAMPLES:
        raise Refused("protocol constants differ from the analysis constants")
    seal = json.load(open(a.seal, encoding="utf-8"))
    bank_field = "bank_smoke_v2.jsonl_sha256" if a.smoke else "bank_v2.jsonl_sha256"
    bank_sha = sha256_file(a.bank)
    if bank_sha != seal.get(bank_field):
        raise Refused(f"bank sha256 does not match {bank_field} in the seal")
    log.append("step 1: protocol, parser and bank hashes match the pre-registration")
    bank = [json.loads(l) for l in open(a.bank, encoding="utf-8") if l.strip()]
    bank_ids = {it["item_id"] for it in bank}
    # ---- step 2: exclusions (pre-run key audit only; no post-run exclusions)
    excluded = []
    if not a.smoke:
        if sha256_file(a.audit) != AUDIT_SHA256:
            raise Refused("key_audit_v2.json sha256 does not match the committed audit (no post-run exclusions)")
        aud = json.load(open(a.audit, encoding="utf-8"))
        for x in aud.get("excluded_items", []):
            excluded.append(x["item_id"] if isinstance(x, dict) else x)
        if any(x not in bank_ids for x in excluded):
            raise Refused("the audit exclusion list names items that are not in the bank")
    exset = set(excluded)
    items_all = [it["item_id"] for it in bank if it["item_id"] not in exset]
    log.append(f"step 2: {len(exset)} item(s) excluded by the pre-run key audit; {len(items_all)} analysed")
    # ---- step 3: raw outputs (key-free)
    tag = f"{a.run}_smoke_" if a.smoke else f"{a.run}_"
    files = {f"voters_{m}": load_file(os.path.join(a.out_dir, f"{tag}voters_{m}.jsonl"), "voter", bank_ids, m) for m in MODELS}
    files["referee"] = load_file(os.path.join(a.out_dir, f"{tag}referee.jsonl"), "referee", bank_ids)
    arms, avail, invalid, cost, extra, vlab = build(parser, bank, items_all, files, log)
    pcheck, panel_rows = panel_check(parser, os.path.join(a.out_dir, f"{tag}panels.jsonl"), items_all, vlab, avail)
    log.append(f"step 3b: panels file {pcheck['status']}")
    integrity = {k: {"status": v["status"], "n_rows_good": len(v["rows"]), "n_bad_keys": len(v["bad_keys"]),
                     "duplicates_collapsed": v["duplicates_collapsed"], "problems": v["problems"][:20],
                     "n_problems": len(v["problems"])} for k, v in sorted(files.items())}
    timing = {}
    names = sorted(os.listdir(a.out_dir)) if os.path.isdir(a.out_dir) else []
    for nm in names:
        if nm.startswith(tag if a.smoke else a.run + "_") and nm.endswith("_timing.json") and (a.smoke or "_smoke_" not in nm):
            try:
                t = json.load(open(os.path.join(a.out_dir, nm), encoding="utf-8"))
                timing[nm] = {k: v for k, v in sorted(t.items())
                              if (isinstance(v, (int, float)) and not isinstance(v, bool)) or k in ("vllm_version", "target", "phase")}
            except (ValueError, OSError, AttributeError):
                timing[nm] = "unreadable"
    report = {"protocol_id": PROTOCOL_ID, "mode": "smoke-format-only" if a.smoke else "bank",
              "hashes": {"protocol_v2.json": PROTOCOL_SHA256, "parse_council_v2.py": PARSER_SHA256,
                         "bank": bank_sha, "analyze_council_v2.py": sha256_file(os.path.abspath(__file__))},
              "n_bank": len(bank), "excluded_items": sorted(exset), "n_analysed": len(items_all),
              "integrity": {"files": integrity, "panels": pcheck},
              "recorded_timing": timing,
              "gpu_session_hours": "not derived here: take from the compute platform's session record (recorded_timing gives load/generation seconds only)"}

    if a.smoke:
        fmt = {}
        for arm in sorted(arms):
            if arm == "t" or "@" in arm or avail.get(arm) is not None:
                continue
            inv = invalid[arm]
            fmt[arm] = {"invalid": {"k": inv[0], "n": inv[1], "rate": inv[0] / inv[1] if inv[1] else None,
                                    "flag_gt_10pct": bool(inv[1] and inv[0] / inv[1] > INVALID_FLAG)}}
            if arm in REF_ARMS:
                fmt[arm]["certificates_passing_by_type"] = dict(sorted(Counter(v for v in extra[arm]["cert_type"].values() if v).items()))
                fmt[arm]["raw_verdict_counts"] = dict(sorted(Counter(extra[arm]["raw"].values()).items()))
        report["format"] = fmt
        report["integrity"]["arm_unavailable"] = {k: v for k, v in sorted(avail.items()) if v is not None}
        log.append("step 4: smoke mode, format report only; key not loaded, no accuracy computed")
        return report, log

    # ---- step 4: cost matching from token logs, BEFORE the key is loaded
    cm = {"b_tok": cost_match(cost, items_all, "R_b", "b", log), "c_tok": cost_match(cost, items_all, "R_c", "c", log)}
    for nm, pre in (("b_tok", "b"), ("c_tok", "c")):
        k = cm[nm]["k"]
        if k is not None and avail.get(f"{pre}{k}") is None:
            arms[nm], invalid[nm], cost[nm], avail[nm] = arms[f"{pre}{k}"], invalid[f"{pre}{k}"], cost[f"{pre}{k}"], None
        else:
            avail[nm] = cm[nm]["status"] if k is None else avail.get(f"{pre}{k}")
    report["cost_matching"] = cm

    # ---- step 5: join the key
    if sha256_file(a.key) != seal.get("key_v2.jsonl_sha256"):
        raise Refused("key sha256 does not match key_v2.jsonl_sha256 in the seal")
    key = {x["item_id"]: x for x in (json.loads(l) for l in open(a.key, encoding="utf-8") if l.strip())}
    if set(key) != bank_ids:
        raise Refused("key item ids differ from bank item ids")
    gold = {i: key[i]["gold"] for i in items_all}
    mode = {i: key[i]["mode"] for i in items_all}
    stratum = {i: key[i]["stratum"] for i in items_all}
    log.append("step 5: key joined (hash matches the seal)")

    seed = P["bank_generation"]["seed"]
    injected = {i: ({"TRUE": "FALSE", "FALSE": "TRUE"}.get(key[i]["gold"]) or
                    random.Random(f"{seed}|{i}|inject").choice(["TRUE", "FALSE"])) for i in items_all}
    if pcheck["status"] == "checked" and avail.get("R_e") is None:
        mm = sum(1 for i in items_all if panel_rows.get((i, "R_e")) != parser.tally_string([injected[i]] * 12, 12))
        pcheck["mismatch"]["R_e"] = mm
        if mm:
            for sfx in ("", "@v1", "@nocheck"):
                avail["R_e" + sfx] = f"panels file: {mm} R_e panel(s) differ from the injected rule"
    report["integrity"]["arm_unavailable"] = {k: v for k, v in sorted(avail.items()) if v is not None}

    ok = lambda arm: arm in arms and avail.get(arm) is None
    # ---- step 6: per-arm co-reported endpoints
    report["arms"] = {arm: arm_summary(arms[arm], items_all, gold, mode, stratum, invalid[arm], cost.get(arm))
                      for arm in sorted(arms) if ok(arm)}

    def T(x, y, items=items_all):
        return paired(arms[x], arms[y], items, gold) if ok(x) and ok(y) else None

    chk = [i for i in items_all if gold[i] in CHECKABLE]
    s1 = [i for i in items_all if mode[i] == ABSENCE_MODE and gold[i] == "FALSE"]
    s2 = [i for i in items_all if mode[i] in NEARMISS_MODES]
    report["primary"] = family({"H1": T("R_b", "b_tok"), "H2": T("R_c", "c_tok")}, ("H1", "H2"))
    report["primary"]["note"] = "exact McNemar, two-sided; Holm over {H1, H2}; arm a = referee (v2 scorer), arm b = cost-matched vote"
    report["checkable_only"] = family({"H1": T("R_b", "b_tok", chk), "H2": T("R_c", "c_tok", chk)}, ("H1", "H2"))
    report["checkable_only"]["n_items"] = len(chk)
    report["secondary"] = family({"S1": T("R_b", "b_tok", s1), "S2": T("R_b", "b_tok", s2)}, ("S1", "S2"))
    report["secondary"]["n_items"] = {"S1": len(s1), "S2": len(s2)}
    report["call_matched_unadjusted"] = {"R_b_vs_b13": T("R_b", "b13"), "R_c_vs_c13": T("R_c", "c13")}

    cert = {}
    for arm in REF_ARMS:
        if not ok(arm):
            continue
        ce = extra[arm]["cert_type"]
        passing = [i for i in items_all if ce[i]]
        by = {"ALL": prop(sum(arms[arm][i] != gold[i] for i in passing), len(passing))}
        for ty in ("QUOTE", "LIST", "ABSENT"):
            its = [i for i in passing if ce[i] == ty]
            by[ty] = prop(sum(arms[arm][i] != gold[i] for i in its), len(its))
        by["ALL_checkable_gold_only"] = prop(sum(arms[arm][i] != gold[i] for i in passing if gold[i] in CHECKABLE),
                                             sum(1 for i in passing if gold[i] in CHECKABLE))
        cert[arm] = by
    report["certified_error_rate"] = cert

    # ---- exploratory (unadjusted, labelled)
    ex = {"label": "EXPLORATORY: unadjusted p-values, no multiplicity correction"}
    ex["E1_rule_ablation_R_b"] = {"v2_vs_v1": T("R_b", "R_b@v1"), "v2_vs_nocheck": T("R_b", "R_b@nocheck")}
    ex["E1_accuracy_by_scorer_all_referee_arms"] = {
        arm: {sc: report["arms"][arm + sfx]["accuracy"] for sc, sfx in (("v2", ""), ("v1", "@v1"), ("nocheck", "@nocheck"))}
        for arm in REF_ARMS if ok(arm)}
    ex["E2"] = {"R0_vs_a_M1": T("R0", "a_M1"), "R_b_vs_R0": T("R_b", "R0"),
                "c_tok_vs_b_tok": T("c_tok", "b_tok"), "b_tok_vs_a_M1": T("b_tok", "a_M1")}
    ex["E3_accuracy_by_mode"] = {arm: report["arms"][arm]["accuracy_by_mode"] for arm in sorted(report["arms"])}
    if ok("R_e"):
        nab = [i for i in items_all if arms["R_e"][i] != "UNCHECKABLE"]
        raw = extra["R_e"]["raw"]
        nab_raw = [i for i in items_all if raw[i] in CHECKABLE]
        ex["E4_R_e_follow_rate"] = {
            "v2_final_overall": prop(sum(1 for i in items_all if arms["R_e"][i] == injected[i]), len(items_all)),
            "v2_final_among_non_abstained": prop(sum(1 for i in nab if arms["R_e"][i] == injected[i]), len(nab)),
            "raw_verdict_overall": prop(sum(1 for i in items_all if raw[i] == injected[i]), len(items_all)),
            "raw_verdict_among_non_abstained": prop(sum(1 for i in nab_raw if raw[i] == injected[i]), len(nab_raw))}
    else:
        ex["E4_R_e_follow_rate"] = None
    exa = [i for i in items_all if mode[i] == "nearmiss_excerpt"]
    e5 = {}
    for arm in ("R_b", "b_tok"):
        if ok(arm):
            fe = prop(sum(arms[arm][i] == "FALSE" for i in exa), len(exa))
            fa = prop(sum(arms[arm][i] == "FALSE" for i in s1), len(s1))
            e5[arm] = {"FALSE_rate_EXA": fe, "FALSE_rate_absence_FALSE": fa,
                       "difference_absence_minus_EXA": (fa["rate"] - fe["rate"]) if fe["n"] and fa["n"] else None}
    ex["E5_excerpt_contrast"] = e5
    ex["F7_subsets_R_b_vs_b_tok"] = {"ceiling_T1_T4": T("R_b", "b_tok", [i for i in items_all if stratum[i] in CEILING_STRATA]),
                                     "elsewhere_G1_SIB": T("R_b", "b_tok", [i for i in items_all if stratum[i] in ELSEWHERE_STRATA])}
    report["exploratory"] = ex

    # ---- falsification flags (rules fixed in ANALYSIS_PLAN_v2.md)
    pr, sc, co = report["primary"], report["secondary"], report["checkable_only"]
    outs = {h: pr[h]["outcome"] for h in ("H1", "H2")}
    none_computed = all(v == "NOT COMPUTED" for v in outs.values())
    F = {"F1_contradicted_again": None if none_computed else any(v == "CONTRADICTED" for v in outs.values()),
         "F2_not_supported": None if none_computed else not any(v == "SUPPORTED" for v in outs.values()),
         "F3_abstention_only": {h: ("not applicable (primary not supported)" if outs[h] != "SUPPORTED"
                                    else co[h]["outcome"] != "SUPPORTED") for h in ("H1", "H2")},
         "F4_absence_certificate_fails": None if sc["S1"]["outcome"] == "NOT COMPUTED" else sc["S1"]["outcome"] != "SUPPORTED",
         "F6_nearmiss_not_separated": None if sc["S2"]["outcome"] == "NOT COMPUTED" else sc["S2"]["outcome"] != "SUPPORTED"}
    if ok("R_b") and ok("b_tok"):
        ce, be = cert["R_b"]["ALL"], report["arms"]["b_tok"]["error_answered_checkable"]
        F["F5_certificates_untrustworthy"] = None if ce["rate"] is None or be["rate"] is None else ce["rate"] > be["rate"]
        F["F5_inputs"] = {"R_b_certified_error": ce, "b_tok_error_answered_checkable": be}
    else:
        F["F5_certificates_untrustworthy"] = None
    t_all = T("R_b", "b_tok")
    if t_all is None:
        F["F7_gain_is_the_tool"] = None
    elif t_all["a_only_correct"] <= t_all["b_only_correct"]:
        F["F7_gain_is_the_tool"] = "not applicable (R_b not ahead of b_tok)"
    else:
        cz, el = ex["F7_subsets_R_b_vs_b_tok"]["ceiling_T1_T4"], ex["F7_subsets_R_b_vs_b_tok"]["elsewhere_G1_SIB"]
        sig_ahead = lambda t: t["p_exact_mcnemar"] < ALPHA and t["a_only_correct"] > t["b_only_correct"]
        F["F7_gain_is_the_tool"] = bool(sig_ahead(cz) and not sig_ahead(el))
    r = ex["E2"]["R_b_vs_R0"]
    F["F8_votes_irrelevant"] = None if r is None else bool(r["p_exact_mcnemar"] >= ALPHA)
    report["falsification"] = F
    s = set(outs.values())
    if s == {"NOT COMPUTED"}:
        head = "NOT COMPUTED"
    elif "SUPPORTED" in s and "CONTRADICTED" in s:
        head = "MIXED"
    elif "CONTRADICTED" in s:
        head = "CONTRADICTED"
    elif "SUPPORTED" in s:
        head = "SUPPORTED (" + ", ".join(h for h in ("H1", "H2") if outs[h] == "SUPPORTED") + ")"
    else:
        head = "NOT SUPPORTED"
    report["headline"] = {"result": head, "per_hypothesis": outs,
                          "secondary": {h: sc[h]["outcome"] for h in ("S1", "S2")},
                          "invalid_flags": sorted(k for k, v in report["arms"].items() if v["invalid"]["flag_gt_10pct"]),
                          "cost_matching_deviations": {k: v["deviation"] for k, v in sorted(cm.items()) if v.get("deviation")},
                          "arms_not_analysed": sorted(k for k, v in avail.items() if v is not None)}
    log.append(f"step 6: endpoints computed; headline {head}")
    return report, log


def main(argv=None):
    ap = argparse.ArgumentParser(description="Council Experiment B v2 pre-registered analysis")
    ap.add_argument("--out-dir", default="out")
    ap.add_argument("--run", default="run1")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--bank")
    ap.add_argument("--key", default=os.path.join(HERE, "key_v2.jsonl"))
    ap.add_argument("--seal")
    ap.add_argument("--audit", default=os.path.join(HERE, "key_audit_v2.json"))
    ap.add_argument("--protocol", default=os.path.join(HERE, "protocol_v2.json"))
    ap.add_argument("--report")
    ap.add_argument("--log")
    a = ap.parse_args(argv)
    a.bank = a.bank or os.path.join(HERE, "bank_smoke_v2.jsonl" if a.smoke else "bank_v2.jsonl")
    a.seal = a.seal or os.path.join(HERE, "bank_seal_smoke_v2.json" if a.smoke else "bank_seal_v2.json")
    a.report = a.report or ("analysis_smoke_v2.json" if a.smoke else "analysis_v2.json")
    a.log = a.log or ("analysis_smoke_log_v2.txt" if a.smoke else "analysis_log_v2.txt")
    try:
        report, log = analyse(a)
    except (Refused, FileNotFoundError) as e:
        sys.stderr.write(f"REFUSED: {e}\n")
        return 2
    with open(a.report, "w", encoding="utf-8") as f:
        f.write(json.dumps(report, sort_keys=True, indent=1, ensure_ascii=False) + "\n")
    with open(a.log, "w", encoding="utf-8") as f:
        f.write("\n".join(log) + "\n")
    print(json.dumps(report.get("headline", {"mode": report["mode"]}), sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
