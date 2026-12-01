# SPDX-License-Identifier: Apache-2.0
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import charter_context as charter


class CharterContextTest(unittest.TestCase):
    def test_reference_binds_two_charters_and_external_status(self):
        value = charter.charter_context()
        self.assertEqual(value["foundational_principle"], "The Maternal Covenant")
        self.assertEqual(value["wg_charter_state_at_capture"], "UNDER_DEVELOPMENT")
        self.assertEqual(value["scope"], "SOURCE_LINEAGE_ONLY")
        profile = charter._profile(value["profile_id"])
        self.assertEqual(profile["operational"]["article_one_title"], "Measurement is not authority")
        self.assertEqual(value["partnership_pdf_sha256"], "22553a2ca00ba8c5e7ee83fc3135b715146a9127fb6473774e75cf589eb5f3db")
        rows = profile["partnership"]["articles"]
        self.assertEqual([r["article"] for r in rows], list(range(1, 53)))
        self.assertEqual(rows[31]["title"], "SUPPLY CHAIN TRANSPARENCY")
        self.assertEqual(profile["index_collision"]["legacy_site_title"], "Healthcare AI")
        self.assertEqual(rows[0]["pdf_start_page"], 21)
        self.assertEqual(rows[-1]["pdf_start_page"], 517)
        charter.verify_charter_context(value)

    def test_old_edition_verified_if_writer_default_moves(self):
        value = charter.charter_context()
        with patch.object(charter, "CURRENT_PROFILE", "future-edition"):
            charter.verify_charter_context(value)

    def test_rejects_unknown_missing_relabelled_or_injected_claims(self):
        original = charter.charter_context()
        for edit in ({"profile_id": "../2026-11-29"}, {"profile_id": None}, {"scope": "COMPLIANT"},
                     {"verified": True}, {"wg_charter_state_at_capture": "APPROVED"},
                     {"foundational_article": True}):
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                charter.verify_charter_context({**original, **edit})
        del original["partnership_pdf_sha256"]
        with self.assertRaises(ValueError):
            charter.verify_charter_context(original)

    def test_pinned_profile_corruption_and_missing_source(self):
        record = charter.charter_context()
        profile_id = record["profile_id"]
        with tempfile.TemporaryDirectory() as temp, patch.object(charter, "PROFILE_DIR", Path(temp)):
            with self.assertRaisesRegex(ValueError, "unavailable"):
                charter.verify_charter_context(record)
            (Path(temp) / (profile_id + ".json")).write_text(json.dumps(record))
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                charter.verify_charter_context(record)
        with self.assertRaisesRegex(ValueError, "Source bytes"):
            charter.verify_charter_source(profile_id, "operational_charter", b"replacement charter")


if __name__ == "__main__":
    unittest.main()
