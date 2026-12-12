import unittest

from legacy_quoted_spans import audit_nested_spans
from normaliser_v1 import provision_hash


INSTRUMENT = "32022L2464"
FROZEN = {"32022L2464:25": provision_hash("d historical text")}


def source(host="3", suffix="d", body="historical text", duplicate=False):
    text = f'<div id="art_{host}"><p class="oj-ti-art" id="node">Article 25{suffix}</p><p>{body}</p></div>'
    return ("<html>" + text * (2 if duplicate else 1) + "</html>").encode()


class QuotedSpanTest(unittest.TestCase):
    def test_match_drift_and_real_identity(self):
        for body, verdict in (("historical text", "MATCH"), ("amended text", "DIFFERS")):
            rows = audit_nested_spans(INSTRUMENT, source(), source(body=body), FROZEN)
            row = rows["32022L2464:25"]
            self.assertEqual(row["span_comparison"], verdict)
            self.assertEqual((row["host_amending_article"], row["quoted_heading"]), ("3", "25d"))
            self.assertEqual(row["legal_article_identity_state"], "HUMAN_CORRECTION_REQUIRED")

    def test_shifted_changed_or_ambiguous_identity_is_held(self):
        for candidate in (source(host="1"), source(suffix="c"), source(duplicate=True), b"<broken"):
            self.assertEqual(audit_nested_spans(INSTRUMENT, source(), candidate, FROZEN), {})


if __name__ == "__main__":
    unittest.main()
