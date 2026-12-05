"""Tests for public_trace_predicates. stdlib unittest; hermetic except LiveUnreachable.

    python -m unittest discover -s tests -v
"""
import json
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import public_trace_predicates as P  # noqa: E402
from public_trace_predicates import base, core, cra, discovery, fixtures, gdpr  # noqa: E402


class NoNetwork:
    def get(self, url):
        raise AssertionError("fetch attempted although self-test should have failed closed: " + url)


def reset_caches():
    for p in P.PREDICATES.values():
        type(p)._self_test_cache = None


class SelfTests(unittest.TestCase):
    def setUp(self):
        reset_caches()

    def test_all_self_tests_pass(self):
        st = P.self_test_all(force=True)
        bad = {k: [c for c in v["cases"] if not c["passed"]] for k, v in st["predicates"].items()}
        self.assertTrue(st["ok"], bad)

    def test_every_predicate_has_both_directions(self):
        for k, p in P.PREDICATES.items():
            exp = [e for _, _, _, e in p.fixture_cases()]
            for need in (core.DETECTED, core.NOT_DETECTED, core.UNREACHABLE):
                self.assertIn(need, exp, f"{k} lacks a {need} fixture")

    def test_bakery_never_detected(self):
        pages = {"https://rosies-bakery.example/": (200, fixtures.H, fixtures.BAKERY)}
        for k, p in P.PREDICATES.items():
            r = p.measure("rosies-bakery.example", core.StubFetcher(pages))
            self.assertEqual(r["result"], core.NOT_DETECTED, k)

    def test_unreachable_is_unreachable_not_not_detected(self):
        for k, p in P.PREDICATES.items():
            r = p.measure("https://unreachable.invalid/", core.StubFetcher({}))
            self.assertEqual(r["result"], core.UNREACHABLE, k)
            self.assertTrue(r["reason"])


class Mutations(unittest.TestCase):
    """Weaken one rule at a time; the discriminating self-test must catch it and
    measure() must refuse to run (fail-closed) without touching the network."""

    def setUp(self):
        reset_caches()

    def tearDown(self):
        reset_caches()

    def _assert_caught(self, key, mod, attr, value):
        old = getattr(mod, attr)
        setattr(mod, attr, value)
        try:
            p = P.PREDICATES[key]
            st = p.self_test(force=True)
            self.assertFalse(st["ok"], f"mutation {mod.__name__}.{attr} not caught by {key}")
            with self.assertRaises(core.SelfTestFailed):
                p.measure("example.com", NoNetwork())
        finally:
            setattr(mod, attr, old)

    def test_controller_matches_anything(self):
        self._assert_caught("gdpr-13", gdpr, "CONTROLLER", re.compile(r"."))

    def test_notice_self_id_matches_anything(self):
        # bakery's "temperature controller from Bakeline Ltd" + address must then leak through
        self._assert_caught("gdpr-13", discovery, "NOTICE_SELF_ID", re.compile(r"."))

    def test_anchor_identification_matches_anything(self):
        self._assert_caught("gdpr-13", discovery, "NOTICE_LINK_STRICT", re.compile(r"."))

    def test_dpo_inside_email_counted(self):
        self._assert_caught("gdpr-37", gdpr, "inside_email", lambda text, at: False)

    def test_source_statement_matches_anything(self):
        # v0.2: the source rule is the SOURCE_PATTERNS list (v0.1: the single SOURCE regex)
        self._assert_caught("gdpr-14", gdpr, "SOURCE_PATTERNS", [re.compile(r".")])

    def test_source_noun_without_type(self):
        self._assert_caught("gdpr-14", gdpr, "SOURCE_TYPE", re.compile(r"(?:)"))

    def test_dpo_negation_disabled(self):
        self._assert_caught("gdpr-37", gdpr, "NEGATION_BEFORE", re.compile(r"(?!x)x"))

    def test_script_not_stripped(self):
        self._assert_caught("gdpr-37", core, "_SKIP", set())

    def test_report_phrase_bare_substring(self):
        self._assert_caught("cra-13-cvd", cra, "REPORT_PHRASE", re.compile(r"report", re.I))

    def test_security_txt_expiry_ignored(self):
        orig = cra.assess_security_txt

        def lax(rec):
            a = orig(rec)
            c = a.get("checks") or {}
            if rec.ok and c.get("contact_count"):
                a["conformant"] = True
            return a
        self._assert_caught("cra-13-cvd", cra, "assess_security_txt", lax)

    def test_year_only_accepted_as_month_year(self):
        self._assert_caught("cra-13-support-period", cra, "MONTH_YEAR", cra.YEAR_ONLY)

    def test_importer_bare_stem(self):
        self._assert_caught("cra-19-importer", cra, "IMPORTER", core.compile_class("import*"))

    def test_unreachable_collapsed_into_not_detected(self):
        def never_unreachable(detected, entry, selected):
            return (core.DETECTED, None) if detected else (core.NOT_DETECTED, None)
        for key, mod in (("gdpr-13", gdpr), ("cra-19-importer", cra)):
            self._assert_caught(key, mod, "decide", never_unreachable)

    # ---------------------------------------------------------------- v0.2 guards (held-out-v1 failures)
    def test_v02_self_identification_matches_anything(self):
        self._assert_caught("gdpr-13", gdpr, "SELF_DEF", re.compile(r"."))

    def test_v02_dpf_transfer_guard_disabled(self):
        self._assert_caught("gdpr-13", gdpr, "TRANSFER_CTX", re.compile(r"(?!x)x"))

    def test_v02_other_party_guard_disabled(self):
        self._assert_caught("gdpr-13", gdpr, "OTHER_PARTY", re.compile(r"(?!x)x"))

    def test_v02_another_controller_guard_disabled(self):
        self._assert_caught("gdpr-13", gdpr, "ANOTHER_BEFORE", re.compile(r"(?!x)x"))

    def test_v02_conditional_guard_disabled(self):
        self._assert_caught("gdpr-14", gdpr, "CONDITIONAL_BEFORE", re.compile(r"(?!x)x"))

    def test_v02_art14_items_guard_disabled(self):
        self._assert_caught("gdpr-14", gdpr, "ART14_ITEMS", re.compile(r"(?!x)x"))

    def test_v02_negation_guard_disabled(self):
        self._assert_caught("gdpr-14", gdpr, "NEGATION_NEAR", re.compile(r"(?!x)x"))

    def test_v02_rights_guard_disabled(self):
        self._assert_caught("gdpr-14", gdpr, "RIGHTS_OR_TEMPLATE", re.compile(r"(?!x)x"))

    @unittest.skipUnless(core.pdftotext_path(), "pdftotext not installed: PDF fixture expects UNREACHABLE")
    def test_v02_pdf_extraction_disabled(self):
        self._assert_caught("gdpr-13", core, "pdf_to_text", lambda body: (None, "disabled"))

    def test_v02_article_url_exclusion_disabled(self):
        self._assert_caught("cra-13-cvd", cra, "article_url", lambda url: None)

    def test_v02_article_meta_exclusion_disabled(self):
        self._assert_caught("cra-13-cvd", cra, "article_doc", lambda doc: None)

    def test_v02_anchor_text_exclusion_disabled(self):
        self._assert_caught("cra-13-cvd", cra, "inside_anchor", lambda doc, at: False)

    def test_v02_support_gap_verb_guard_disabled(self):
        self._assert_caught("cra-13-support-period", cra, "GAP_VERB", re.compile(r"(?!x)x"))

    def test_v02_support_descriptor_guard_disabled(self):
        self._assert_caught("cra-13-support-period", cra, "EOS_DESCRIPTOR_AFTER", re.compile(r"(?!x)x"))

    def test_v02_support_column_ordinal_ignored(self):
        self._assert_caught("cra-13-support-period", cra, "DATE_HEADER_OTHER", re.compile(r"(?!x)x"))

    def test_v02_bare_eol_and_supported_versions_bind_again(self):
        loose = core.compile_class("eol|lts|supported versions|end of support|end of life")
        orig = cra.support_hit

        def v01_like(doc):
            for m in loose.finditer(doc.text):
                d = cra.MONTH_YEAR.search(doc.text, max(0, m.start() - 150), m.start() + 300)
                if d:
                    return {"at": m.start(), "date": d.group(0), "binding": "v0.1", "snippet": ""}, 0
            return orig(doc)
        self._assert_caught("cra-13-support-period", cra, "support_hit", v01_like)


class Shape(unittest.TestCase):
    FORBIDDEN = re.compile(r"(?<!not a )(?<!non-)\bnon[- ]?compliant\b|\bcompliant\b", re.I)

    def _positive(self):
        return P.PREDICATES["gdpr-13"].measure("acme.example", core.StubFetcher(fixtures._site(fixtures.HOME_WITH_PRIVACY, fixtures.NOTICE_EN_FULL)))

    def test_measurement_shape(self):
        r = self._positive()
        for k in ("schema", "predicate", "method", "input", "result", "statement", "signals", "evidence",
                  "fetches", "started_at", "finished_at", "self_test", "counsel_confirmed", "disclaimer"):
            self.assertIn(k, r)
        self.assertEqual(r["result"], core.DETECTED)
        self.assertFalse(r["counsel_confirmed"])
        self.assertTrue(r["method"]["id"] and r["method"]["version"] and len(r["method"]["source_sha256"]) == 64)
        for f in r["fetches"]:
            self.assertRegex(f["sha256"], r"^[0-9a-f]{64}$")
            self.assertRegex(f["fetched_at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual(r["evidence"][0]["entity_form"], "GmbH")
        json.dumps(r)

    def test_wording(self):
        pages = {"https://rosies-bakery.example/": (200, fixtures.H, fixtures.BAKERY)}
        for k, p in P.PREDICATES.items():
            r = p.measure("rosies-bakery.example", core.StubFetcher(pages))
            self.assertIn("not detected by method", r["statement"])
            self.assertIsNone(self.FORBIDDEN.search(r["statement"]), r["statement"])

    def test_deterministic(self):
        a, b = self._positive(), self._positive()
        strip = lambda r: (r["result"], json.dumps(r["signals"], sort_keys=True), json.dumps(r["evidence"], sort_keys=True),
                           [f["sha256"] for f in r["fetches"]], r["method"])
        self.assertEqual(strip(a), strip(b))

    def test_cvd_paths(self):
        p = P.PREDICATES["cra-13-cvd"]
        cases = {n: (t, pg) for n, t, pg, _ in fixtures.cra13_cvd_cases()}
        r = p.measure(*cases["positive_security_txt"][:1], core.StubFetcher(cases["positive_security_txt"][1]))
        self.assertEqual(r["signals"]["path_fired"], "A:security.txt")
        r = p.measure(cases["positive_cvd_page_path_b"][0], core.StubFetcher(cases["positive_cvd_page_path_b"][1]))
        self.assertEqual(r["signals"]["path_fired"], "B:cvd-page")
        r = p.measure(cases["positive_legacy_location"][0], core.StubFetcher(cases["positive_legacy_location"][1]))
        self.assertEqual(r["signals"]["security_txt"]["location"], "legacy /security.txt")
        r = p.measure(cases["negative_expired_security_txt"][0], core.StubFetcher(cases["negative_expired_security_txt"][1]))
        self.assertTrue(r["signals"]["security_txt"]["checks"]["expired_at_fetch"])

    # ---------------------------------------------------------------- v0.2 evidence-level checks
    def _case(self, key, name):
        p = P.PREDICATES[key]
        for n, tgt, pages, _ in p.fixture_cases():
            if n == name:
                return p.measure(tgt, core.StubFetcher(pages))
        raise KeyError(name)

    def test_v02_python_column_date_is_end_of_support_not_first_release(self):
        r = self._case("cra-13-support-period", "v1_python_end_of_support_column_not_first_released")
        self.assertEqual(r["evidence"][0]["date"], "2032-10")       # v0.1 extracted 2027-10-06 (planned first release)
        self.assertTrue(r["evidence"][0]["binding"].startswith("column"))

    def test_v02_kernel_projected_eol_date(self):
        r = self._case("cra-13-support-period", "kernel_projected_eol_column")
        self.assertEqual(r["evidence"][0]["date"], "Dec, 2028")

    def test_v02_gitlab_detected_by_self_identification_not_dpf_clause(self):
        r = self._case("gdpr-13", "v1_gitlab_self_identified_address_after_name")
        self.assertEqual(r["result"], core.DETECTED)
        self.assertEqual(r["evidence"][0]["identified_by"], "self_identification")
        self.assertNotIn("Onward Transfer", r["evidence"][0]["snippet"])

    def test_v02_abinbev_address_with_markt(self):
        r = self._case("gdpr-13", "v1_abinbev_entity_defined_as_we_with_address")
        self.assertEqual(r["evidence"][0]["identified_by"], "self_identification")
        self.assertEqual(r["evidence"][0]["contact_kind"], "postal")

    def test_v02_santander_rejections_are_reported(self):
        r = self._case("gdpr-14", "v1_santander_conditional_art14_items_list")
        rej = [x for row in r["signals"]["per_notice"] for x in row.get("source_rejected", [])]
        self.assertTrue(rej and rej[0]["why"] in ("conditional", "rights-or-template wording", "inside a list of Art 13/14 information items"))

    def test_v02_bbva_article_recorded_as_excluded(self):
        r = self._case("cra-13-cvd", "v1_bbva_news_article_footer_is_not_cvd")
        self.assertEqual(r["result"], core.NOT_DETECTED)
        self.assertTrue(any("slug" in x["why"] for x in r["signals"]["excluded_articles"]))

    def test_v02_pdf_notice_format_and_extractor_recorded(self):
        r = self._case("gdpr-13", "v1_nodejs_pdf_notice")
        self.assertIn("pdf_extractor", r["method"])
        if core.pdftotext_path() or core._pypdf():
            self.assertEqual(r["result"], core.DETECTED)
            self.assertEqual(r["signals"]["per_notice"][0]["format"], "pdf")
        else:
            self.assertEqual(r["result"], core.UNREACHABLE)
            self.assertIn("neither pdftotext nor pypdf", r["reason"])

    def test_v02_versions_bumped(self):
        # v0.3.0 supersedes 0.2.0 (tests/test_v03.py covers the v0.3 changes)
        for k, p in P.PREDICATES.items():
            self.assertEqual(p.VERSION, "0.3.0", k)


class Patterns(unittest.TestCase):
    def test_bounded(self):
        rx = core.compile_class("act|api|dpo|lts|eol")
        for benign in ("contact", "impact", "capital", "rapid", "dpoint", "results", "geolocation", "people"):
            self.assertIsNone(rx.search(benign), benign)
        for hit in ("the act", "an api", "our DPO", "LTS", "EOL"):
            self.assertIsNotNone(rx.search(hit), hit)

    def test_visible_text_strips_script_style(self):
        d = core.parse_html("https://x.example/", "<html><head><style>a{}</style><script>secret()</script></head>"
                            "<body><p>shown</p><noscript>hidden</noscript><template>t</template></body></html>")
        self.assertNotIn("secret", d.text)
        self.assertNotIn("hidden", d.text)
        self.assertIn("shown", d.text)

    def test_contacts(self):
        kinds = {k for _, k, _ in core.find_contacts("Hauptstraße 5, 80331 München · a.b@c.example · 12 Baker Street, London NW1 6XE")}
        self.assertEqual(kinds, {"postal", "email"})
        self.assertEqual(core.find_contacts("In 2024 Siemens grew. Call 2025 Munich."), [])
        self.assertIn("postal", {k for _, k, _ in core.find_contacts("Grote Markt 1, 1000 Brussels")})   # v0.2

    def test_security_txt_parser(self):
        p = cra.parse_security_txt(fixtures.SECTXT_PGP)
        self.assertTrue(p["pgp_signed"])
        self.assertEqual(p["fields"]["contact"], ["mailto:psirt@signed.example"])
        self.assertIsNotNone(cra.parse_rfc3339("2099-12-31T23:59:59.000Z"))
        self.assertIsNone(cra.parse_rfc3339("31 Dec 2099"))


@unittest.skipIf(os.environ.get("PTP_NO_NETWORK"), "live network disabled")
class LiveUnreachable(unittest.TestCase):
    def test_invalid_tld_is_unreachable(self):
        for k, p in P.PREDICATES.items():
            r = p.measure("https://no-such-host.invalid/", core.HttpFetcher(timeout=(5, 5)))
            self.assertEqual(r["result"], core.UNREACHABLE, k)


if __name__ == "__main__":
    unittest.main()
