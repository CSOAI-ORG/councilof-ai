"""Hermetic fixtures for the discriminating self-test. Every predicate must:
  * return NOT_DETECTED_BY_METHOD on the benign bakery site (must-FAIL direction),
  * return UNREACHABLE for an unreachable host and for an entry page answering 403,
  * return DETECTED on its positive fixtures (must-PASS direction),
  * return NOT_DETECTED_BY_METHOD on its targeted near-miss negatives.
The bakery page deliberately contains contact details, a postal address, the words
'controller', 'imported', 'support', 'security', 'report', a month+year date, and
privacy/DPO/vulnerability words inside <script>/<style> that must be ignored.

v0.2.0 adds one fixture per FALSE detection and per miss in the held-out-v1 audit notes (names start
with v1_), each a minimal reconstruction of the passage that failed (development data), plus the
near-miss negatives needed so that every new guard has a mutation test.
"""
from __future__ import annotations

H = "text/html; charset=utf-8"
T = "text/plain; charset=utf-8"


def page(title, body, head_extra=""):
    return (f"<!doctype html><html><head><title>{title}</title>{head_extra}</head>"
            f"<body>{body}</body></html>")


BAKERY = page(
    "Rosie's Bakery – fresh bread daily",
    """<h1>Rosie's Bakery</h1>
<p>Our bakery recipe blog. We love baking bread and cakes. Contact the team for catering.
We act fast and react to every comment with a smile.</p>
<p>We bake with flour imported from Italy and support local farms. Our summer menu runs until June 2027.</p>
<p>Our new oven temperature controller from Bakeline Ltd keeps every loaf perfect.</p>
<p>For your security we never store card numbers. Please report any problem with your order to
<a href="mailto:hello@rosies-bakery.example">hello@rosies-bakery.example</a>.</p>
<address>Rosie's Bakery Ltd, 12 Baker Street, London NW1 6XE · www.rosies-bakery.example</address>
<p>Impact of flour prices on a capital idea; rapid delivery. Simulation games, retrieval of lost dogs.</p>
<a href="/menu">Menu</a> <a href="/contact">Contact</a> <a href="/about">About us</a>""",
    head_extra="""<style>.privacy-notice{} /* data protection officer dpo@x.example security.txt */</style>
<script>var t="Privacy Notice. The data controller ACME GmbH, Hauptstraße 5, 80331 München, dpo@acme.example. Data Protection Officer: dpo@acme.example. Report a security vulnerability to security@acme.example. Importer: X GmbH, Hafenstraße 1, 20457 Hamburg, a@b.example. Support period ends March 2030";</script>""",
)


def common_cases():
    return [
        ("benign_bakery", "rosies-bakery.example", {"https://rosies-bakery.example/": (200, H, BAKERY)}, "NOT_DETECTED_BY_METHOD"),
        ("unreachable_host", "https://unreachable.invalid/", {}, "UNREACHABLE"),
        ("entry_403", "https://blocked.example/", {"https://blocked.example/": (403, H, page("Forbidden", "<h1>Access denied</h1>"))}, "UNREACHABLE"),
    ]


# ----------------------------------------------------------------------------- GDPR notices
HOME_WITH_PRIVACY = page("ACME Widgets", """<h1>ACME Widgets</h1><p>Widgets for industry.</p>
<footer><a href="/legal/privacy-notice">Privacy Notice</a> <a href="/imprint">Imprint</a></footer>""")

NOTICE_EN_FULL = page("Privacy Notice | ACME Widgets", """<h1>Privacy Notice</h1>
<h2>1. Who is responsible?</h2>
<p>The controller responsible for processing your personal data is ACME Widgets GmbH,
Hauptstraße 5, 80331 München, Germany, email <a href="mailto:privacy@acme.example">privacy@acme.example</a>.</p>
<h2>2. Data protection officer</h2>
<p>You can contact our Data Protection Officer at dpo@acme.example.</p>
<h2>3. Sources</h2>
<p>We also receive personal data about business contacts from third parties such as credit agencies,
and from publicly available sources.</p>""")

NOTICE_EN_NO_SOURCE = page("Privacy Notice | ACME Widgets", """<h1>Privacy Notice</h1>
<p>The controller responsible for processing your personal data is ACME Widgets GmbH,
Hauptstraße 5, 80331 München, Germany, email privacy@acme.example.</p>
<p>We share your data with third parties such as logistics providers. We keep data for 3 years.</p>""")

NOTICE_DE_FULL = page("Datenschutzerklärung – Beispiel AG", """<h1>Datenschutzerklärung</h1>
<p>Verantwortlicher im Sinne der DSGVO ist die Beispiel AG, Musterstraße 1, 10115 Berlin,
E-Mail: datenschutz@beispiel.example.</p>
<p>Unseren Datenschutzbeauftragten erreichen Sie unter dsb@beispiel.example.</p>
<p>Wir erhalten personenbezogene Daten auch von Dritten, etwa von Auskunfteien.</p>""")

NOTICE_NO_CONTROLLER = page("Privacy Policy", """<h1>Privacy Policy</h1>
<p>We respect your privacy. We use cookies to improve the site. Questions? Write to info@vague.example,
12 Market Street, London EC1A 1BB.</p>""")

NOTICE_ENTITY_CONTACT_NO_ROLE = page("Privacy Policy", """<h1>Privacy Policy</h1>
<p>ACME Widgets GmbH uses cookies and analytics on this website. Questions about cookies:
privacy@acme.example, Hauptstraße 5, 80331 München.</p>""")

NOTICE_CONTROLLER_NO_CONTACT = page("Privacy Policy", """<h1>Privacy Policy</h1>
<p>ACME Widgets GmbH is the controller of your personal data. We process data to deliver widgets.</p>""")

# ---- v0.2 notice texts reconstructed from held-out-v1 audit notes
NOTICE_DPF_ONLY = page("Privacy Statement", """<h1>Privacy Statement</h1>
<p>This privacy statement explains how we handle your personal data.</p>
<p>Onward Transfer Liability: ACME Widgets Inc. is responsible for the processing of Personal Data it receives under the DPF
and subsequently transfers to a third party acting as an agent on its behalf.</p>
<p>Questions: privacy@acme.example, 268 Bush Street, San Francisco, CA 94104.</p>""")
NOTICE_CUSTOMER_CONTROLLER = page("Privacy Statement", """<h1>Privacy Statement</h1>
<p>For enterprise accounts, the enterprise customer that provisioned your account is the Controller of your data and
ACME Widgets GmbH acts as processor. Contact privacy@acme.example, Hauptstraße 5, 80331 München.</p>""")
NOTICE_ABI = page("Privacy Notice", """<h1>Privacy Notice</h1>
<p>This Privacy Notice describes how ABI WIDGETS SA/NV, a company organized under the laws of Belgium, having its registered
office at Grote Markt 1, 1000 Brussels, Belgium, or one of our affiliated entities (“ABI”, “we”, “our” or “us”) collect and
process personal data about visitors of our websites.</p><p>Contact: privacy@abi.example</p>""")
NOTICE_GITLAB_SELFDEF = page("Privacy Statement", """<h1>Privacy Statement</h1>
<p>This privacy statement explains how ACME B.V. and ACME Inc. ("ACME", "we", "our", "us") handle your personal data.</p>
<p>""" + "We describe the categories of data, the purposes and your choices in the sections below. " * 60 + """</p>
<p>Onward Transfer Liability: ACME Inc. is responsible for the processing of Personal Data it receives under the DPF.</p>
<p>Contact Us. Your information is controlled by ACME B.V. and ACME Inc. Email the privacy office at dpo@acme.example.
Our addresses: European Economic Area: ACME B.V., Eduard van Beinumstraat 28, 1077 CZ Amsterdam, Netherlands.</p>""")
NOTICE_ADYEN = page("Privacy Statement", """<h1>Privacy Statement</h1>
<p>Please read this privacy statement to know more about the way Acmepay and its group companies around the world
(hereinafter referred to as “Acmepay” or “we”) collect and process your personal data. This privacy statement applies to the
processing activities in which Acmepay acts as a data controller.</p>
<p>""" + "We explain what data we process, how, why and how long. " * 80 + """</p>
<p>Questions can be addressed to our Data Protection Officer at dpo@acmepay.example or Simon Carmiggeltstraat 5, 1011 DJ Amsterdam.</p>""")
NOTICE_SELFDEF_EMAIL_ONLY = page("Privacy Policy", """<h1>Privacy Policy</h1>
<p>ACME Widgets Ltd (“we”, “us”) runs this website. Write to privacy@acme.example with any question.</p>""")
NOTICE_SANTANDER = page("Data protection policy", """<h1>Data protection policy</h1>
<p>The data subject's personal data shall not be disclosed to third parties.</p>
<p>When data are collected, data subjects are informed about: The purpose of the processing activity of their personal data.
The legal basis of the data processing. The recipients or categories of recipients of personal data. The identity and contact
details of the controller and, where applicable, its representative. The period during which the personal data will be kept.
When personal data are obtained through third parties, the source from which the personal data come, including publicly
accessible sources.</p>
<p>The controller of this website is Banco Ejemplo, S.A., with registered office at Paseo de Pereda 9, 39004 Santander,
email privacidad@ejemplo.example.</p>""")


def _pdf_bytes(lines):
    """Minimal one-page PDF (Helvetica, ASCII text, FlateDecode content stream as in real-world PDFs, so the
    text is not visible to an HTML/text reader) with correct xref offsets. Returns bytes."""
    import zlib
    def esc(x):
        return x.replace(BS, BS + BS).replace("(", BS + "(").replace(")", BS + ")")
    stream = zlib.compress(("BT /F1 9 Tf 40 800 Td 12 TL " + " ".join("(" + esc(l) + ") Tj T*" for l in lines) + " ET").encode("ascii"))
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
            b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(stream) + stream + b"\nendstream"]
    out, offs = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    x = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    out += b"".join(b"%010d 00000 n \n" % o for o in offs)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, x)
    return out


BS, NL, Q = chr(92), chr(10), chr(34)
PDF_NOTICE = _pdf_bytes([
    "Privacy Policy",
    "For purposes of the GDPR, the OpenWidget Foundation (sometimes referred to by " + Q + "we" + Q + " or " + Q + "our" + Q + " below) is the",
    "controller of your personal information.",
    "We describe the data we collect, why we collect it and your choices.",
    "If you have questions, email privacy@openwidget.example or write to us at: OpenWidget Foundation,",
    "Attn: Legal Department, 1 Letterman Drive, Suite D4700, San Francisco, CA 94129.",
])
PDF_SITE = {"https://pdfnotice.example/": (200, H, page("OpenWidget", '<h1>OpenWidget</h1><a href="https://pdfnotice.example/privacy.pdf">Privacy Policy</a>')),
            "https://pdfnotice.example/privacy.pdf": (200, "application/pdf", PDF_NOTICE)}


def _pdf_expected():
    # v0.3: PDF notices are read through pdftotext, else pypdf; with neither the selected notice is
    # unobservable (fail-closed)
    from .core import _pypdf, pdftotext_path
    return "DETECTED" if (pdftotext_path() or _pypdf()) else "UNREACHABLE"


PDF_EXPECTED = _pdf_expected()


def _site(home, notice, host="acme.example", notice_status=200):
    return {f"https://{host}/": (200, H, home),
            f"https://{host}/legal/privacy-notice": (notice_status, H, notice)}


def gdpr_notice_cases(which):
    de_home = page("Beispiel AG", '<h1>Beispiel AG</h1><a href="/datenschutz">Datenschutz</a>')
    cases = [
        ("positive_en_notice", "acme.example", _site(HOME_WITH_PRIVACY, NOTICE_EN_FULL), "DETECTED"),
        ("positive_de_notice", "beispiel.example", {"https://beispiel.example/": (200, H, de_home),
                                                    "https://beispiel.example/datenschutz": (200, H, NOTICE_DE_FULL)}, "DETECTED"),
        ("positive_entry_is_notice", "https://acme.example/legal/privacy-notice", _site(HOME_WITH_PRIVACY, NOTICE_EN_FULL), "DETECTED"),
        ("negative_notice_without_controller", "acme.example", _site(HOME_WITH_PRIVACY, NOTICE_NO_CONTROLLER), "NOT_DETECTED_BY_METHOD"),
        ("negative_entity_and_contact_but_no_controller_role", "acme.example", _site(HOME_WITH_PRIVACY, NOTICE_ENTITY_CONTACT_NO_ROLE), "NOT_DETECTED_BY_METHOD"),
        ("negative_controller_without_contact", "acme.example", _site(HOME_WITH_PRIVACY, NOTICE_CONTROLLER_NO_CONTACT), "NOT_DETECTED_BY_METHOD"),
        ("negative_controller_text_on_non_notice_page", "acme.example",
         {"https://acme.example/": (200, H, page("ACME Widgets", "<h1>ACME</h1>" + NOTICE_EN_FULL.split("<body>")[1]
                                                 .replace("<h1>Privacy Notice</h1>", "")))}, "NOT_DETECTED_BY_METHOD"),
        ("partial_notice_503_is_unreachable", "acme.example", _site(HOME_WITH_PRIVACY, NOTICE_EN_FULL, notice_status=503), "UNREACHABLE"),
        ("positive_linked_notice_without_title_or_h1", "acme.example",
         _site(HOME_WITH_PRIVACY, NOTICE_EN_FULL.replace("<title>Privacy Notice | ACME Widgets</title>", "<title></title>")
               .replace("<h1>Privacy Notice</h1>", "")), "DETECTED"),
        ("negative_privacy_settings_link_is_not_a_notice", "acme.example",
         {"https://acme.example/": (200, H, page("ACME", '<h1>ACME</h1><a href="/consent">Privacy settings</a>')),
          "https://acme.example/consent": (200, H, NOTICE_EN_FULL.replace("<title>Privacy Notice | ACME Widgets</title>", "<title>Settings</title>")
                                           .replace("<h1>Privacy Notice</h1>", "<h1>Cookie settings</h1>"))}, "NOT_DETECTED_BY_METHOD"),
        ("positive_second_hop_from_notice_hub", "acme.example",
         {"https://acme.example/": (200, H, HOME_WITH_PRIVACY),
          "https://acme.example/legal/privacy-notice": (200, H, page("Privacy | ACME", '<h1>Privacy</h1><p>Our notices:</p>'
                                                                   '<a href="/legal/privacy-notice/customers">Privacy notice for customers</a>')),
          "https://acme.example/legal/privacy-notice/customers": (200, H, NOTICE_EN_FULL)}, "DETECTED"),
    ]

    # ---- v0.2: held-out-v1 failures (gdpr-13 and gdpr-14 share the controller rule). These notices carry
    # no source statement, so the controller-positive ones are near-misses for gdpr-14.
    pos = "DETECTED" if which == "13" else "NOT_DETECTED_BY_METHOD"
    pdf_exp = PDF_EXPECTED if (which == "13" or PDF_EXPECTED == "UNREACHABLE") else "NOT_DETECTED_BY_METHOD"
    cases += [
        ("v1_gitlab_dpf_onward_transfer_clause_is_not_controller_id", "acme.example", _site(HOME_WITH_PRIVACY, NOTICE_DPF_ONLY), "NOT_DETECTED_BY_METHOD"),
        ("v1_other_party_named_as_controller", "acme.example", _site(HOME_WITH_PRIVACY, NOTICE_CUSTOMER_CONTROLLER), "NOT_DETECTED_BY_METHOD"),
        ("v1_abinbev_entity_defined_as_we_with_address", "abi.example", _site(HOME_WITH_PRIVACY, NOTICE_ABI, host="abi.example"), pos),
        ("v1_gitlab_self_identified_address_after_name", "acme.example", _site(HOME_WITH_PRIVACY, NOTICE_GITLAB_SELFDEF), pos),
        ("v1_adyen_group_level_no_legal_form_in_definition", "acme.example", _site(HOME_WITH_PRIVACY, NOTICE_ADYEN), "NOT_DETECTED_BY_METHOD"),
        ("v1_axa_another_controller_in_portability_right", "acme.example", _site(HOME_WITH_PRIVACY, page("Privacy Policy",
         "<h1>Privacy Policy</h1><p>You have the right to receive your data and to transfer that data to another data controller "
         "such as ACME Widgets GmbH, Hauptstraße 5, 80331 München, privacy@acme.example.</p>")), "NOT_DETECTED_BY_METHOD"),
        ("selfdef_with_email_only_is_not_enough", "acme.example", _site(HOME_WITH_PRIVACY, NOTICE_SELFDEF_EMAIL_ONLY), "NOT_DETECTED_BY_METHOD"),
        ("v1_nodejs_pdf_notice", "pdfnotice.example", PDF_SITE, pdf_exp),
    ]
    if which == "14":
        passive = NOTICE_EN_NO_SOURCE.replace("We keep data for 3 years.",
                  "Such data is obtained directly from the customer or through private and public databases.")
        rights = NOTICE_EN_NO_SOURCE.replace("We keep data for 3 years.",
                 "You have the right to information about the purposes, the recipients, the source of your data, "
                 "if not collected from us, and the existence of automated decision-making.")
        cases.append(("negative_source_only_in_rights_list", "acme.example", _site(HOME_WITH_PRIVACY, rights), "NOT_DETECTED_BY_METHOD"))
        heading = NOTICE_EN_NO_SOURCE.replace("We keep data for 3 years.",
                  "Sources of personal data: credit agencies and public registers.")
        cases.append(("positive_source_heading_with_type", "acme.example", _site(HOME_WITH_PRIVACY, heading), "DETECTED"))
        cases.append(("positive_passive_source_statement", "acme.example", _site(HOME_WITH_PRIVACY, passive), "DETECTED"))
        cases.append(("negative_no_source_statement", "acme.example", _site(HOME_WITH_PRIVACY, NOTICE_EN_NO_SOURCE), "NOT_DETECTED_BY_METHOD"))
        cases.append(("v1_santander_conditional_art14_items_list", "acme.example", _site(HOME_WITH_PRIVACY, NOTICE_SANTANDER), "NOT_DETECTED_BY_METHOD"))
        cases.append(("conditional_source_sentence_alone", "acme.example", _site(HOME_WITH_PRIVACY, NOTICE_EN_NO_SOURCE.replace(
            "We keep data for 3 years.", "Where we obtain personal data from third parties, we will tell you which ones.")), "NOT_DETECTED_BY_METHOD"))
        cases.append(("art14_items_list_without_conditional", "acme.example", _site(HOME_WITH_PRIVACY, NOTICE_EN_NO_SOURCE.replace(
            "We keep data for 3 years.", "Each notice states: the purposes of the processing; the legal basis; the recipients or categories of "
            "recipients; personal data are obtained from third parties and public registers as listed; the period for which data are stored.")),
            "NOT_DETECTED_BY_METHOD"))
        cases.append(("source_heading_without_source_type", "acme.example", _site(HOME_WITH_PRIVACY, NOTICE_EN_NO_SOURCE.replace(
            "We keep data for 3 years.", "Sources of personal data: as described in the sections of this notice.")), "NOT_DETECTED_BY_METHOD"))
        cases.append(("rights_sentence_mentioning_source", "acme.example", _site(HOME_WITH_PRIVACY, NOTICE_EN_NO_SOURCE.replace(
            "We keep data for 3 years.", "You have the right to know whether we obtain personal data about you from third parties.")), "NOT_DETECTED_BY_METHOD"))
        cases.append(("negated_source_statement", "acme.example", _site(HOME_WITH_PRIVACY, NOTICE_EN_NO_SOURCE.replace(
            "We keep data for 3 years.", "We do not obtain personal data about you from third parties.")), "NOT_DETECTED_BY_METHOD"))
        cases.append(("v1_gitlab_genuine_source_with_self_identification", "acme.example", _site(HOME_WITH_PRIVACY, NOTICE_GITLAB_SELFDEF.replace(
            "<p>Contact Us", "<p>Vendors and Partners: We may receive information about you from third-parties such as vendors, resellers or partners.</p><p>Contact Us")), "DETECTED"))
        cases.append(("v1_abinbev_alias_subject_source", "abi.example", _site(HOME_WITH_PRIVACY, NOTICE_ABI.replace(
            "</p><p>Contact", "</p><p>ABI may obtain information about you from public registers.</p><p>Contact"), host="abi.example"), "DETECTED"))
    else:
        cases.append(("positive_no_source_needed", "acme.example", _site(HOME_WITH_PRIVACY, NOTICE_EN_NO_SOURCE), "DETECTED"))
    return cases


def gdpr37_cases():
    dpo_none = page("Privacy Notice", """<h1>Privacy Notice</h1><p>The controller is ACME Widgets GmbH.
We have appointed a data protection officer.</p><p>Our offices are open Monday to Friday.</p>""")
    dpo_negated = page("Privacy Notice", """<h1>Privacy Notice</h1>
<p>We are not required to appoint a data protection officer. For questions contact us at privacy@small.example.</p>""")
    dpo_form = page("Privacy Notice", """<h1>Privacy Notice</h1>
<p>Our Data Protection Officer can be reached via <a href="/forms/dpo-request">this form</a>.</p>""")
    script_only = page("Privacy Notice", "<h1>Privacy Notice</h1><p>We value privacy.</p>",
                       head_extra="<script>var d='Data Protection Officer: dpo@hidden.example'</script>")
    return [
        ("positive_dpo_email", "acme.example", _site(HOME_WITH_PRIVACY, NOTICE_EN_FULL), "DETECTED"),
        ("positive_dpo_de", "beispiel.example", {"https://beispiel.example/": (200, H, page("B", '<a href="/datenschutz">Datenschutz</a>')),
                                                 "https://beispiel.example/datenschutz": (200, H, NOTICE_DE_FULL)}, "DETECTED"),
        ("positive_dpo_form_link", "acme.example", _site(HOME_WITH_PRIVACY, dpo_form), "DETECTED"),
        ("negative_dpo_only_inside_email_address", "acme.example", _site(HOME_WITH_PRIVACY, page("Privacy Notice",
         "<h1>Privacy Notice</h1><p>For generic questions send your request to DPO.office@acme.example.</p>")), "NOT_DETECTED_BY_METHOD"),
        ("negative_dpo_without_contact", "acme.example", _site(HOME_WITH_PRIVACY, dpo_none), "NOT_DETECTED_BY_METHOD"),
        ("negative_dpo_negated", "acme.example", _site(HOME_WITH_PRIVACY, dpo_negated), "NOT_DETECTED_BY_METHOD"),
        ("negative_dpo_in_script_only", "acme.example", _site(HOME_WITH_PRIVACY, script_only), "NOT_DETECTED_BY_METHOD"),
        ("partial_notice_503_is_unreachable", "acme.example", _site(HOME_WITH_PRIVACY, NOTICE_EN_FULL, notice_status=503), "UNREACHABLE"),
        # v0.2: held-out-v1 weak miss, kept as a documented limitation (DPO term only inside the address)
        ("v1_mozilla_dpo_only_as_email_local_part", "acme.example", _site(HOME_WITH_PRIVACY, page("Firefox Privacy Notice",
         "<h1>Firefox Privacy Notice</h1><p>To contact us about this notice, email dpo@acme.example or write to ACME Corp, "
         "149 New Montgomery Street, San Francisco, CA 94105.</p>")), "NOT_DETECTED_BY_METHOD"),
    ]


# ----------------------------------------------------------------------------- CRA 13 CVD
SECTXT_OK = """# security.txt for oss.example
Contact: mailto:security@oss.example
Contact: https://oss.example/security
Expires: 2099-12-31T23:59:59.000Z
Policy: https://oss.example/security/policy
Preferred-Languages: en
"""
SECTXT_PGP = """-----BEGIN PGP SIGNED MESSAGE-----
Hash: SHA256

Contact: mailto:psirt@signed.example
Expires: 2099-01-01T00:00:00Z
- -dash-escaped comment line
-----BEGIN PGP SIGNATURE-----

iQIzBAEBCAAdFiEE...
-----END PGP SIGNATURE-----
"""
SECTXT_EXPIRED = "Contact: mailto:security@old.example\nExpires: 2020-01-01T00:00:00Z\n"
SECTXT_NO_CONTACT = "Expires: 2099-12-31T23:59:59Z\nPolicy: https://nocontact.example/p\n"
SECTXT_NO_EXPIRES = "Contact: mailto:security@noexp.example\n"


def _home(host, links=""):
    return page(host, f"<h1>{host}</h1><p>Welcome.</p>{links}")


BANK_FOOTER = ("<footer><a href=\"/contact\">Contact</a> <a href=\"https://vdp.bank.example/\">Vulnerability Disclosure Program</a> "
               "<a href=\"https://www.bkms-system.example/bkwebanon/report/clientInfo?cin=x\">Whistleblowing Channel</a> "
               "<a href=\"/tax\">Tax strategy</a></footer>")
BANK_ARTICLE_URL = ("https://bank.example/en/enterprises/from-the-world-of-efficiency-to-the-world-of-security-asia-and-the-"
                    "quiet-redesign-of-the-global-economy/")
BANK_SITE = {
    "https://bank.example/": (200, H, _home("bank", '<a href="https://vdp.bank.example/">Vulnerability Disclosure Program</a> '
                                                     '<a href="https://vdp.bank.example/?lang=en">Report Vulnerabilities</a> '
                                                     f'<a href="{BANK_ARTICLE_URL}">From efficiency to security</a>')),
    "https://vdp.bank.example/": (200, H, page("VDP", '<div id="app"></div>', head_extra='<script src="/app.js"></script>')),
    "https://vdp.bank.example/?lang=en": (200, H, page("VDP", '<div id="app"></div>', head_extra='<script src="/app.js"></script>')),
    BANK_ARTICLE_URL: (200, H, page("From the World of Efficiency to the World of Security",
                                    "<h1>From the World of Efficiency to the World of Security</h1><p>Asia and the quiet redesign "
                                    "of the global economy: supply chains, energy and defence.</p>" + BANK_FOOTER)),
}


def cra13_cvd_cases():
    cvd_page = page("Vulnerability Disclosure Policy", """<h1>Vulnerability Disclosure Policy</h1>
<p>If you believe you have found a security vulnerability in our products, please report it to
<a href="mailto:psirt@corp.example">psirt@corp.example</a>. We follow coordinated disclosure.</p>""")
    infosec = page("Information Security Policy", """<h1>Information Security Policy</h1>
<p>We are ISO 27001 certified. Our information security policy is reviewed yearly by the board.
Contact sales@corp.example for certificates.</p>""")
    script_only = page("Security", "<h1>Security</h1><p>We take security seriously.</p>",
                       head_extra="<script>var x='report a security vulnerability to security@corp.example'</script>")
    return [
        ("positive_security_txt", "oss.example", {"https://oss.example/": (200, H, _home("oss.example")),
                                                  "https://oss.example/.well-known/security.txt": (200, T, SECTXT_OK)}, "DETECTED"),
        ("positive_pgp_signed_security_txt", "signed.example", {"https://signed.example/": (200, H, _home("signed")),
                                                                "https://signed.example/.well-known/security.txt": (200, "text/plain", SECTXT_PGP)}, "DETECTED"),
        ("positive_legacy_location", "legacy.example", {"https://legacy.example/": (200, H, _home("legacy")),
                                                        "https://legacy.example/security.txt": (200, T, SECTXT_OK)}, "DETECTED"),
        ("positive_cvd_page_path_b", "corp.example", {"https://corp.example/": (200, H, _home("corp", '<a href="/vdp">Report a vulnerability</a>')),
                                                      "https://corp.example/vdp": (200, H, cvd_page)}, "DETECTED"),
        ("negative_soft404_html_security_txt", "soft.example", {"https://soft.example/": (200, H, _home("soft")),
                                                                "https://soft.example/.well-known/security.txt": (200, H, page("Not found", "<h1>Page not found</h1><p>Contact: mailto:x@soft.example</p>"))}, "NOT_DETECTED_BY_METHOD"),
        ("negative_expired_security_txt", "old.example", {"https://old.example/": (200, H, _home("old")),
                                                          "https://old.example/.well-known/security.txt": (200, T, SECTXT_EXPIRED)}, "NOT_DETECTED_BY_METHOD"),
        ("negative_security_txt_no_contact", "nocontact.example", {"https://nocontact.example/": (200, H, _home("nc")),
                                                                   "https://nocontact.example/.well-known/security.txt": (200, T, SECTXT_NO_CONTACT)}, "NOT_DETECTED_BY_METHOD"),
        ("negative_security_txt_no_expires", "noexp.example", {"https://noexp.example/": (200, H, _home("ne")),
                                                               "https://noexp.example/.well-known/security.txt": (200, T, SECTXT_NO_EXPIRES)}, "NOT_DETECTED_BY_METHOD"),
        ("negative_infosec_policy_page", "corp.example", {"https://corp.example/": (200, H, _home("corp", '<a href="/security-policy">Security policy</a>')),
                                                          "https://corp.example/security-policy": (200, H, infosec)}, "NOT_DETECTED_BY_METHOD"),
        ("negative_reporting_text_in_script_only", "corp.example", {"https://corp.example/": (200, H, _home("corp", '<a href="/security">Security</a>')),
                                                                    "https://corp.example/security": (200, H, script_only)}, "NOT_DETECTED_BY_METHOD"),
        # ---- v0.2: held-out-v1 FALSE (BBVA): footer anchor "Vulnerability Disclosure Program" + whistleblowing link
        # on a news article reached through the href token "security"; the real VDP host is a JS shell.
        ("v1_bbva_news_article_footer_is_not_cvd", "bank.example", BANK_SITE, "NOT_DETECTED_BY_METHOD"),
        ("anchor_text_reporting_phrase_on_entry_page", "bank.example", {
            "https://bank.example/": (200, H, _home("bank", BANK_FOOTER.replace("https://vdp.bank.example/", "/legal")))},
         "NOT_DETECTED_BY_METHOD"),
        ("article_body_with_reporting_sentence_is_excluded", "bank.example", {
            "https://bank.example/": (200, H, _home("bank", '<a href="/stories/how-our-bug-bounty-helped-researchers-report-flaws-faster-this-year">Security story</a>')),
            "https://bank.example/stories/how-our-bug-bounty-helped-researchers-report-flaws-faster-this-year": (200, H, cvd_page)}, "NOT_DETECTED_BY_METHOD"),
        ("og_type_article_page_is_excluded", "bank.example", {
            "https://bank.example/": (200, H, _home("bank", '<a href="/security">Security</a>')),
            "https://bank.example/security": (200, H, cvd_page.replace("<head>", '<head><meta property="og:type" content="article">'))}, "NOT_DETECTED_BY_METHOD"),
        ("article_excluded_then_real_policy_detected", "bank.example", {
            "https://bank.example/": (200, H, _home("bank", '<a href="/news/security-update">Security news</a> <a href="/vdp">Report a vulnerability</a>')),
            "https://bank.example/news/security-update": (200, H, cvd_page),
            "https://bank.example/vdp": (200, H, cvd_page)}, "DETECTED"),
        ("partial_security_txt_403_is_unreachable", "waf.example", {"https://waf.example/": (200, H, _home("waf")),
                                                                    "https://waf.example/.well-known/security.txt": (403, H, page("Forbidden", "denied"))}, "UNREACHABLE"),
    ]


# ----------------------------------------------------------------------------- CRA 13(19) support period
def cra13_support_cases():
    versions = page("Supported versions", """<h1>Supported versions</h1>
<table><tr><th>Version</th><th>Security support ends</th></tr><tr><td>3.2</td><td>March 2029</td></tr></table>""")
    de = page("Produkt X", "<h1>Produkt X</h1><p>Der Supportzeitraum endet am 31.12.2030.</p>")
    year_only = page("Releases", "<h1>Releases</h1><p>Version 5 is an LTS release supported until 2029.</p>")
    return [
        ("positive_supported_versions_table", "oss.example", {"https://oss.example/": (200, H, _home("oss", '<a href="/versions">Supported versions</a>')),
                                                              "https://oss.example/versions": (200, H, versions)}, "DETECTED"),
        ("positive_de_entry_page", "https://shop.example/produkt-x", {"https://shop.example/produkt-x": (200, H, de)}, "DETECTED"),
        ("negative_year_only", "oss.example", {"https://oss.example/": (200, H, year_only)}, "NOT_DETECTED_BY_METHOD"),
        # ---- v0.2: held-out-v1 FALSE detections (release dates read as support-end dates)
        ("v1_kernel_eol_tag_next_to_release_date", "k.example", {"https://k.example/": (200, H, page("The Kernel Archives",
            "<h1>The Kernel Archives</h1><table><tr><td>stable:</td><td>7.3.5</td><td>2026-11-17</td><td>[tarball]</td></tr>"
            "<tr><td>stable:</td><td>7.2.15 [EOL]</td><td>2026-11-01</td><td>[tarball]</td></tr>"
            "<tr><td>longterm:</td><td>6.18.64</td><td>2026-11-14</td></tr></table>"))}, "NOT_DETECTED_BY_METHOD"),
        ("v1_nodejs_eol_versions_last_updated_column", "n.example", {"https://n.example/": (200, H, page("End-Of-Life (EOL)",
            "<h1>End-Of-Life (EOL)</h1><p>When a version reaches End-Of-Life, it means that it will no longer receive updates.</p>"
            "<h2>EOL Versions</h2><table><tr><th>Version (Codename)</th><th>Last updated</th><th>Vulnerabilities</th></tr>"
            "<tr><td>v25</td><td>Mar 31, 2026</td><td>5H</td></tr><tr><td>v23</td><td>Jun 2, 2025</td><td>3H</td></tr></table>"))},
         "NOT_DETECTED_BY_METHOD"),
        ("v1_postgresql_supported_versions_next_to_release_date", "p.example", {"https://p.example/": (200, H, page("Release 19",
            "<h1>Release 19</h1><p>November 19, 2026: PostgreSQL 19 Released!</p><p>Documentation → PostgreSQL 19</p>"
            "<p>Supported Versions: Current (19) / 18 / 17</p>"))}, "NOT_DETECTED_BY_METHOD"),
        ("v1_python_end_of_support_column_not_first_released", "py.example", {"https://py.example/": (200, H, page("Downloads",
            "<h1>Download</h1><p>Active Python releases</p><ol><li><span>Python version</span>\n<span>Maintenance status</span>"
            "<span>First released</span>\n<span>End of support</span>\n<span>Release schedule</span></li>"
            "<li><span>3.16</span>\n<span>pre-release</span>\n<span>Download</span>\n<span>2027-10-06 (planned)</span>\n<span>2032-10</span>\n<span>PEP 826</span></li>"
            "<li><span>3.15</span>\n<span>bugfix</span>\n<span>Download</span>\n<span>2026-10-09</span>\n<span>2031-10</span></li></ol>"))}, "DETECTED"),
        ("kernel_projected_eol_column", "k.example", {"https://k.example/": (200, H, page("Releases",
            "<h1>Releases</h1><p>Longterm release kernels</p><table><tr><th>Version</th><th>Maintainer</th><th>Released</th>"
            "<th>Projected EOL</th></tr><tr><td>6.18</td><td>Greg</td><td>2025-11-30</td><td>Dec, 2028</td></tr></table>"))}, "DETECTED"),
        ("release_year_column_then_eol_month_year", "k.example", {"https://k.example/": (200, H, page("Releases",
            "<h1>Releases</h1><table><tr><th>Version</th><th>Released</th><th>Projected EOL</th></tr>"
            "<tr><td>4.2</td><td>2025</td><td>Dec, 2028</td></tr></table>"))}, "DETECTED"),
        ("release_date_with_eol_prose_is_not_bound", "r.example", {"https://r.example/": (200, H, page("News",
            "<h1>News</h1><p>The end of life of version 3 was announced on 4 March 2025.</p><p>Released: June 2026. "
            "Read our end-of-life policy.</p>"))}, "NOT_DETECTED_BY_METHOD"),
        ("sentence_supported_until", "s.example", {"https://s.example/": (200, H, page("Router R",
            "<h1>Router R</h1><p>Firmware 2.x is supported until 30 June 2031 with security updates.</p>"))}, "DETECTED"),
        ("negative_term_in_script_only", "oss.example", {"https://oss.example/": (200, H, page("Home", "<h1>Home</h1>",
                                                         head_extra="<script>x='end of support: March 2029'</script>"))}, "NOT_DETECTED_BY_METHOD"),
        ("partial_candidate_500_is_unreachable", "oss.example", {"https://oss.example/": (200, H, _home("oss", '<a href="/versions">Supported versions</a>')),
                                                                  "https://oss.example/versions": (500, H, "error")}, "UNREACHABLE"),
    ]


# ----------------------------------------------------------------------------- CRA 19 importer
def cra19_cases():
    prod_de = page("Smart Plug Z – Beispiel Shop", """<h1>Smart Plug Z</h1><p>WLAN-Steckdose.</p>
<h2>Herstellerinformationen</h2><p>Hersteller: Shenzhen Example Co., Ltd.</p>
<p>Importeur: Beispiel Import GmbH, Hafenstraße 12, 20457 Hamburg, kontakt@beispiel-import.example</p>""")
    prod_en = page("Camera Q", """<h1>Camera Q</h1><p>Product safety information</p>
<p>Imported by: Example Imports B.V., Keizersgracht 100, 1015 CV Amsterdam, www.exampleimports.example</p>""")
    explainer = page("CRA explained", """<h1>What importers must do under the CRA</h1>
<p>Importers shall indicate their name, the postal address and email address on the product. Read our guide.</p>""")
    manuf_only = page("Router R", """<h1>Router R</h1><p>Manufacturer: Example Networks GmbH, Netzweg 4, 10115 Berlin,
info@example-networks.example</p>""")
    linked = page("Lamp L", '<h1>Lamp L</h1><a href="/product-safety/lamp-l">Product safety information</a>')
    return [
        ("positive_importer_de", "https://shop.example/smart-plug-z", {"https://shop.example/smart-plug-z": (200, H, prod_de)}, "DETECTED"),
        ("positive_importer_en", "https://shop.example/camera-q", {"https://shop.example/camera-q": (200, H, prod_en)}, "DETECTED"),
        ("positive_linked_safety_page", "https://shop.example/lamp-l", {"https://shop.example/lamp-l": (200, H, linked),
                                                                         "https://shop.example/product-safety/lamp-l": (200, H, prod_en)}, "DETECTED"),
        ("negative_explainer_without_address", "https://law.example/cra", {"https://law.example/cra": (200, H, explainer)}, "NOT_DETECTED_BY_METHOD"),
        ("negative_manufacturer_only", "https://shop.example/router-r", {"https://shop.example/router-r": (200, H, manuf_only)}, "NOT_DETECTED_BY_METHOD"),
        ("partial_safety_page_503_is_unreachable", "https://shop.example/lamp-l", {"https://shop.example/lamp-l": (200, H, linked),
                                                                                     "https://shop.example/product-safety/lamp-l": (503, H, "x")}, "UNREACHABLE"),
    ]
