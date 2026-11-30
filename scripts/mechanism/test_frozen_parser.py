import unittest

from frozen_parser import extract, compare, HEADLESS, TITLED
from normaliser_v1 import provision_hash


def article(number, body, style="oj-ti-art"):
    return f'<div id="art_{number}"><p class="{style}">Article {number}</p><p>{body}</p></div>'


TEXT = "The source evidence extends beyond the original shortest acceptable number of characters."


class FrozenComparisonTest(unittest.TestCase):
    def test_positive_control_matches_equal_body_across_heading_classes(self):
        old = extract(article("1", TEXT).encode())
        current = extract(article("1", TEXT, "title-article-norm").encode())
        result, reason = compare(old["1"], current["1"], provision_hash(TEXT))
        self.assertIsNone(reason)
        self.assertEqual(result[0], provision_hash(TEXT))

    def test_insertion_cannot_leak_into_neighbor_or_become_a_number(self):
        before = article("4", TEXT) + article("5", TEXT)
        after = article("4", TEXT) + article("4a", "The inserted article's body. " * 4) + article("5", TEXT)
        old, current = extract(before.encode()), extract(after.encode())
        value, reason = compare(old["4"], current["4"], provision_hash("Article 4 " + TEXT))
        self.assertIsNone(reason)
        self.assertEqual(value[0], provision_hash("Article 4 " + TEXT))
        nested = f'<p class="oj-ti-art">Article 29d</p><p>{TEXT}</p>'
        self.assertNotIn("29", extract((article("1", TEXT) + nested).encode()))

    def test_conflicting_recipes_and_duplicate_or_missing_identity_held(self):
        anchor = provision_hash(TEXT)
        old = {HEADLESS:[(anchor, False)], TITLED:[(anchor, False)]}
        new = {HEADLESS:[(anchor, False)], TITLED:[("other", True)]}
        self.assertEqual(compare(old, new, anchor), (None, "SELECTED_EDITION_AMBIGUOUS_RECIPE"))
        raw = (article("1", TEXT)*2).encode()
        self.assertIsNone(compare(extract(raw)["1"], {}, anchor)[0])
        self.assertEqual(compare(old, extract(raw)["1"], anchor), (None, "SELECTED_EDITION_AMBIGUOUS_IDENTITY"))
        self.assertEqual(compare(old, {}, anchor), (None, "SELECTED_EDITION_EXTRACTION_UNRESOLVED"))

    def test_annex_is_separate_namespace_and_recipe(self):
        raw = (article("1", TEXT) + f'<div id="anx_I"><p>ANNEX I</p><p>{TEXT}</p></div>').encode()
        self.assertNotIn("-1", extract(raw))
        row = extract(raw, include_annex=True)["-1"]
        result, reason = compare(row, row, provision_hash("ANNEX I " + TEXT))
        self.assertIsNone(reason)
        self.assertEqual(result[-1], "parser1.0/annex")


if __name__ == "__main__":
    unittest.main()
