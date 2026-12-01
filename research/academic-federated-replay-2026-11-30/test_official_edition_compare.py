import unittest
import xml.etree.ElementTree as ET
from official_edition_compare import compare_editions,provision_text,fetch_official

BODY="Customer data and business data"
def xml(body=BODY,meta="2025",extra="",group_repeat=1):
    groups="".join("<P1group><Title>Section 1</Title><P1><P1para><Text>"+body+"</Text></P1para></P1></P1group>" for _ in range(group_repeat))
    return ("<Legislation xmlns='http://www.legislation.gov.uk/namespaces/legislation'>"
            "<Meta>"+meta+"</Meta>"+groups+extra+"</Legislation>").encode()

class LegalEditionResearchTest(unittest.TestCase):
    def test_identical_bytes(self):
        r=compare_editions(xml(),xml(),"instrument")
        self.assertEqual(r["verdict"],"EXACT_BYTES_MATCH")
        self.assertEqual(r["next_action"],"NO_NEW_CHANGED_BYTES_DETECTED")

    def test_metadata_only_drift_is_not_substantive_claim(self):
        r=compare_editions(xml(meta="2025"),xml(meta="2026"),"instrument")
        self.assertEqual(r["verdict"],"BYTE_DIFF_TEXT_EQUAL_REVIEW")
        self.assertFalse(r["raw_bytes_equal"])
        self.assertTrue(r["selected_provision_text_equal"])
        self.assertEqual(r["legal_materiality"],"NOT_DETERMINED")
        self.assertEqual(r["next_action"],"SCOPE_QUALIFIED_REVIEW")

    def test_changed_text_requires_review(self):
        r=compare_editions(xml(body="Old"),xml(body="New"),"instrument")
        self.assertEqual(r["verdict"],"BYTE_DIFF_TEXT_DIFF_REVIEW")
        self.assertFalse(r["selected_provision_text_equal"])

    def test_whitespace_normalization_is_scoped(self):
        r=compare_editions(xml(body="Words   together"),xml(body="Words together"),"instrument")
        self.assertEqual(r["verdict"],"BYTE_DIFF_TEXT_EQUAL_REVIEW")
        self.assertFalse(r["applicability_validated"])

    def test_different_unscoped_metadata(self):
        r=compare_editions(xml(extra="<Notes>1</Notes>"),xml(extra="<Notes>2</Notes>"),"instrument")
        self.assertEqual(r["verdict"],"BYTE_DIFF_TEXT_EQUAL_REVIEW")
        self.assertIn("annotations",r["limits"][0])

    def test_no_provision_rejected(self):
        with self.assertRaises(ValueError):provision_text(xml(group_repeat=0))

    def test_duplicate_provision_rejected(self):
        with self.assertRaises(ValueError):provision_text(xml(group_repeat=2))

    def test_empty_provision_rejected(self):
        with self.assertRaises(ValueError):provision_text(xml(body=""))

    def test_wrong_document_rejected(self):
        with self.assertRaises(ValueError):provision_text(b"<NotALaw/>")

    def test_malformed_xml_rejected(self):
        with self.assertRaises(ET.ParseError):provision_text(b"<Legislation")

    def test_oversize_rejected(self):
        with self.assertRaises(ValueError):provision_text(b"x"*2_000_001)

    def test_unapproved_origin_refused(self):
        for url in ("http://www.legislation.gov.uk/", "https://127.0.0.1/private"):
            with self.subTest(url=url),self.assertRaises(ValueError):fetch_official(url)

    def test_never_legal_clearance(self):
        for a,b in [(xml(),xml()),(xml(meta="1"),xml(meta="2")),(xml(body="a"),xml(body="b"))]:
            r=compare_editions(a,b,"instrument")
            self.assertFalse(r["effective_date_validated"])
            self.assertFalse(r["applicability_validated"])
            self.assertEqual(r["human_authority"],"NOT_ESTABLISHED")

if __name__=="__main__":unittest.main(verbosity=2)
