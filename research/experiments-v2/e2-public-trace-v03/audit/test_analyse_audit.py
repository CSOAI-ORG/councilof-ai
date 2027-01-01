#!/usr/bin/env python3
"""Unit tests for analyse_audit.py and make_packet.py, on synthetic sheets (plus packet checks on the real files).

    python3 test_analyse_audit.py -v      (from this folder)
"""
from __future__ import annotations

import csv
import hashlib
import io
import os
import random
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import analyse_audit as AA  # noqa: E402

MCOLS = ["stratum", "role", "order", "host", "entry_url", "predicate", "method_result", "outcome_asrun_broad",
         "outcome_strict", "evidence_url", "in_analysis_set"]
ABBR = {"D": "DETECTED", "N": "NOT_DETECTED_BY_METHOD", "U": "UNREACHABLE", "B": "BLOCKED"}
HABBR = {"F": "FOUND", "N": "NOT_FOUND", "U": "UNREACHABLE", "B": "BLOCKED"}


def write(path, rows, fields):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


class Synthetic:
    """spec: list of sites; each site maps item -> (machine, auditor1, auditor2) using the letter codes above."""

    def __init__(self, spec, tmp, shuffle_seed=None, extra_rows=True):
        self.tmp, self.spec = tmp, spec
        mrows = []
        for i, s in enumerate(spec, start=1):
            host = f"site{i}.example"
            for it, pred in AA.ITEMS.items():
                m = ABBR[s[it][0]]
                mrows.append({"stratum": "A_large" if i % 2 else "B_sme", "role": "selected", "order": i,
                              "host": host, "entry_url": f"https://{host}/", "predicate": pred,
                              "method_result": m if m != "BLOCKED" else "NOT_DETECTED_BY_METHOD",
                              "outcome_asrun_broad": m, "outcome_strict": m,
                              "evidence_url": f"https://{host}/{it}" if m == "DETECTED" else "",
                              "in_analysis_set": "True"})
            if extra_rows:  # a non-audited predicate and a non-analysis-set row must be ignored
                mrows.append({**mrows[-1], "predicate": "gdpr-14"})
                mrows.append({**mrows[-1], "predicate": "gdpr-13", "role": "reserve", "in_analysis_set": "False"})
        if shuffle_seed is not None:
            random.Random(shuffle_seed).shuffle(mrows)
        self.machine = os.path.join(tmp, "machine.csv")
        write(self.machine, mrows, MCOLS)
        self.keys = [AA.site_key(AA.site_id("A_large" if i % 2 else "B_sme", "selected", i))
                     for i in range(1, len(spec) + 1)]

    def sheet(self, n, auditor="aud", mutate=None, order_seed=None):
        rows = []
        for i, (s, k) in enumerate(zip(self.spec, self.keys), start=1):
            host = f"site{i}.example"
            r = {c: "" for c in AA.SHEET_COLUMNS}
            r.update(row=i, site_key=k, entry_url=f"https://{host}/", auditor_id=auditor, site_reach="OK",
                     minutes_spent="2.5", translated="N")
            for it in AA.ITEMS:
                lab = HABBR[s[it][n]]
                r[f"{it}_label"] = lab
                if lab == "FOUND":
                    r[f"{it}_evidence_url"] = f"https://{host}/{it}"
                    r[f"{it}_quote"] = "short quote"
                    if it == "gdpr13":
                        r["gdpr13_contact"], r["gdpr13_where"] = "POSTAL", "IN_NOTICE"
                    if it == "cvd":
                        r["cvd_route"] = "POLICY_PAGE"
            if mutate:
                mutate(i, r)
            rows.append(r)
        if order_seed is not None:
            random.Random(order_seed).shuffle(rows)
        path = os.path.join(self.tmp, f"sheet{n}.csv")
        write(path, rows, AA.SHEET_COLUMNS)
        return path

    def run(self, s1, s2, *extra):
        out = os.path.join(self.tmp, "out")
        so, se = io.StringIO(), io.StringIO()
        with redirect_stdout(so), redirect_stderr(se):
            code = AA.main(["--sheet-1", s1, "--sheet-2", s2, "--machine", self.machine, "--no-commitment",
                            "--fetch-index", os.path.join(self.tmp, "none.csv"), "--out", out, *extra])
        return code, out, so.getvalue() + se.getvalue()


def slurp(path, **kw):
    with open(path, **kw) as f:
        return f.read()


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def metric(out, analysis, pred):
    return next(r for r in read(os.path.join(out, "metrics.csv")) if r["analysis"] == analysis and r["predicate"] == pred)


def site(cvd, gdpr13, dpo):
    return {"cvd": cvd, "gdpr13": gdpr13, "dpo": dpo}


class Stats(unittest.TestCase):
    def test_wilson_known_values(self):
        p, lo, hi = AA.wilson(17, 17)
        self.assertEqual(p, 1.0)
        self.assertAlmostEqual(lo, 0.81570, places=4)
        self.assertEqual(hi, 1.0)
        p, lo, hi = AA.wilson(8, 10)
        self.assertAlmostEqual(lo, 0.49016, places=4)
        self.assertAlmostEqual(hi, 0.94332, places=4)
        self.assertEqual(AA.wilson(0, 0), (None, None, None))

    def test_wilson_lower_bound_thresholds(self):
        # the decision rule needs precision lower bound >= 0.80: 17/17 passes, 16/17 does not
        self.assertGreaterEqual(AA.wilson(17, 17)[1], 0.80)
        self.assertLess(AA.wilson(16, 17)[1], 0.80)

    def test_kappa_known_table(self):
        pairs = [(True, True)] * 20 + [(True, False)] * 5 + [(False, True)] * 10 + [(False, False)] * 15
        po, k, pabak = AA.cohen_kappa(pairs)
        self.assertAlmostEqual(po, 0.7)
        self.assertAlmostEqual(k, 0.4)
        self.assertAlmostEqual(pabak, 0.4)

    def test_kappa_undefined_when_no_variation(self):
        self.assertIsNone(AA.cohen_kappa([(True, True)] * 5)[1])

    def test_kappa_bootstrap_is_seeded_and_brackets_estimate(self):
        pairs = [(True, True)] * 20 + [(True, False)] * 5 + [(False, True)] * 10 + [(False, False)] * 15
        a = AA.kappa_boot_ci(pairs, b=2000)
        self.assertEqual(a, AA.kappa_boot_ci(pairs, b=2000))
        self.assertLess(a[0], 0.4)
        self.assertGreater(a[1], 0.4)


class Key(unittest.TestCase):
    def test_canonical_table_ignores_row_order_and_other_rows(self):
        spec = [site("DFF", "NNN", "DFF")] * 3
        with tempfile.TemporaryDirectory() as t1, tempfile.TemporaryDirectory() as t2:
            a = Synthetic(spec, t1, shuffle_seed=None, extra_rows=False)
            b = Synthetic(spec, t2, shuffle_seed=7, extra_rows=True)
            ra, da = AA.canonical_machine_table(a.machine)
            rb, db = AA.canonical_machine_table(b.machine)
            self.assertEqual(len(ra), 9)
            self.assertEqual(hashlib.sha256(da).hexdigest(), hashlib.sha256(db).hexdigest())

    def test_changed_label_changes_hash_and_stops_run(self):
        with tempfile.TemporaryDirectory() as t:
            s = Synthetic([site("DFF", "NNN", "DFF")] * 2, t)
            _, d0 = AA.canonical_machine_table(s.machine)
            commit = os.path.join(t, "commit.md")
            with open(commit, "w") as f:
                f.write(f"- results_file_sha256: `{AA.sha256_file(s.machine)}`\n"
                        f"- canonical_machine_label_table_sha256: `{hashlib.sha256(d0).hexdigest()}`\n")
            AA.verify_key(s.machine, commit)  # passes
            rows = read(s.machine)
            rows[0]["outcome_strict"] = "NOT_DETECTED_BY_METHOD" if rows[0]["outcome_strict"] == "DETECTED" else "DETECTED"
            write(s.machine, rows, MCOLS)
            with self.assertRaises(AA.AuditError):
                AA.verify_key(s.machine, commit)


class EndToEnd(unittest.TestCase):
    # 10 sites. cvd: TP 4, FP 1, FN 1, TN 3, machine BLOCKED 1. gdpr13: one disagreement (adjudicated FOUND)
    # -> TP 5, FN 1, TN 4. dpo: one single-reader row on a machine-BLOCKED site -> TP 3, FN 1, TN 5.
    SPEC = [site("DFF", "DFF", "DFF"), site("DFF", "DFF", "DFF"), site("DFF", "DFF", "NNN"),
            site("DFF", "DFN", "NNN"), site("DNN", "NNN", "DFF"), site("NFF", "NFF", "NNN"),
            site("NNN", "NNN", "NNN"), site("NNN", "NNN", "NNN"), site("NNN", "DFF", "NFF"),
            site("BFF", "NNN", "BFU")]

    def test_stage1_withholds_metrics_and_worklist_is_blind(self):
        with tempfile.TemporaryDirectory() as t:
            s = Synthetic(self.SPEC, t, shuffle_seed=3)
            code, out, msg = s.run(s.sheet(1, "alice", order_seed=1), s.sheet(2, "bob", order_seed=2))
            self.assertEqual(code, 3, msg)
            self.assertFalse(os.path.exists(os.path.join(out, "metrics.csv")))
            wl = read(os.path.join(out, "adjudication_worklist.csv"))
            self.assertEqual({(r["item"], r["status"]) for r in wl}, {("gdpr13", "disagree"), ("dpo", "single")})
            text = slurp(os.path.join(out, "adjudication_worklist.csv"))
            for banned in ("DETECTED", "alice", "bob", "outcome", "method"):
                if banned == "method":
                    self.assertEqual(text.splitlines()[0].count("method"), 1)  # only the adjudication column
                else:
                    self.assertNotIn(banned, text)
            agr = {r["item"]: r for r in read(os.path.join(out, "agreement.csv"))}
            self.assertEqual(agr["cvd"]["n_both_observed"], "10")
            self.assertEqual(agr["gdpr13"]["n_disagree"], "1")
            self.assertEqual(agr["dpo"]["n_single"], "1")

    def _adjudicate(self, s, out, labels):
        wl = read(os.path.join(out, "adjudication_worklist.csv"))
        for r in wl:
            r.update(final_label=labels[r["item"]], method="THIRD_READER", adjudicator_id="carol")
        p = os.path.join(s.tmp, "adj.csv")
        write(p, wl, list(wl[0].keys()))
        return p

    def test_stage2_metrics(self):
        with tempfile.TemporaryDirectory() as t:
            s = Synthetic(self.SPEC, t)
            s1, s2 = s.sheet(1, "alice"), s.sheet(2, "bob")
            code, out, _ = s.run(s1, s2)
            adj = self._adjudicate(s, out, {"gdpr13": "FOUND", "dpo": "NOT_FOUND"})
            code, out, msg = s.run(s1, s2, "--adjudication", adj)
            self.assertEqual(code, 0, msg)
            m = metric(out, "primary", "cra-13-cvd")
            self.assertEqual((m["TP"], m["FP"], m["FN"], m["TN"], m["machine_unobserved"]), ("4", "1", "1", "3", "1"))
            self.assertEqual(m["precision"], "0.800")
            self.assertEqual(m["recall"], "0.800")
            self.assertEqual(m["binds"], "no")  # lower bound of 4/5 is far below 0.80
            g = metric(out, "primary", "gdpr-13")
            self.assertEqual((g["TP"], g["FP"], g["FN"], g["TN"]), ("5", "0", "1", "4"))
            d = metric(out, "primary", "gdpr-37")
            self.assertEqual((d["TP"], d["FP"], d["FN"], d["TN"]), ("3", "0", "1", "5"))
            self.assertEqual(d["machine_unobserved"], "1")
            ct = read(os.path.join(out, "crosstab.csv"))
            blk = next(r for r in ct if r["predicate"] == "cra-13-cvd" and r["machine"] == "BLOCKED")
            self.assertEqual(blk["FOUND"], "1")
            rep = slurp(os.path.join(out, "report.md"))
            self.assertIn("FINAL", rep)
            self.assertNotIn("FLAG: gdpr-13", rep)  # gdpr-13 kappa is 0.8 here
            self.assertNotIn("PROVISIONAL", rep)

    def test_provisional_flag(self):
        with tempfile.TemporaryDirectory() as t:
            s = Synthetic(self.SPEC, t)
            code, out, msg = s.run(s.sheet(1, "alice"), s.sheet(2, "bob"), "--provisional")
            self.assertEqual(code, 0, msg)
            self.assertIn("PROVISIONAL", slurp(os.path.join(out, "report.md")))
            g = metric(out, "primary", "gdpr-13")
            self.assertEqual(g["unresolved_machine_pos"], "1")

    def test_binding_rule_and_worst_case(self):
        # gdpr-37: 17 agreed TP, 0 FP, 3 FN (recall 0.85); cvd: same but one unresolved DETECTED row
        spec = [site("DFF", "NNN", "DFF")] * 17 + [site("NFF", "NNN", "NFF")] * 3 + [site("DFN", "NNN", "NNN")]
        with tempfile.TemporaryDirectory() as t:
            s = Synthetic(spec, t)
            code, out, msg = s.run(s.sheet(1, "a1"), s.sheet(2, "a2"), "--provisional")
            self.assertEqual(code, 0, msg)
            d = metric(out, "primary", "gdpr-37")
            self.assertEqual((d["TP"], d["FP"], d["FN"]), ("17", "0", "3"))
            self.assertEqual(d["binds"], "yes")
            c = metric(out, "primary", "cra-13-cvd")
            self.assertEqual((c["TP"], c["FP"], c["unresolved_machine_pos"]), ("17", "0", "1"))
            self.assertEqual(c["rule_primary"], "yes")
            self.assertEqual(c["rule_worst_case"], "no")  # 17/18 lower bound < 0.80
            self.assertEqual(c["binds"], "no")
            g = metric(out, "primary", "gdpr-13")
            self.assertEqual(g["precision"], "NA")
            self.assertEqual(g["binds"], "no")

    def test_weak_kappa_is_flagged(self):
        spec = [site("NFN", "NNN", "NNN"), site("NNF", "NNN", "NNN"), site("NFF", "NNN", "NNN"), site("NNN", "NNN", "NNN")]
        with tempfile.TemporaryDirectory() as t:
            s = Synthetic(spec, t)
            code, out, msg = s.run(s.sheet(1, "a1"), s.sheet(2, "a2"), "--provisional")
            self.assertEqual(code, 0, msg)
            agr = {r["item"]: r for r in read(os.path.join(out, "agreement.csv"))}
            self.assertAlmostEqual(float(agr["cvd"]["kappa"]), 0.0)
            self.assertIn("FLAG: cra-13-cvd kappa", slurp(os.path.join(out, "report.md")))

    def test_recall_below_threshold_does_not_bind(self):
        spec = [site("DFF", "NNN", "NNN")] * 20 + [site("NFF", "NNN", "NNN")] * 9  # recall 20/29 = 0.69
        with tempfile.TemporaryDirectory() as t:
            s = Synthetic(spec, t)
            code, out, _ = s.run(s.sheet(1, "a1"), s.sheet(2, "a2"))
            c = metric(out, "primary", "cra-13-cvd")
            self.assertEqual(c["rule_primary"], "no")
            self.assertAlmostEqual(float(c["recall"]), 20 / 29, places=3)


class Validation(unittest.TestCase):
    SPEC = [site("DFF", "DFF", "NNN"), site("NNN", "NNN", "NNN")]

    def test_blank_label_is_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            s = Synthetic(self.SPEC, t)
            bad = s.sheet(1, "a1", mutate=lambda i, r: r.update(dpo_label="") if i == 2 else None)
            code, out, msg = s.run(bad, s.sheet(2, "a2"))
            self.assertEqual(code, 2)
            self.assertIn("dpo_label", slurp(os.path.join(out, "validation_problems.txt")))

    def test_found_needs_evidence_url_and_gdpr13_details(self):
        with tempfile.TemporaryDirectory() as t:
            s = Synthetic(self.SPEC, t)
            bad = s.sheet(1, "a1", mutate=lambda i, r: r.update(cvd_evidence_url="", gdpr13_where="") if i == 1 else None)
            code, out, _ = s.run(bad, s.sheet(2, "a2"))
            text = slurp(os.path.join(out, "validation_problems.txt"))
            self.assertEqual(code, 2)
            self.assertIn("cvd is FOUND without an evidence URL", text)
            self.assertIn("gdpr13 FOUND needs gdpr13_where", text)

    def test_same_auditor_twice_is_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            s = Synthetic(self.SPEC, t)
            code, out, _ = s.run(s.sheet(1, "same"), s.sheet(2, "same"))
            self.assertEqual(code, 2)
            self.assertIn("same auditor_id", slurp(os.path.join(out, "validation_problems.txt")))

    def test_missing_site_is_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            s = Synthetic(self.SPEC, t)
            p = s.sheet(1, "a1")
            rows = read(p)[:-1]
            write(p, rows, AA.SHEET_COLUMNS)
            code, out, _ = s.run(p, s.sheet(2, "a2"))
            self.assertEqual(code, 2)
            self.assertIn("missing", slurp(os.path.join(out, "validation_problems.txt")))

    def test_unreachable_site_fills_items(self):
        with tempfile.TemporaryDirectory() as t:
            s = Synthetic(self.SPEC, t)
            def unreach(i, r):
                if i == 2:
                    r.update(site_reach="UNREACHABLE", cvd_label="", gdpr13_label="", dpo_label="")
            code, out, msg = s.run(s.sheet(1, "a1", mutate=unreach), s.sheet(2, "a2", mutate=unreach))
            self.assertEqual(code, 0, msg)
            c = metric(out, "primary", "cra-13-cvd")
            self.assertEqual(c["human_unobserved"], "1")

    def test_label_spelling_is_normalised(self):
        with tempfile.TemporaryDirectory() as t:
            s = Synthetic(self.SPEC, t)
            p = s.sheet(1, "a1", mutate=lambda i, r: r.update(dpo_label="not found") if i == 1 else None)
            code, _, msg = s.run(p, s.sheet(2, "a2"))
            self.assertEqual(code, 0, msg)


class Sensitivity(unittest.TestCase):
    def test_s1_and_s2_recodes(self):
        spec = [site("NNN", "DFF", "NNN"), site("NNN", "NNN", "NNN"), site("NNN", "DFF", "NNN")]
        with tempfile.TemporaryDirectory() as t:
            s = Synthetic(spec, t)
            def m(i, r):
                if i == 1:
                    r.update(gdpr13_where="LINKED_FROM_NOTICE")
                if i == 2:
                    r.update(gdpr13_contact="FORM_ONLY")
            code, out, msg = s.run(s.sheet(1, "a1", mutate=m), s.sheet(2, "a2", mutate=m))
            self.assertEqual(code, 0, msg)
            p = metric(out, "primary", "gdpr-13")
            s1 = metric(out, "S1_in_notice_only", "gdpr-13")
            s2 = metric(out, "S2_form_counts", "gdpr-13")
            self.assertEqual((p["TP"], p["FP"], p["TN"]), ("2", "0", "1"))
            self.assertEqual((s1["TP"], s1["FP"]), ("1", "1"))
            self.assertEqual((s2["TP"], s2["FN"]), ("2", "1"))

    def test_s5_expired_security_txt(self):
        spec = [site("NFF", "NNN", "NNN"), site("DFF", "NNN", "NNN")]
        with tempfile.TemporaryDirectory() as t:
            s = Synthetic(spec, t)
            def m(i, r):
                if i == 1:
                    r.update(cvd_route="SECURITY_TXT_EXPIRED")
                if i == 2:
                    r.update(cvd_route="SECURITY_TXT_EXPIRED+POLICY_PAGE")
            code, out, msg = s.run(s.sheet(1, "a1", mutate=m), s.sheet(2, "a2", mutate=m))
            self.assertEqual(code, 0, msg)
            p = metric(out, "primary", "cra-13-cvd")
            s5 = metric(out, "S5_expired_securitytxt_not_found", "cra-13-cvd")
            self.assertEqual((p["TP"], p["FN"], p["TN"]), ("1", "1", "0"))
            self.assertEqual((s5["TP"], s5["FN"], s5["TN"]), ("1", "0", "1"))  # a second route keeps site 2 FOUND

    def test_cvd_found_needs_route(self):
        with tempfile.TemporaryDirectory() as t:
            s = Synthetic([site("DFF", "NNN", "NNN")], t)
            code, out, _ = s.run(s.sheet(1, "a1", mutate=lambda i, r: r.update(cvd_route="")), s.sheet(2, "a2"))
            self.assertEqual(code, 2)
            self.assertIn("cvd FOUND needs a cvd_route", slurp(os.path.join(out, "validation_problems.txt")))

    def test_s4_scope_restricted_recall(self):
        spec = [site("NFF", "NNN", "NNN"), site("NFF", "NNN", "NNN"), site("DFF", "NNN", "NNN")]
        with tempfile.TemporaryDirectory() as t:
            s = Synthetic(spec, t)
            fi = os.path.join(t, "fetch.csv")
            write(fi, [{"site": "site1.example", "requested_url": "https://site1.example/cvd/", "final_url": ""},
                       {"site": "site3.example", "requested_url": "http://www.site3.example/cvd", "final_url": ""}],
                  ["site", "requested_url", "final_url"])
            out = os.path.join(t, "out")
            with redirect_stdout(io.StringIO()):
                code = AA.main(["--sheet-1", s.sheet(1, "a1"), "--sheet-2", s.sheet(2, "a2"), "--machine", s.machine,
                                "--no-commitment", "--fetch-index", fi, "--out", out])
            self.assertEqual(code, 0)
            p = metric(out, "primary", "cra-13-cvd")
            s4 = metric(out, "S4_recall_in_fetched_scope", "cra-13-cvd")
            self.assertEqual((p["TP"], p["FN"]), ("1", "2"))
            self.assertEqual((s4["TP"], s4["FN"]), ("1", "1"))  # site2's evidence URL was never fetched

    def test_norm_url(self):
        self.assertEqual(AA.norm_url("HTTPS://WWW.Example.org/Privacy/#x"), "example.org/Privacy")
        self.assertEqual(AA.norm_url("example.org/a?b=1"), "example.org/a?b=1")


REAL = os.path.join(HERE, "..", "results", "e2_results_v030_20261203.csv")


@unittest.skipUnless(os.path.exists(REAL), "committed E2 results not present")
class RealPacket(unittest.TestCase):
    def test_commitment_matches_committed_results(self):
        rows, got = AA.verify_key(AA.DEFAULT_RESULTS, AA.DEFAULT_COMMITMENT)
        self.assertEqual(len(rows), 240)
        self.assertEqual(got["results_file_sha256"],
                         "89fee0c3c8af72a7a2febba82d5893b76a86713b6fc547c0d13dbcb75a2bc710")

    def test_packet_rebuilds_byte_identical(self):
        import make_packet as MP
        for name, data in MP.build().items():
            self.assertEqual(slurp(os.path.join(HERE, name), mode="rb"), data, name)

    def test_sheets_are_blind_complete_and_differently_ordered(self):
        rows, _ = AA.canonical_machine_table(AA.DEFAULT_RESULTS)
        keys = {AA.site_key(r["site_id"]) for r in rows}
        orders = []
        for n in ("1", "2"):
            path = os.path.join(HERE, f"auditor_sheet_{n}_blank.csv")
            text = slurp(path, encoding="utf-8")
            sheet = read(path)
            self.assertEqual(tuple(sheet[0].keys()), AA.SHEET_COLUMNS)
            self.assertEqual({r["site_key"] for r in sheet}, keys)
            self.assertEqual(len(sheet), 80)
            for banned in ("DETECTED", "NOT_DETECTED", "BLOCKED", "UNREACHABLE", "reserve", "A_large", "B_sme",
                           "C_oss", "method_result", "outcome"):
                self.assertNotIn(banned, text)
            for r in sheet:
                for c in AA.SHEET_COLUMNS:
                    if c not in ("row", "site_key", "organisation", "country", "entry_url"):
                        self.assertEqual(r[c], "", c)
            orders.append([r["site_key"] for r in sheet])
        self.assertNotEqual(orders[0], orders[1])

    def test_blank_sheets_fail_validation(self):
        with tempfile.TemporaryDirectory() as t, redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()):
            code = AA.main(["--sheet-1", os.path.join(HERE, "auditor_sheet_1_blank.csv"),
                            "--sheet-2", os.path.join(HERE, "auditor_sheet_2_blank.csv"), "--out", t])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
