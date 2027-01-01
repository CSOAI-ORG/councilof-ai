"""v0.3.0 tests: UNREACHABLE class for empty/no-content 2xx, PDF text via pypdf when pdftotext is absent,
role-ranked evidence pointers, and the vocabulary misses of held-out run 4d86112f. stdlib unittest, hermetic.

    python -m unittest discover -s tests -v
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import public_trace_predicates as P  # noqa: E402
from public_trace_predicates import core, fixtures  # noqa: E402
from public_trace_predicates.fixtures import H, page  # noqa: E402

GDPR = ("gdpr-13", "gdpr-14", "gdpr-37")
ALL = tuple(P.PREDICATES)


def run(pred, target, pages):
    return P.PREDICATES[pred].measure(target, core.StubFetcher(pages))


def notice_site(notice_html, host="acme.example", status=200, ctype=H):
    return {f"https://{host}/": (200, H, fixtures.HOME_WITH_PRIVACY),
            f"https://{host}/legal/privacy-notice": (status, ctype, notice_html)}


class Unreachable(unittest.TestCase):
    """Infineon (HTTP 202, 0 bytes) and Django (429 on a guessed path) read NOT_DETECTED in v0.2."""

    def test_entry_202_empty_body_is_unreachable_for_every_predicate(self):
        for k in ALL:
            r = run(k, "https://challenge.example/", {"https://challenge.example/": (202, H, "")})
            self.assertEqual(r["result"], core.UNREACHABLE, k)
            self.assertIn("202", r["reason"], k)

    def test_entry_200_empty_body_is_unreachable(self):
        for k in ALL:
            r = run(k, "https://empty.example/", {"https://empty.example/": (200, H, "   ")})
            self.assertEqual(r["result"], core.UNREACHABLE, k)
            self.assertIn("empty body", r["reason"], k)

    def test_notice_202_empty_is_unreachable_not_not_detected(self):
        for k in GDPR:
            r = run(k, "acme.example", notice_site("", status=202))
            self.assertEqual(r["result"], core.UNREACHABLE, k)

    def test_notice_429_is_unreachable(self):
        for k in GDPR:
            r = run(k, "acme.example", notice_site(page("Too many", "<h1>Slow down</h1>"), status=429))
            self.assertEqual(r["result"], core.UNREACHABLE, k)

    def test_404_notice_is_still_an_observation(self):
        r = run("gdpr-13", "acme.example", notice_site(page("Not found", "<h1>Not found</h1>"), status=404))
        self.assertNotEqual(r["result"], core.DETECTED)

    def test_record_reason_text(self):
        rec = core.FetchRecord(requested_url="https://x.example/", status=202, body=b"")
        self.assertTrue(rec.unobserved)
        self.assertIn("no content", rec.unobserved_reason)
        rec = core.FetchRecord(requested_url="https://x.example/", status=200, body=b"<html>ok</html>")
        self.assertFalse(rec.unobserved)
        self.assertIsNone(rec.unobserved_reason)


class Pdf(unittest.TestCase):
    def setUp(self):
        self._saved = dict(core._PDF_INFO)

    def tearDown(self):
        core._PDF_INFO.clear()
        core._PDF_INFO.update(self._saved)

    @unittest.skipUnless(core._pypdf(), "pypdf not installed")
    def test_pypdf_reads_the_pdf_notice_when_pdftotext_is_absent(self):
        core._PDF_INFO.clear()
        core._PDF_INFO["path"] = None
        text, why = core.pdf_to_text(fixtures.PDF_NOTICE)
        self.assertIsNone(why)
        self.assertIn("privacy@openwidget.example", text)
        self.assertTrue(core.pdf_extractor_info().startswith("pypdf"))

    def test_no_extractor_is_unreachable(self):
        core._PDF_INFO.clear()
        core._PDF_INFO["path"] = None
        saved = core._pypdf
        core._pypdf = lambda: None
        try:
            text, why = core.pdf_to_text(fixtures.PDF_NOTICE)
            self.assertIsNone(text)
            self.assertIn("neither pdftotext nor pypdf", why)
        finally:
            core._pypdf = saved

    def test_pdf_notice_detected_with_some_extractor(self):
        if not (core.pdftotext_path() or core._pypdf()):
            self.skipTest("no PDF extractor")
        r = run("gdpr-13", "pdfnotice.example", fixtures.PDF_SITE)
        self.assertEqual(r["result"], core.DETECTED)


class EvidencePointer(unittest.TestCase):
    """Run b4cb11b7 graded 13 of 37 DETECTED rows as pointing at the wrong contact."""

    def test_dpo_prefers_the_dpo_address_over_a_nearer_general_one(self):
        notice = page("Privacy Notice", """<h1>Privacy Notice</h1>
<p>The controller is ACME Widgets GmbH, Hauptstraße 5, 80331 München.</p>
<p>Data Protection Officer: general enquiries info@acme.example; for data protection matters write to
dpo@acme.example.</p>""")
        r = run("gdpr-37", "acme.example", notice_site(notice))
        self.assertEqual(r["result"], core.DETECTED)
        ev = r["evidence"][0]
        self.assertEqual(ev["value"], "dpo@acme.example")
        self.assertEqual(ev["pointer_basis"], "role_token")

    def test_dpo_toc_self_link_is_not_a_contact(self):
        notice = page("Privacy Notice", """<h1>Privacy Notice</h1>
<p><a href="#dpo">Data Protection Officer</a> <a href="#rights">Your rights</a></p>
<p>We process data to deliver orders.</p>""")
        r = run("gdpr-37", "acme.example", notice_site(notice))
        self.assertNotEqual(r["result"], core.DETECTED)

    def test_cvd_prefers_security_address_and_decodes_mailto(self):
        cvd = page("Security", """<h1>Security</h1>
<p><a href="/security#top">Back to top</a> To report a security vulnerability, read on.
For press questions contact press@corp.example. Send reports to
<a href="mailto:security%40corp.example">our security team</a>.</p>""")
        pages = {"https://corp.example/": (200, H, page("corp", '<a href="/security">Report a vulnerability</a>')),
                 "https://corp.example/security": (200, H, cvd)}
        r = run("cra-13-cvd", "corp.example", pages)
        self.assertEqual(r["result"], core.DETECTED)
        ev = [e for e in r["evidence"] if e.get("kind") != "security.txt"][0]
        self.assertEqual(ev["value"], "mailto:security@corp.example")
        self.assertEqual(ev["pointer_basis"], "role_token")


class Vocabulary(unittest.TestCase):
    """Misses quoted in heldout_report 4d86112f section 5 (reconstructed, development data)."""

    def test_verantwortlich_adjective(self):
        notice = page("Datenschutz", """<h1>Datenschutzerklärung</h1>
<p>Verantwortlich für diese Website ist: Beispiel Analytics GmbH, Speyerer Straße 14, 69115 Heidelberg,
E-Mail: privacy@beispiel.example</p>""")
        self.assertEqual(run("gdpr-13", "acme.example", notice_site(notice))["result"], core.DETECTED)

    def test_which_entity_is_responsible_and_spelled_out_entity_form(self):
        notice = page("Privacy", """<h1>Data privacy</h1>
<p>Which entity is responsible for data processing? Beispiel Motorenwerke Aktiengesellschaft, Petuelring 130,
80788 München, email: dataprivacy@beispiel.example</p>""")
        self.assertEqual(run("gdpr-13", "acme.example", notice_site(notice))["result"], core.DETECTED)

    def test_data_privacy_officer(self):
        notice = page("Privacy", """<h1>Privacy</h1><p>The controller is ACME Widgets GmbH.</p>
<p>The controller's data privacy officer can be reached at dataprivacy@acme.example.</p>""")
        self.assertEqual(run("gdpr-37", "acme.example", notice_site(notice))["result"], core.DETECTED)

    def test_cloudflare_placeholder_counts_as_email(self):
        hits = core.find_contacts("Contact our team at [email protected] for details.")
        self.assertTrue(any(h[1] == "email" for h in hits))

    def test_canadian_postcode_and_cedex_complete_a_postal_address(self):
        self.assertTrue(any(h[1] == "postal" for h in core.find_contacts("171 John Street, Toronto, ON M5T 1X3, Canada")))
        self.assertTrue(any(h[1] == "postal" for h in core.find_contacts("12 place des Etats-Unis 92127 Montrouge cedex")))

    def test_near_miss_still_negative(self):
        # 'responsible' without a processing object, and no entity: must stay NOT_DETECTED
        notice = page("Privacy", "<h1>Privacy</h1><p>We are responsible people who love bread. Email hello@acme.example.</p>")
        self.assertEqual(run("gdpr-13", "acme.example", notice_site(notice))["result"], core.NOT_DETECTED)


class SelfTest(unittest.TestCase):
    def test_every_predicate_self_test_passes_and_is_v030(self):
        for k, p in P.PREDICATES.items():
            type(p)._self_test_cache = None
            st = p.self_test(force=True)
            self.assertTrue(st["ok"], (k, [c for c in st["cases"] if not c["passed"]]))
            self.assertEqual(p.VERSION, "0.3.0")


if __name__ == "__main__":
    unittest.main(verbosity=2)
