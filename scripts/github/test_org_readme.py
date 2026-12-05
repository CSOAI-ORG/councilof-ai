"""Offline controls for the main repository README snapshot."""

import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


spec = importlib.util.spec_from_file_location("org_readme", Path(__file__).with_name("org-readme.py"))
readme = importlib.util.module_from_spec(spec)
spec.loader.exec_module(readme)


class MainReadmeSnapshot(unittest.TestCase):
    @staticmethod
    def fixture():
        sources = {
            readme.URLS["gspc"]: {"totals": {"lid": "Board totals from the captured data"}},
            readme.URLS["root"]: {"as_of": "2026-01-02T00:00:00Z", "card_count": 1, "card_sha256": ["root-leaf"]},
            readme.URLS["revenue"]: {"one_number": {"id": "distinct_nonself_payers", "all_time": 2, "last_30d": 1}},
        }
        with (
            patch.object(readme, "fetch_json", side_effect=sources.get),
            patch.object(readme, "fetch", return_value=(None, "", b"")),
            patch.object(readme, "now_iso", return_value="2026-01-03T00:00:00Z"),
            patch.object(readme, "probe_badges", return_value=[
                {"url": url, "title": "An older badge total", "ok": True} for url in readme.BADGE_CANDIDATES
            ]),
        ):
            return readme.derive()

    def test_snapshot_is_dated_and_current_values_link_to_their_sources(self):
        block = readme.councilof_top(self.fixture(), None)
        self.assertLess(block.index("_derived 2026-01-03T00:00:00Z"), block.index("Board totals from the captured data"))
        self.assertIn("## Board snapshot", block)
        self.assertIn("| layer | observed at snapshot capture | primary source |", block)
        self.assertIn("as_of `2026-01-02T00:00:00Z`", block)
        self.assertIn("**Non-self payers (publisher snapshot):**", block)
        self.assertIn("matched the root `as_of` at capture?", block)
        for label, key in (("board data", "gspc"), ("signed public root", "root"), ("publisher payment metrics", "revenue")):
            self.assertIn(f"[{label}]({readme.URLS[key]})", block)
        for image in readme.BADGE_CANDIDATES:
            self.assertIn(f"[![GSPC board badge — open the board data for current results]({image})]", block)
        self.assertNotIn("An older badge total", block)

    def test_regeneration_keeps_the_actual_post_marker_feed_and_documentation(self):
        source = Path(__file__).resolve().parents[2] / "README.md"
        original = source.read_bytes()
        prefix, tail = original.split(readme.END.encode(), 1)
        self.assertNotIn(b"\n## Card index feed\n", prefix)
        self.assertTrue(tail.startswith(b"\n\n## Card index feed\n"))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "README.md"
            path.write_bytes(original)
            readme.splice_councilof(path, self.fixture(), None)
            result = path.read_bytes()
        self.assertEqual(result.split(readme.END.encode(), 1)[1], tail)
        self.assertIn(readme.LEAD_LINE.encode(), result)
        self.assertIn(readme.VERIFY_CURLS.encode(), result)


if __name__ == "__main__":
    unittest.main()
