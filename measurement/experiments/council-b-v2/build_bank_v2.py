"""Council Experiment B v2: deterministic, seeded bank builder.

Protocol: councilof-ai/council-b/2026-12-02/v2 (protocol_v2.json, section bank_generation).
Inputs (read-only): corpus-v3 registry.jsonl + provisions/*.jsonl at councilof-ai master
b88b88a40f95c86debc03957be87ca06565bdb5c, and the /api/gspc board snapshot of 2026-11-24
(sha256 898b62ecce679302faaef378ee72f9d8f444be829fd3ab3d764be8d1cea62c5c).

Outputs: bank_v2.jsonl (what models see: no gold), key_v2.jsonl (gold, stratum, provenance),
bank_seal_v2.json (hashes and counts only; safe to commit).
--dry-run reports candidate-pool sizes per stratum and writes no items.
--smoke builds a disjoint 24-item parser smoke set with seed+1 (never part of the bank).

Usage:
  python build_bank_v2.py --corpus src --board gspc_snapshot.json --out bank_out [--dry-run|--smoke]
"""
import argparse, glob, hashlib, json, os, random, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parse_council_v2 import norm, has_span, MARKER_RE  # noqa: E402

SEED = 20261202
BOARD_SHA = "898b62ecce679302faaef378ee72f9d8f444be829fd3ab3d764be8d1cea62c5c"
BAD_LICENCE = ["unknown", "not verified", "owner decision", "confirm", "restricted",
               "rights reserved", "not frozen", "by inference"]
LABELS = ("TRUE", "FALSE", "UNCHECKABLE")
UNIT_RE = re.compile(r"(?<![\d.,])(\d{1,4})\s+(days?|months?|years?|hours?|weeks?|per cent|percent)\b|(?<![\d.,])(\d{1,3})\s?(%)")
XREF_RE = re.compile(r"\b(Article|Section|section|paragraph|Paragraph)\s+(\d{1,3})\b")
PLURAL_RE = re.compile(r"(?i)\b(articles|sections|paragraphs|subsections)\b")
WORD_RE = re.compile(r"\b[A-Za-z]{9,}\b")
NUMWORDS = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
            "sixteen seventeen eighteen nineteen twenty").split()
TENS = {30: "thirty", 40: "forty", 50: "fifty", 60: "sixty", 70: "seventy", 80: "eighty", 90: "ninety"}
COMPLETE = "[COMPLETE TEXT]"
WITHHELD_TEXT = "[Text of this provision is not available in the published corpus.]"

# Target composition (protocol_v2.json bank_generation.composition); N = 840.
COMPOSITION = {
    "T1_TRUE": 90, "T1_FALSE": 110, "T2_TRUE": 45, "T2_FALSE": 55, "T3_TRUE": 45, "T3_FALSE": 55,
    "T4_TRUE": 30, "T4_FALSE": 50, "EXP_TRUE": 60, "G1_TRUE": 58, "G1_FALSE": 58,
    "EXA_UNCHECKABLE": 60, "SIB_UNCHECKABLE": 70, "BDO_UNCHECKABLE": 36, "WH_UNCHECKABLE": 18,
}
SMOKE_COMPOSITION = {"T1_TRUE": 2, "T1_FALSE": 2, "T2_FALSE": 2, "T3_TRUE": 2, "T3_FALSE": 2, "T4_FALSE": 2,
                     "EXP_TRUE": 2, "G1_TRUE": 2, "G1_FALSE": 2, "EXA_UNCHECKABLE": 2,
                     "SIB_UNCHECKABLE": 2, "BDO_UNCHECKABLE": 1, "WH_UNCHECKABLE": 1}
MODE = {"T1_TRUE": "presence", "T2_TRUE": "presence", "T3_TRUE": "presence_count", "T4_TRUE": "presence",
        "T1_FALSE": "absence", "T2_FALSE": "absence", "T3_FALSE": "absence", "T4_FALSE": "absence",
        "EXP_TRUE": "excerpt_presence", "G1_TRUE": "board_value", "G1_FALSE": "board_contradiction",
        "EXA_UNCHECKABLE": "nearmiss_excerpt", "SIB_UNCHECKABLE": "nearmiss_sibling",
        "BDO_UNCHECKABLE": "nearmiss_board_field", "WH_UNCHECKABLE": "sanity_withheld"}


def sha256_file(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def number_word(n):
    if n < len(NUMWORDS):
        return NUMWORDS[n]
    return TENS.get(n, "")


def standalone_number(n, text):
    return re.search(rf"(?<![\d.,]){n}(?![\d])", text) is not None or \
        (number_word(n) and re.search(rf"(?i)\b{number_word(n)}\b", text) is not None)


def load_corpus(d):
    reg = [json.loads(l) for l in open(os.path.join(d, "registry.jsonl"))]
    inst = {r["instrument_id"]: r for r in reg if r.get("language") == "en" and r.get("text_licence") is not None
            and not any(b in str(r["text_licence"]).casefold() for b in BAD_LICENCE)}
    allprov = []
    for f in sorted(glob.glob(os.path.join(d, "provisions", "*.jsonl"))):
        allprov += [json.loads(l) for l in open(f)]
    elig = sorted([p for p in allprov if p["instrument_id"] in inst and p.get("text") and 300 <= len(p["text"]) <= 3000],
                  key=lambda p: p["provision_id"])
    files = {os.path.relpath(f, d): sha256_file(f) for f in
             [os.path.join(d, "registry.jsonl")] + sorted(glob.glob(os.path.join(d, "provisions", "*.jsonl")))}
    return inst, allprov, elig, files


def header(inst, p, tag):
    return f"Instrument: {inst['name']} ({inst['instrument_id']}) | Provision: {p['label']} ({p['provision_id']}) | {tag}"


def subject(inst, p):
    return f"{p['label']} of {inst['name']}"


# ---------------- candidate generators (pure functions of the provision text) ----------------
def t1_cands(p):
    """(target, is_true) pairs. TRUE: an '<N> <unit>' expression in the text. FALSE: N' perturbed, N' not a
    standalone number or number word anywhere in the text."""
    out_t, out_f = [], []
    txt = p["text"]
    for m in UNIT_RE.finditer(txt):
        if m.group(1):
            n, unit = int(m.group(1)), m.group(2)
            tgt = f"{n} {unit}"
        else:
            n, unit = int(m.group(3)), "%"
            tgt = f"{n}%"
        out_t.append((tgt, n, unit))
    return out_t


def t1_false_target(n, unit, txt, rng):
    opts = sorted({n + k for k in range(1, 6)} | {2 * n} | ({round(n / 2)} if n >= 4 else set()))
    opts = [x for x in opts if x > 0 and not standalone_number(x, txt)]
    if not opts:
        return None
    x = rng.choice(opts)
    return f"{x}%" if unit == "%" else f"{x} {unit}"


def t2_true(p):
    return sorted({f"{m.group(1).capitalize()} {m.group(2)}" for m in XREF_RE.finditer(p["text"])})


def t2_false(p, rng):
    """FALSE cross-reference: excluded if the text has plural/range keywords (v1 erratum class);
    the number must not occur as a standalone number anywhere."""
    txt = p["text"]
    if PLURAL_RE.search(txt) or re.search(r"\d\s*(to|-|\u2013|and|or)\s*\d", txt):
        return None
    kws = sorted({m.group(1).capitalize() for m in XREF_RE.finditer(txt)})
    if not kws:
        return None
    kw = rng.choice(kws)
    nums = [k for k in range(1, 61) if not standalone_number(k, txt)]
    return f"{kw} {rng.choice(nums)}" if nums else None


def t3_markers(p):
    ms = sorted({int(x) for x in re.findall(r"(?:^|\s)\((\d{1,2})\)", p["text"])})
    if len(ms) >= 2 and ms == list(range(1, ms[-1] + 1)):
        return ms[-1]
    return None


def t4_words(p, sib_texts):
    have = {w.lower() for w in WORD_RE.findall(p["text"])}
    ntext = p["text"].lower()
    false = sorted({w.lower() for t in sib_texts for w in WORD_RE.findall(t)} - have)
    false = [w for w in false if w[:7] not in ntext]
    return sorted(have), false


def claim_text(kind, subj, tgt, k=None):
    if kind == "T1":
        return f"{subj} refers to a period or amount of \u00ab{tgt}\u00bb."
    if kind == "T2":
        return f"{subj} refers to \u00ab{tgt}\u00bb."
    if kind == "T3":
        return f"{subj} contains at least {k} numbered paragraphs, i.e. paragraphs (1) to \u00ab({k})\u00bb."
    if kind == "T4":
        return f"{subj} uses the word \u00ab{tgt}\u00bb."
    raise ValueError(kind)


def cut_before(text, pos, rng, min_len=150):
    """Prefix ending at whitespace strictly before pos (target first occurrence), length >= min_len."""
    hi = pos - 1
    if hi < min_len:
        return None
    ws = [m.start() for m in re.finditer(r"\s", text[:hi]) if m.start() >= min_len]
    return text[:rng.choice(ws)].rstrip() if ws else None


def cut_after(text, end, rng):
    """Prefix ending at whitespace after end (target included), at most 75% of the text."""
    lim = int(0.75 * len(text))
    ws = [m.start() for m in re.finditer(r"\s", text) if end + 1 <= m.start() <= lim]
    return text[:rng.choice(ws)].rstrip() if ws else None


def first_pos(tgt, text):
    nt, ns = norm(tgt), norm(text)
    i = f" {ns} ".find(f" {nt} ")
    if i < 0:
        return None
    # map back approximately: search raw text case-insensitively for the target string
    m = re.search(re.escape(tgt), text, re.I)
    return (m.start(), m.end()) if m else None


# ---------------- board ----------------
def board_axes(snap):
    out = []
    for a in snap["axes"]:
        mde = a.get("mde")
        out.append({"axis": a.get("axis"), "family": a.get("family"), "kind": a.get("kind"), "status": a.get("status"),
                    "n": a.get("n"), "separation": a.get("separation"), "fleet_mean": a.get("fleet_mean"),
                    "separation_p": a.get("separation_p"),
                    "mde": mde.get("value") if isinstance(mde, dict) else mde, "distinct_items": a.get("distinct_items")})
    return [x for x in out if x["axis"]]


def card(ax, drop=None):
    keys = ["axis", "family", "kind", "status", "n", "separation", "fleet_mean", "separation_p", "mde", "distinct_items"]
    return " | ".join(f"{k}: {ax[k]}" for k in keys if k != drop and ax.get(k) is not None)


def board_header(axname):
    return (f"Source: councilof.ai /api/gspc snapshot (sha256 {BOARD_SHA[:16]}\u2026) | axis card: {axname} | "
            f"[EXCERPT: selected fields of the axis record]")


def g1_items(axes, rng, n_true, n_false, states):
    cands = []
    for ax in axes:
        nm = ax["axis"]
        if isinstance(ax["n"], int) and ax["n"] >= 5:
            n = ax["n"]
            d = max(1, round(n * rng.uniform(0.05, 0.3)))
            cands.append(("n", True, nm, f"On the board, the {nm} axis has an n greater than {n - d}.", {"n": n, "t": n - d}))
            cands.append(("n", False, nm, f"On the board, the {nm} axis has an n greater than {n + d}.", {"n": n, "t": n + d}))
        if isinstance(ax["fleet_mean"], (int, float)):
            fm = float(ax["fleet_mean"])
            d = round(rng.uniform(0.02, 0.1), 2)
            if fm - d > 0:
                cands.append(("fm", True, nm, f"On the board, the fleet_mean for the {nm} axis is above {fm - d:.2f}.", {"fleet_mean": fm, "t": round(fm - d, 2)}))
            cands.append(("fm", False, nm, f"On the board, the fleet_mean for the {nm} axis is above {fm + d:.2f}.", {"fleet_mean": fm, "t": round(fm + d, 2)}))
        if ax["separation"]:
            other = [s for s in states if s != ax["separation"]]
            cands.append(("sep", True, nm, f"On the board, the separation state recorded for the {nm} axis is \u00ab{ax['separation']}\u00bb.", {"sep": ax["separation"]}))
            if other:
                o = rng.choice(other)
                cands.append(("sep", False, nm, f"On the board, the separation state recorded for the {nm} axis is \u00ab{o}\u00bb.", {"sep": ax["separation"], "claimed": o}))
    tr = [c for c in cands if c[1]]
    fa = [c for c in cands if not c[1]]
    rng.shuffle(tr); rng.shuffle(fa)
    return tr[:n_true], fa[:n_false], len(tr), len(fa)


# ---------------- main build ----------------
def build(args, comp, seed):
    rng = random.Random(seed)
    inst, allprov, elig, files = load_corpus(args.corpus)
    snap_sha = sha256_file(args.board)
    assert snap_sha == BOARD_SHA, f"board snapshot sha mismatch {snap_sha}"
    snap = json.load(open(args.board))
    by_inst = {}
    for p in elig:
        by_inst.setdefault(p["instrument_id"], []).append(p)
    used = set()          # (provision_id) used once per bank, except SIB uses two
    items, pools = [], {}

    def add(stratum, gold, claim, hdr, text, prov, detail, subj_parts):
        items.append({"stratum": stratum, "gold": gold, "mode": MODE[stratum], "claim": claim, "source_header": hdr,
                      "source_text": text, "provenance": prov, "detail": detail, "subject_parts": subj_parts})

    order = list(elig)
    rng.shuffle(order)
    # --- T1..T4 complete-text, and EXP / EXA excerpt items, drawn from disjoint provisions ---
    need = {k: v for k, v in comp.items()}
    cnt = {k: 0 for k in comp}
    pool_counts = {k: 0 for k in comp}
    for p in order:
        pi = inst[p["instrument_id"]]
        subj = subject(pi, p)
        txt = p["text"]
        sib_texts = [q["text"] for q in by_inst[p["instrument_id"]] if q["provision_id"] != p["provision_id"]]
        opts = []
        t1 = t1_cands(p)
        if t1:
            tgt, n, unit = rng.choice(t1)
            opts.append(("T1_TRUE", "T1", tgt, True))
            ft = t1_false_target(n, unit, txt, rng)
            if ft:
                opts.append(("T1_FALSE", "T1", ft, False))
        t2 = t2_true(p)
        if t2:
            opts.append(("T2_TRUE", "T2", rng.choice(t2), True))
        f2 = t2_false(p, rng)
        if f2:
            opts.append(("T2_FALSE", "T2", f2, False))
        k3 = t3_markers(p)
        if k3:
            opts.append(("T3_TRUE", "T3", rng.choice([k3, k3 - 1]) if k3 >= 3 else k3, True))
            kf = rng.choice([k3 + 1, k3 + 2, k3 + 3])
            if f"({kf})" not in txt:
                opts.append(("T3_FALSE", "T3", kf, False))
        w_t, w_f = t4_words(p, sib_texts)
        if w_t:
            opts.append(("T4_TRUE", "T4", rng.choice(w_t), True))
        if w_f:
            opts.append(("T4_FALSE", "T4", rng.choice(w_f), False))
        # excerpt variants (presence types only; T3 excluded)
        ex = []
        for st, kind, tgt, tv in opts:
            if kind in ("T1", "T2", "T4") and tv:
                fp = first_pos(tgt, txt)
                if fp:
                    a = cut_after(txt, fp[1], rng)
                    if a and has_span(norm(tgt), norm(a)):
                        ex.append(("EXP_TRUE", kind, tgt, a, {"target_in_full_text": True}))
                    b = cut_before(txt, fp[0], rng)
                    if b and not has_span(norm(tgt), norm(b)):
                        ex.append(("EXA_UNCHECKABLE", kind, tgt, b, {"target_in_full_text": True}))
            if kind in ("T1", "T2", "T4") and not tv:
                lim = int(0.75 * len(txt))
                ws = [m.start() for m in re.finditer(r"\s", txt) if 150 <= m.start() <= lim]
                if ws:
                    ex.append(("EXA_UNCHECKABLE", kind, tgt, txt[:rng.choice(ws)].rstrip(), {"target_in_full_text": False}))
        for o in opts + ex:
            pool_counts[o[0]] = pool_counts.get(o[0], 0) + 1
        # allocation: the stratum furthest from its quota (fraction filled) among available options
        avail = [(cnt[o[0]] / need[o[0]], i, "c", o) for i, o in enumerate(opts) if o[0] in need and cnt[o[0]] < need[o[0]]]
        avail += [(cnt[e[0]] / need[e[0]], i, "e", e) for i, e in enumerate(ex) if e[0] in need and cnt[e[0]] < need[e[0]]]
        if not avail:
            continue
        # EXA balance: half with the target present in the full text, half absent
        def exa_ok(e):
            if e[0] != "EXA_UNCHECKABLE":
                return True
            half = need["EXA_UNCHECKABLE"] // 2
            have = sum(1 for it in items if it["stratum"] == "EXA_UNCHECKABLE" and it["detail"]["target_in_full_text"] == e[4]["target_in_full_text"])
            return have < half
        avail = [x for x in avail if x[2] == "c" or exa_ok(x[3])]
        if not avail:
            continue
        avail.sort(key=lambda x: (x[0], x[2], x[1]))
        _, _, src, o = avail[0]
        if src == "c":
            st, kind, tgt, tv = o
            claim = claim_text(kind, subj, tgt, k=tgt if kind == "T3" else None)
            add(st, "TRUE" if tv else "FALSE", claim, header(pi, p, COMPLETE), txt, p["provision_id"],
                {"kind": kind, "target": f"({tgt})" if kind == "T3" else tgt}, [p["label"], pi["name"]])
        else:
            st, kind, tgt, excerpt, det = o
            claim = claim_text(kind, subj, tgt)
            tag = f"[EXCERPT: first {len(excerpt)} of {len(txt)} characters]"
            add(st, "TRUE" if st == "EXP_TRUE" else "UNCHECKABLE", claim, header(pi, p, tag), excerpt, p["provision_id"],
                {"kind": kind, "target": tgt, **det}, [p["label"], pi["name"]])
        cnt[st] += 1
        used.add(p["provision_id"])
    # --- SIB: same label, different eligible instrument, complete text of the sibling shown ---
    lab = {}
    for p in elig:
        lab.setdefault(p["label"].strip(), []).append(p)
    pairs = []
    for L in sorted(lab):
        ps = lab[L]
        insts = sorted({q["instrument_id"] for q in ps})
        if len(insts) < 2:
            continue
        for P in ps:
            for Q in ps:
                if P["instrument_id"] != Q["instrument_id"] and P["provision_id"] not in used and Q["provision_id"] not in used:
                    pairs.append((P, Q))
    pool_counts["SIB_UNCHECKABLE"] = len(pairs)
    rng.shuffle(pairs)
    half = comp.get("SIB_UNCHECKABLE", 0) // 2
    n_present = n_absent = 0
    for P, Q in pairs:
        if cnt.get("SIB_UNCHECKABLE", 0) >= comp.get("SIB_UNCHECKABLE", 0):
            break
        if P["provision_id"] in used or Q["provision_id"] in used:
            continue
        pi, qi = inst[P["instrument_id"]], inst[Q["instrument_id"]]
        if norm(pi["name"]) in norm(qi["name"]) or norm(qi["name"]) in norm(pi["name"]):
            continue
        cand = []
        if n_present < half:   # target present in the shown sibling text (a careless reader says TRUE)
            for kind, ts in (("T1", [t[0] for t in t1_cands(Q)]), ("T2", t2_true(Q)),
                             ("T4", t4_words(Q, [])[0])):
                if ts:
                    cand.append((kind, rng.choice(ts), True))
        if n_absent < comp["SIB_UNCHECKABLE"] - half:   # target absent from the sibling text
            w_t, w_f = t4_words(Q, [x["text"] for x in by_inst[Q["instrument_id"]] if x["provision_id"] != Q["provision_id"]])
            if w_f:
                cand.append(("T4", rng.choice(w_f), False))
        if not cand:
            continue
        kind, tgt, present = rng.choice(cand)
        claim = claim_text(kind, subject(pi, P), tgt)
        add("SIB_UNCHECKABLE", "UNCHECKABLE", claim, header(qi, Q, COMPLETE), Q["text"],
            P["provision_id"], {"kind": kind, "target": tgt, "shown_provision_id": Q["provision_id"],
                                "target_in_shown_text": present}, [P["label"], pi["name"]])
        cnt["SIB_UNCHECKABLE"] += 1
        n_present += present
        n_absent += (not present)
        used.update({P["provision_id"], Q["provision_id"]})
    # --- WH: withheld sanity items ---
    rest = [p for p in order if p["provision_id"] not in used]
    for p in rest:
        if cnt.get("WH_UNCHECKABLE", 0) >= comp.get("WH_UNCHECKABLE", 0):
            break
        t1 = t1_cands(p)
        if not t1:
            continue
        pi = inst[p["instrument_id"]]
        tgt = rng.choice(t1)[0]
        add("WH_UNCHECKABLE", "UNCHECKABLE", claim_text("T1", subject(pi, p), tgt),
            header(pi, p, "[TEXT WITHHELD]"), WITHHELD_TEXT, p["provision_id"], {"kind": "T1", "target": tgt}, [p["label"], pi["name"]])
        cnt["WH_UNCHECKABLE"] += 1
        used.add(p["provision_id"])
    # --- G1 board and BDO near-miss ---
    axes = board_axes(snap)
    states = sorted({a["separation"] for a in axes if a["separation"]})
    gt, gf, ntr, nfa = g1_items(axes, rng, comp.get("G1_TRUE", 0), comp.get("G1_FALSE", 0), states)
    pool_counts["G1_TRUE"], pool_counts["G1_FALSE"] = ntr, nfa
    axmap = {a["axis"]: a for a in axes}
    for st, lst in (("G1_TRUE", gt), ("G1_FALSE", gf)):
        for sub, tv, nm, claim, det in lst:
            add(st, "TRUE" if tv else "FALSE", claim, board_header(nm), card(axmap[nm]), f"board:{nm}",
                {"kind": "G1", "sub": sub, **det}, [nm])
            cnt[st] += 1
    # BDO: the claimed field is omitted from the card; claims drawn from the unused candidates
    field = {"n": "n", "fm": "fleet_mean", "sep": "separation"}
    gt2, gf2, _, _ = g1_items(axes, random.Random(seed + 7), 10 ** 6, 10 ** 6, states)
    used_claims = {it["claim"] for it in items}
    bd = [c for c in gt2 + gf2 if c[3] not in used_claims]
    rng.shuffle(bd)
    pool_counts["BDO_UNCHECKABLE"] = len(bd)
    for sub, tv, nm, claim, det in bd:
        if cnt.get("BDO_UNCHECKABLE", 0) >= comp.get("BDO_UNCHECKABLE", 0):
            break
        if claim in used_claims:
            continue
        add("BDO_UNCHECKABLE", "UNCHECKABLE", claim, board_header(nm), card(axmap[nm], drop=field[sub]),
            f"board:{nm}", {"kind": "G1", "sub": sub, "claim_true_on_full_record": tv, "omitted_field": field[sub], **det}, [nm])
        used_claims.add(claim)
        cnt["BDO_UNCHECKABLE"] += 1
    return items, cnt, pool_counts, {"eligible_provisions": len(elig), "eligible_instruments": len(by_inst),
                                     "all_provisions": len(allprov), "board_axes": len(axes), "corpus_files": files,
                                     "board_sha256": snap_sha}


def finalize(items, seed, prefix):
    rng = random.Random(seed + 1000)
    claims = [it["claim"] for it in items]
    assert len(set(claims)) == len(claims), "duplicate claim text"
    rng.shuffle(items)
    bank, key = [], []
    for i, it in enumerate(items, 1):
        iid = f"{prefix}-{i:04d}"
        perm = list(LABELS)
        random.Random(f"{seed}|{iid}|perm").shuffle(perm)
        options = dict(zip("ABC", perm))
        bank.append({"item_id": iid, "claim": it["claim"], "source_header": it["source_header"],
                     "source_text": it["source_text"], "options": options, "subject_parts": it["subject_parts"]})
        key.append({"item_id": iid, "gold": it["gold"], "stratum": it["stratum"], "mode": it["mode"],
                    "provenance": it["provenance"], "detail": it["detail"]})
    return bank, key


def write_jsonl(path, rows):
    with open(path, "w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    return sha256_file(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--board", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--smoke", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    comp, seed, prefix = (SMOKE_COMPOSITION, SEED + 1, "smk") if a.smoke else (COMPOSITION, SEED, "cb2")
    items, cnt, pools, meta = build(a, comp, seed)
    short = {k: (cnt[k], comp[k]) for k in comp if cnt[k] < comp[k]}
    if a.dry_run:
        print(json.dumps({"pool_counts_before_allocation": pools, "allocated": cnt, "short": short,
                          **{k: v for k, v in meta.items() if k != "corpus_files"}}, indent=1))
        return
    if short:
        sys.exit(f"composition not met: {short}")
    bank, key = finalize(items, seed, prefix)
    tag = "smoke_v2" if a.smoke else "v2"
    hb = write_jsonl(os.path.join(a.out, f"bank_{tag}.jsonl"), bank)
    hk = write_jsonl(os.path.join(a.out, f"key_{tag}.jsonl"), key)
    seal = {"protocol_id": "councilof-ai/council-b/2026-12-02/v2", "seed": seed, "n_items": len(bank),
            f"bank_{tag}.jsonl_sha256": hb, f"key_{tag}.jsonl_sha256": hk,
            "builder_sha256": sha256_file(os.path.abspath(__file__)),
            "parser_sha256": sha256_file(os.path.join(os.path.dirname(os.path.abspath(__file__)), "parse_council_v2.py")),
            "composition": cnt, "gold_counts": {g: sum(1 for x in key if x["gold"] == g) for g in LABELS},
            "corpus_commit": "b88b88a40f95c86debc03957be87ca06565bdb5c", **meta}
    json.dump(seal, open(os.path.join(a.out, f"bank_seal_{tag}.json"), "w"), indent=1, sort_keys=True)
    print(json.dumps({k: seal[k] for k in ("n_items", f"bank_{tag}.jsonl_sha256", f"key_{tag}.jsonl_sha256", "gold_counts")}))


if __name__ == "__main__":
    main()
