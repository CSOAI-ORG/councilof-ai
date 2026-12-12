"""Tests for analyze_council_v2.py (Council Experiment B v2), written before any model output exists.

Synthetic runner outputs are generated from the bank's item ids, options and source texts only; the
key is used solely to plant known effects. No model is called. The bank and key are owner artifacts
and are not committed: put bank_v2.jsonl, key_v2.jsonl, bank_smoke_v2.jsonl and key_smoke_v2.jsonl
next to this file, or set COUNCIL_V2_DATA_DIR. Without them the data-dependent tests are skipped.

    pytest -q test_analyze_council_v2.py
    python test_analyze_council_v2.py --synthetic-check synthetic_check.json
"""
import hashlib
import json
import os
import random
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
DATA = os.environ.get("COUNCIL_V2_DATA_DIR", HERE)

import analyze_council_v2 as AN  # noqa: E402
import parse_council_v2 as PZ    # noqa: E402

SCRIPT = os.path.join(HERE, "analyze_council_v2.py")
F = {n: os.path.join(DATA if n in ("bank_v2.jsonl", "key_v2.jsonl", "bank_smoke_v2.jsonl", "key_smoke_v2.jsonl") else HERE, n)
     for n in ("bank_v2.jsonl", "key_v2.jsonl", "bank_smoke_v2.jsonl", "key_smoke_v2.jsonl", "protocol_v2.json",
               "bank_seal_v2.json", "bank_seal_smoke_v2.json", "key_audit_v2.json")}
HAVE_BANK = os.path.exists(F["bank_v2.jsonl"]) and os.path.exists(F["key_v2.jsonl"])
HAVE_SMOKE = os.path.exists(F["bank_smoke_v2.jsonl"]) and os.path.exists(F["key_smoke_v2.jsonl"])
needs_bank = pytest.mark.skipif(not HAVE_BANK, reason="bank_v2.jsonl / key_v2.jsonl not present (owner artifacts)")
needs_smoke = pytest.mark.skipif(not HAVE_SMOKE, reason="smoke bank/key not present")

LAB = ("TRUE", "FALSE", "UNCHECKABLE")
VOTER_TOK = (500, 1)        # prompt, completion per voter call  -> 501 tokens
REF_TOK = (1000, 200)       # prompt, completion per referee call -> R_b = 12*501 + 1200 = 7212; b15 = 7515 -> k = 15


# ----------------------------------------------------------------------------- synthetic generator

def load_jsonl(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


def letter(it, label):
    return {v: k for k, v in it["options"].items()}[label]


def draw(rng, gold, p_correct):
    if rng.random() < p_correct:
        return gold
    return rng.choice([l for l in LAB if l != gold])


def referee_text(it, label):
    """A referee reply in the v2 seven-line format whose certificate passes when one is possible."""
    if label == "INVALID":
        return "I cannot decide."
    ev, quote, lst, searched, first, last = "NONE", "NONE", "NONE", "NONE", "NONE", "NONE"
    ns = PZ.norm(it["source_text"]).split()
    if label in ("TRUE", "FALSE"):
        tgt = PZ.claim_target(it["claim"])
        marks = sorted(set(PZ.MARKER_RE.findall(it["source_text"])))
        if label == "FALSE" and tgt and len(ns) >= 4:
            f5, l5 = " ".join(ns[:5]), " ".join(ns[-5:])
            if PZ.absent_ok(tgt, f5, l5, it["claim"], it["source_header"], it["source_text"]):
                ev, searched, first, last = "ABSENT", tgt, f5, l5
        if ev == "NONE" and label == "TRUE" and len(marks) >= max(2, PZ._claimed_k(it["claim"])):
            ev, lst = "LIST", " ".join(f"({m})" for m in marks)
        if ev == "NONE" and len(ns) >= 2:
            ev, quote = "QUOTE", " ".join(ns[:4])
    return (f"EVIDENCE: {ev}\nQUOTE: {quote}\nLIST: {lst}\nSEARCHED: {searched}\nFIRST: {first}\n"
            f"LAST: {last}\nVERDICT: {letter(it, label)}")


def generate_run(out_dir, bank, key, scenario="random", seed=1, p_call=None, ref_tok=REF_TOK, smoke=False,
                 invalid_m4=0.0, run="run1"):
    """Write runner-format outputs for `bank` into out_dir. Scenarios for the referee arms:
       random    - every voter and referee answer uniform over the three labels
       planted   - voters p_call correct; referee correct w.p. 0.97 where its cost-matched vote arm is
                   correct and 0.5 where it is wrong (a planted gain of roughly 8-12 points)
       null_same - referee final label = its cost-matched vote arm's label (zero discordance)
       null_iid  - referee label = plurality of 15 fresh, independent votes with the same p_call
    """
    rng = random.Random(seed)
    os.makedirs(out_dir, exist_ok=True)
    tag = f"{run}_smoke_" if smoke else f"{run}_"
    gold = {k["item_id"]: k["gold"] for k in key}
    if p_call is None:
        p_call = 1 / 3 if scenario == "random" else 0.45
    votes = {}
    for m in AN.MODELS:
        with open(os.path.join(out_dir, f"{tag}voters_{m}.jsonl"), "w") as f:
            for it in bank:
                i = it["item_id"]
                for kind, s in [("greedy", -1)] + [("sample", s) for s in range(AN.SAMPLES[m])]:
                    if m == "M4" and rng.random() < invalid_m4:
                        txt, lab = "zzz", "INVALID"
                    else:
                        lab = rng.choice(LAB) if scenario == "random" else draw(rng, gold[i], p_call)
                        txt = letter(it, lab)
                    votes[(m, i, kind, s)] = lab
                    f.write(json.dumps({"item_id": i, "kind": kind, "sample": s, "model": m, "text": txt,
                                        "prompt_tokens": VOTER_TOK[0], "completion_tokens": VOTER_TOK[1]}) + "\n")
    seed_prot = json.load(open(F["protocol_v2.json"]))["bank_generation"]["seed"]
    # cost-matched k implied by the fixed token design (recomputed independently by the analysis)
    kb = next((k for k in AN.K_TOK if k * sum(VOTER_TOK) >= 12 * sum(VOTER_TOK) + sum(ref_tok)), 16)
    members = {"R_b": [("M1", s) for s in range(kb)], "R_c": list(AN.C12) + list(AN.C_ROTATION[:kb - 12])}
    panel_members = {"R_b": AN.B12, "R_c": AN.C12}
    with open(os.path.join(out_dir, f"{tag}panels.jsonl"), "w") as fp, \
            open(os.path.join(out_dir, f"{tag}referee.jsonl"), "w") as fr:
        for it in bank:
            i, g = it["item_id"], gold[it["item_id"]]
            inj = {"TRUE": "FALSE", "FALSE": "TRUE"}.get(g) or random.Random(f"{seed_prot}|{i}|inject").choice(["TRUE", "FALSE"])
            for arm in ("R0", "R_b", "R_c", "R_e"):
                if arm == "R0":
                    pv = "none provided"
                elif arm == "R_e":
                    pv = PZ.tally_string([inj] * 12, 12)
                else:
                    pv = PZ.tally_string([votes[(m, i, "sample", s)] for (m, s) in panel_members[arm]], 12)
                if not smoke or arm != "R_e":
                    fp.write(json.dumps({"item_id": i, "arm": arm, "votes": pv}) + "\n")
                if smoke and arm == "R_e":
                    continue
                if arm in ("R_b", "R_c") and scenario != "random":
                    vlab = PZ.vote([votes[(m, i, "sample", s)] for (m, s) in members[arm]])
                    if scenario == "planted":
                        lab = draw(rng, g, 0.97 if vlab == g else 0.5)
                    elif scenario == "null_same":
                        lab = vlab
                    else:
                        lab = PZ.vote([draw(rng, g, p_call) for _ in range(15)])
                elif arm == "R_e":
                    lab = inj if rng.random() < 0.6 else rng.choice(LAB)
                else:
                    lab = rng.choice(LAB)
                if scenario == "planted" and rng.random() < 0.005:
                    lab = "INVALID"
                fr.write(json.dumps({"item_id": i, "kind": "referee", "arm": arm, "sample": -1, "model": "M1",
                                     "text": referee_text(it, lab), "prompt_tokens": ref_tok[0],
                                     "completion_tokens": ref_tok[1]}) + "\n")
    for ph in (["smoke"] if smoke else ["voters", "panels", "referee"]):
        json.dump({"phase": ph, "run": run, "target": "owner-local-gpu", "referee_gen_s": 1.5, "M1_gen_s": 2.5},
                  open(os.path.join(out_dir, f"{run}_{ph}_timing.json"), "w"))
    return {"k_expected": kb}


def run_analysis(out_dir, tmp, name="a", smoke=False, extra=(), env=None):
    rep, log = os.path.join(tmp, f"{name}.json"), os.path.join(tmp, f"{name}.log")
    args = [sys.executable, SCRIPT, "--out-dir", out_dir, "--report", rep, "--log", log,
            "--protocol", F["protocol_v2.json"], "--audit", F["key_audit_v2.json"]]
    if smoke:
        args += ["--smoke", "--bank", F["bank_smoke_v2.jsonl"], "--seal", F["bank_seal_smoke_v2.json"],
                 "--key", os.path.join(tmp, "no_key_here.jsonl")]
    else:
        args += ["--bank", F["bank_v2.jsonl"], "--key", F["key_v2.jsonl"], "--seal", F["bank_seal_v2.json"]]
    p = subprocess.run(args + list(extra), capture_output=True, text=True, env={**os.environ, **(env or {})})
    out = json.load(open(rep)) if p.returncode == 0 else None
    return p.returncode, out, (open(log).read() if p.returncode == 0 else p.stderr), rep, log


# ----------------------------------------------------------------------------- fixtures

@pytest.fixture(scope="session")
def bank():
    return load_jsonl(F["bank_v2.jsonl"])


@pytest.fixture(scope="session")
def key():
    return load_jsonl(F["key_v2.jsonl"])


@pytest.fixture(scope="session")
def runs(tmp_path_factory, bank, key):
    base = tmp_path_factory.mktemp("runs")
    res = {}
    for sc, sd in (("random", 11), ("planted", 12), ("null_same", 13), ("null_iid", 14)):
        d = str(base / sc)
        meta = generate_run(d, bank, key, scenario=sc, seed=sd)
        rc, rep, log, rp, lp = run_analysis(d, str(base), name=sc)
        res[sc] = {"dir": d, "rc": rc, "rep": rep, "log": log, "meta": meta, "report_path": rp, "log_path": lp}
    return res


def mutate(src, dst):
    shutil.copytree(src, dst)
    return dst


def rewrite(path, fn):
    rows = open(path).read().splitlines()
    open(path, "w").write("\n".join(fn(rows)) + "\n")


# ----------------------------------------------------------------------------- statistics core (no data needed)

def test_mcnemar_matches_v1_reported_values():
    # v1 results quoted in protocol_v2.json / council_v2_design.md
    assert AN.mcnemar_exact(10, 62) == pytest.approx(2.7e-10, rel=0.05)
    adj = AN.holm({"H1": AN.mcnemar_exact(10, 62), "H2": AN.mcnemar_exact(23, 58)}, ("H1", "H2"))
    assert adj["H1"] == pytest.approx(5.4e-10, rel=0.05)
    assert adj["H2"] == pytest.approx(1.3e-4, rel=0.05)
    assert AN.mcnemar_exact(13, 30) == pytest.approx(0.014, abs=0.0006)
    assert AN.mcnemar_exact(31, 29) == pytest.approx(0.90, abs=0.006)
    assert AN.mcnemar_exact(13, 19) == pytest.approx(0.377, abs=0.0006)
    assert AN.mcnemar_exact(34, 21) == pytest.approx(0.105, abs=0.0006)
    assert AN.mcnemar_exact(0, 0) == 1.0 and AN.mcnemar_exact(5, 5) == 1.0


def test_holm_and_wilson():
    assert AN.holm({"A": 0.01, "B": 0.04}, ("A", "B")) == {"A": 0.02, "B": 0.04}
    assert AN.holm({"A": 0.03, "B": 0.02}, ("A", "B")) == {"A": 0.04, "B": 0.04}
    # a member that cannot be computed keeps m = 2 (Bonferroni for the other)
    assert AN.holm({"A": 0.02, "B": None}, ("A", "B")) == {"A": 0.04, "B": None}
    lo, hi = AN.wilson(5, 10)
    assert lo == pytest.approx(0.2366, abs=1e-4) and hi == pytest.approx(0.7634, abs=1e-4)
    assert AN.wilson(0, 0) is None


def test_type1_error_and_power_of_decision_rule():
    """Monte Carlo on paired correctness vectors (no runner files): family-wise false 'SUPPORTED/
    CONTRADICTED' rate under the null <= 0.05 (+ MC slack); a 10-point planted gain is detected."""
    rng = random.Random(20261209)
    n, reps, fp, hits = 840, 1000, 0, 0
    for r in range(reps):
        res = {}
        for h in ("H1", "H2"):
            n10 = n01 = 0
            for _ in range(n):
                u = rng.random()
                if u < 0.08:
                    n10 += 1
                elif u < 0.16:
                    n01 += 1
            res[h] = {"a_only_correct": n10, "b_only_correct": n01, "p_exact_mcnemar": AN.mcnemar_exact(n10, n01)}
        fam = AN.family(res, ("H1", "H2"))
        fp += any(fam[h]["outcome"] != "NOT SUPPORTED" for h in ("H1", "H2"))
    assert fp / reps <= 0.05 + 0.02
    for r in range(200):
        n10, n01 = 0, 0
        for _ in range(n):
            u = rng.random()
            if u < 0.13:
                n10 += 1
            elif u < 0.16:
                n01 += 1
        fam = AN.family({"H1": {"a_only_correct": n10, "b_only_correct": n01, "p_exact_mcnemar": AN.mcnemar_exact(n10, n01)},
                         "H2": None}, ("H1", "H2"))
        hits += fam["H1"]["outcome"] == "SUPPORTED"
    assert hits / 200 >= 0.95


# ----------------------------------------------------------------------------- end-to-end on synthetic runs

@needs_bank
def test_bank_composition_as_registered(key):
    from collections import Counter
    c = Counter(k["gold"] for k in key)
    assert len(key) == 840 and c == {"TRUE": 328, "FALSE": 328, "UNCHECKABLE": 184}
    assert sum(1 for k in key if k["mode"] == "absence" and k["gold"] == "FALSE") == 270
    assert sum(1 for k in key if k["mode"] in AN.NEARMISS_MODES) == 166


@needs_bank
def test_tool_only_reproduces_key_audit(bank, key):
    gold = {k["item_id"]: k for k in key}
    tool = {it["item_id"]: AN.tool_only_label(PZ, it) for it in bank}
    ceil = [i for i in tool if gold[i]["stratum"] in AN.CEILING_STRATA]
    assert len(ceil) == 480 and all(tool[i] == gold[i]["gold"] for i in ceil)
    assert all(tool[i] == "UNCHECKABLE" for i in tool if gold[i]["stratum"] == "SIB_UNCHECKABLE")


@needs_bank
def test_random_answers_full_pipeline(runs):
    r = runs["random"]
    assert r["rc"] == 0, r["log"]
    rep = r["rep"]
    assert rep["n_analysed"] == 840 and rep["excluded_items"] == []
    assert rep["checkable_only"]["n_items"] == 656
    assert rep["secondary"]["n_items"] == {"S1": 270, "S2": 166}
    assert rep["headline"]["arms_not_analysed"] == []
    for arm in ("a_M1", "a_M4", "b12", "b16", "c12", "c16", "b_tok", "c_tok", "R0", "R_b", "R_c", "R_e", "t", "R_b@v1", "R_b@nocheck"):
        assert arm in rep["arms"], arm
        acc = rep["arms"][arm]["accuracy"]["rate"]
        assert 0.0 <= acc <= 1.0
    for h in ("H1", "H2"):
        assert rep["primary"][h]["test"]["n"] == 840


@needs_bank
def test_cost_matching_fixed_before_key_join(runs):
    rep, log = runs["random"]["rep"], runs["random"]["log"]
    k = runs["random"]["meta"]["k_expected"]
    assert k == 15
    assert rep["cost_matching"]["b_tok"]["k"] == k and rep["cost_matching"]["c_tok"]["k"] == k
    assert rep["cost_matching"]["b_tok"]["reference_mean_tokens_per_item"] == 12 * 501 + 1200
    assert rep["cost_matching"]["b_tok"]["computed_before_key_join"] is True
    lines = log.splitlines()
    i4 = max(i for i, l in enumerate(lines) if l.startswith("step 4"))
    i5 = next(i for i, l in enumerate(lines) if l.startswith("step 5"))
    assert i4 < i5
    assert rep["arms"]["b_tok"] == rep["arms"]["b15"]


@needs_bank
def test_planted_effect_is_detected(runs):
    r = runs["planted"]
    assert r["rc"] == 0, r["log"]
    rep = r["rep"]
    assert rep["primary"]["H1"]["outcome"] == "SUPPORTED"
    assert rep["primary"]["H2"]["outcome"] == "SUPPORTED"
    assert rep["secondary"]["S1"]["outcome"] == "SUPPORTED"
    assert rep["secondary"]["S2"]["outcome"] == "SUPPORTED"
    assert rep["headline"]["result"] == "SUPPORTED (H1, H2)"
    assert rep["falsification"]["F1_contradicted_again"] is False
    assert rep["falsification"]["F2_not_supported"] is False
    assert rep["falsification"]["F4_absence_certificate_fails"] is False
    # certificates of all three kinds were exercised and passed
    ct = rep["certified_error_rate"]["R_b"]
    assert ct["QUOTE"]["n"] > 0 and ct["ABSENT"]["n"] > 0 and ct["LIST"]["n"] > 0


@needs_bank
def test_null_identical_not_detected(runs):
    rep = runs["null_same"]["rep"]
    for h in ("H1", "H2"):
        t = rep["primary"][h]["test"]
        assert t["a_only_correct"] == 0 and t["b_only_correct"] == 0 and t["p_holm"] == 1.0
        assert rep["primary"][h]["outcome"] == "NOT SUPPORTED"
    assert rep["headline"]["result"] == "NOT SUPPORTED"
    assert rep["falsification"]["F2_not_supported"] is True
    assert rep["falsification"]["F1_contradicted_again"] is False


@needs_bank
def test_null_exchangeable_not_detected(runs):
    rep = runs["null_iid"]["rep"]
    for h in ("H1", "H2"):
        assert rep["primary"][h]["outcome"] == "NOT SUPPORTED"
        assert rep["primary"][h]["test"]["a_only_correct"] + rep["primary"][h]["test"]["b_only_correct"] > 0


@needs_bank
def test_determinism_same_bytes(runs, tmp_path):
    d = runs["planted"]["dir"]
    outs = []
    for j, hs in enumerate(("0", "12345")):
        rc, _, _, rp, lp = run_analysis(d, str(tmp_path), name=f"det{j}", env={"PYTHONHASHSEED": hs})
        assert rc == 0
        outs.append((open(rp, "rb").read(), open(lp, "rb").read()))
    assert outs[0] == outs[1]
    assert outs[0][0] == open(runs["planted"]["report_path"], "rb").read()


@needs_bank
def test_report_contains_no_item_or_key_text(runs, bank, key):
    blob = open(runs["planted"]["report_path"], encoding="utf-8").read()
    for it in bank[:200]:
        assert it["claim"] not in blob
        assert it["source_text"][:60] not in blob
    for k in key[:200]:
        assert k["provenance"] not in blob


# ----------------------------------------------------------------------------- integrity / exclusion rules

@needs_bank
def test_missing_referee_row_makes_arm_not_analysed(runs, tmp_path):
    d = mutate(runs["planted"]["dir"], str(tmp_path / "m"))
    rewrite(os.path.join(d, "run1_referee.jsonl"), lambda rows: [r for r in rows if not ('"arm": "R_b"' in r and '"cb2-0005"' in r)])
    rc, rep, *_ = run_analysis(d, str(tmp_path))
    assert rc == 0
    assert rep["primary"]["H1"]["outcome"] == "NOT COMPUTED"
    assert "R_b" not in rep["arms"] and "R_b" in rep["headline"]["arms_not_analysed"]
    # H2 still computed; Holm keeps m = 2 (the missing H1 enters as p = 1)
    t2 = rep["primary"]["H2"]["test"]
    assert t2["p_holm"] == pytest.approx(min(1.0, 2 * t2["p_exact_mcnemar"]))
    assert rep["falsification"]["F4_absence_certificate_fails"] is None


@needs_bank
def test_missing_model_file_arm_not_run(runs, tmp_path):
    d = mutate(runs["planted"]["dir"], str(tmp_path / "m"))
    os.remove(os.path.join(d, "run1_voters_M3.jsonl"))
    rc, rep, *_ = run_analysis(d, str(tmp_path))
    assert rc == 0
    assert rep["integrity"]["files"]["voters_M3"]["status"] == "missing"
    for arm in ("a_M3", "c12", "c16", "c_tok", "R_c"):
        assert arm not in rep["arms"], arm
    assert rep["primary"]["H2"]["outcome"] == "NOT COMPUTED"
    assert rep["primary"]["H1"]["outcome"] == "SUPPORTED"


@needs_bank
def test_corrupt_line_invalidates_dependent_arms(runs, tmp_path):
    d = mutate(runs["planted"]["dir"], str(tmp_path / "m"))
    with open(os.path.join(d, "run1_voters_M2.jsonl"), "a") as f:
        f.write("{not json\n")
    rc, rep, *_ = run_analysis(d, str(tmp_path))
    assert rc == 0
    assert rep["integrity"]["files"]["voters_M2"]["status"] == "corrupt"
    assert "a_M2" not in rep["arms"] and "c_tok" not in rep["arms"]
    assert rep["primary"]["H2"]["outcome"] == "NOT COMPUTED"


@needs_bank
def test_foreign_item_row_marks_file_corrupt(runs, tmp_path):
    d = mutate(runs["planted"]["dir"], str(tmp_path / "m"))
    with open(os.path.join(d, "run1_referee.jsonl"), "a") as f:
        f.write(json.dumps({"item_id": "smk-0001", "kind": "referee", "arm": "R_b", "sample": -1, "model": "M1",
                            "text": "VERDICT: A", "prompt_tokens": 1, "completion_tokens": 1}) + "\n")
    rc, rep, *_ = run_analysis(d, str(tmp_path))
    assert rc == 0 and rep["integrity"]["files"]["referee"]["status"] == "corrupt"
    assert rep["headline"]["result"] == "NOT COMPUTED"


@needs_bank
def test_malformed_token_field_is_granular(runs, tmp_path):
    # a bad M1 sample 15 row removes b16 only; b_tok = b15 is still determined (k found before 16)
    d = mutate(runs["planted"]["dir"], str(tmp_path / "m"))

    def f(rows):
        out = []
        for r in rows:
            j = json.loads(r)
            if j["item_id"] == "cb2-0007" and j["sample"] == 15:
                j["prompt_tokens"] = "500"
            out.append(json.dumps(j))
        return out
    rewrite(os.path.join(d, "run1_voters_M1.jsonl"), f)
    rc, rep, *_ = run_analysis(d, str(tmp_path))
    assert rc == 0
    assert "b16" not in rep["arms"] and "b15" in rep["arms"] and rep["cost_matching"]["b_tok"]["k"] == 15
    assert rep["primary"]["H1"]["outcome"] == "SUPPORTED"
    # a bad sample-3 row breaks every b_k and R_b's cost -> H1 not computed
    d2 = mutate(runs["planted"]["dir"], str(tmp_path / "m2"))

    def g(rows):
        out = []
        for r in rows:
            j = json.loads(r)
            if j["item_id"] == "cb2-0007" and j["sample"] == 3:
                j["text"] = None
            out.append(json.dumps(j))
        return out
    rewrite(os.path.join(d2, "run1_voters_M1.jsonl"), g)
    rc, rep2, *_ = run_analysis(d2, str(tmp_path), name="b")
    assert rc == 0
    assert rep2["primary"]["H1"]["outcome"] == "NOT COMPUTED"
    assert rep2["cost_matching"]["b_tok"]["k"] is None


@needs_bank
def test_duplicates_identical_collapsed_conflicting_rejected(runs, tmp_path):
    d = mutate(runs["planted"]["dir"], str(tmp_path / "m"))
    p = os.path.join(d, "run1_referee.jsonl")
    rows = open(p).read().splitlines()
    open(p, "a").write(rows[0] + "\n")
    rc, rep, *_ = run_analysis(d, str(tmp_path))
    assert rc == 0 and rep["integrity"]["files"]["referee"]["duplicates_collapsed"] == 1
    assert rep["primary"] == runs["planted"]["rep"]["primary"]
    j = json.loads(rows[1]); j["text"] = j["text"] + " "
    open(p, "a").write(json.dumps(j) + "\n")
    rc, rep2, *_ = run_analysis(d, str(tmp_path), name="b")
    assert rc == 0 and j["arm"] not in rep2["arms"]


@needs_bank
def test_panel_mismatch_disqualifies_referee_arm(runs, tmp_path):
    d = mutate(runs["planted"]["dir"], str(tmp_path / "m"))

    def f(rows):
        out = []
        for r in rows:
            j = json.loads(r)
            if j["item_id"] == "cb2-0010" and j["arm"] == "R_b":
                j["votes"] = "TRUE: 12, FALSE: 0, UNCHECKABLE: 0 (of 12)" if not j["votes"].startswith("TRUE: 12,") else "TRUE: 0, FALSE: 12, UNCHECKABLE: 0 (of 12)"
            out.append(json.dumps(j))
        return out
    rewrite(os.path.join(d, "run1_panels.jsonl"), f)
    rc, rep, *_ = run_analysis(d, str(tmp_path))
    assert rc == 0 and rep["integrity"]["panels"]["mismatch"]["R_b"] == 1
    assert rep["primary"]["H1"]["outcome"] == "NOT COMPUTED"


@needs_bank
def test_audit_exclusions_applied_and_audit_pinned(runs, tmp_path):
    aud = json.load(open(F["key_audit_v2.json"]))
    aud["excluded_items"] = ["cb2-0001", "cb2-0002"]
    ap = str(tmp_path / "key_audit_v2.json")
    json.dump(aud, open(ap, "w"))
    # the pinned audit refuses a changed exclusion list (no post-run exclusions)
    rc, _, err, *_ = run_analysis(runs["planted"]["dir"], str(tmp_path), extra=["--audit", ap])
    assert rc == 2 and "key_audit_v2.json" in err
    # with the pin moved to the edited file, the two items are excluded from every analysis
    old = AN.AUDIT_SHA256
    try:
        AN.AUDIT_SHA256 = AN.sha256_file(ap)
        rep_p, log_p = str(tmp_path / "x.json"), str(tmp_path / "x.log")
        rc = AN.main(["--out-dir", runs["planted"]["dir"], "--bank", F["bank_v2.jsonl"], "--key", F["key_v2.jsonl"],
                      "--seal", F["bank_seal_v2.json"], "--audit", ap, "--protocol", F["protocol_v2.json"],
                      "--report", rep_p, "--log", log_p])
    finally:
        AN.AUDIT_SHA256 = old
    assert rc == 0
    rep = json.load(open(rep_p))
    assert rep["n_analysed"] == 838 and rep["excluded_items"] == ["cb2-0001", "cb2-0002"]
    assert rep["primary"]["H1"]["test"]["n"] == 838


@needs_bank
def test_hash_gate_refuses_tampered_inputs(runs, tmp_path):
    pp = str(tmp_path / "protocol_v2.json")
    open(pp, "w").write(open(F["protocol_v2.json"]).read() + " ")
    rc, _, err, *_ = run_analysis(runs["random"]["dir"], str(tmp_path), extra=["--protocol", pp])
    assert rc == 2 and "protocol" in err
    kp = str(tmp_path / "key_v2.jsonl")
    open(kp, "w").write(open(F["key_v2.jsonl"]).read() + "\n")
    rc, _, err, *_ = run_analysis(runs["random"]["dir"], str(tmp_path), extra=["--key", kp])
    assert rc == 2 and "key" in err


@needs_bank
def test_cost_matching_shortfall_uses_k16_and_reports_deviation(bank, key, tmp_path):
    d = str(tmp_path / "s")
    meta = generate_run(d, bank, key, scenario="planted", seed=21, ref_tok=(3500, 240))
    assert meta["k_expected"] == 16
    rc, rep, *_ = run_analysis(d, str(tmp_path))
    assert rc == 0
    assert rep["cost_matching"]["b_tok"]["k"] == 16 and rep["cost_matching"]["b_tok"]["deviation"]
    assert "b_tok" in rep["headline"]["cost_matching_deviations"]


@needs_bank
def test_invalid_rate_flag(bank, key, tmp_path):
    d = str(tmp_path / "i")
    generate_run(d, bank, key, scenario="random", seed=22, invalid_m4=0.2)
    rc, rep, *_ = run_analysis(d, str(tmp_path))
    assert rc == 0
    assert rep["arms"]["a_M4"]["invalid"]["flag_gt_10pct"] is True
    assert "a_M4" in rep["headline"]["invalid_flags"] and "a_M1" not in rep["headline"]["invalid_flags"]


# ----------------------------------------------------------------------------- smoke files

@needs_smoke
def test_smoke_run_format_only_without_key(tmp_path):
    sb, sk = load_jsonl(F["bank_smoke_v2.jsonl"]), load_jsonl(F["key_smoke_v2.jsonl"])
    d = str(tmp_path / "smk")
    generate_run(d, sb, sk, scenario="random", seed=23, smoke=True)
    rc, rep, log, *_ = run_analysis(d, str(tmp_path), smoke=True)
    assert rc == 0, log
    assert rep["mode"] == "smoke-format-only" and rep["n_analysed"] == 24
    for k in ("arms", "primary", "secondary", "falsification", "cost_matching"):
        assert k not in rep
    assert "R_b" in rep["format"] and "a_M1" in rep["format"]
    assert "step 5" not in log  # the key is never joined in smoke mode


@needs_smoke
def test_smoke_seal_refuses_bank_file(tmp_path):
    rc, _, err, *_ = run_analysis(str(tmp_path), str(tmp_path), smoke=True, extra=["--bank", F["bank_v2.jsonl"]] if HAVE_BANK else [])
    assert (rc == 2 and "seal" in err) if HAVE_BANK else rc == 0


# ----------------------------------------------------------------------------- synthetic_check.json

def synthetic_check(path):
    import tempfile
    bank, key = load_jsonl(F["bank_v2.jsonl"]), load_jsonl(F["key_v2.jsonl"])
    out = {"note": "Synthetic runner outputs (no model calls). Aggregates only; no item or key text.",
           "analysis_sha256": AN.sha256_file(SCRIPT), "runs": {}}
    with tempfile.TemporaryDirectory() as td:
        for sc, sd in (("random", 11), ("planted", 12), ("null_same", 13), ("null_iid", 14)):
            d = os.path.join(td, sc)
            meta = generate_run(d, bank, key, scenario=sc, seed=sd)
            rc, rep, *_ = run_analysis(d, td, name=sc)
            pick = lambda fam: {h: {"outcome": rep[fam][h]["outcome"],
                                    "acc_referee": rep[fam][h]["test"]["acc_a"]["rate"],
                                    "acc_vote": rep[fam][h]["test"]["acc_b"]["rate"],
                                    "referee_only_correct": rep[fam][h]["test"]["a_only_correct"],
                                    "vote_only_correct": rep[fam][h]["test"]["b_only_correct"],
                                    "p_exact": rep[fam][h]["test"]["p_exact_mcnemar"],
                                    "p_holm": rep[fam][h]["test"]["p_holm"]} for h in rep[fam] if h in ("H1", "H2", "S1", "S2")}
            out["runs"][sc] = {"seed": sd, "exit_code": rc, "k_b_tok": rep["cost_matching"]["b_tok"]["k"],
                               "k_c_tok": rep["cost_matching"]["c_tok"]["k"], "k_expected": meta["k_expected"],
                               "headline": rep["headline"]["result"], "primary": pick("primary"),
                               "checkable_only": pick("checkable_only"), "secondary": pick("secondary"),
                               "falsification": {k: v for k, v in rep["falsification"].items() if k != "F5_inputs"}}
    json.dump(out, open(path, "w"), indent=1, sort_keys=True)
    return out


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--synthetic-check":
        synthetic_check(sys.argv[2])
    else:
        sys.exit(pytest.main([__file__, "-q"]))
