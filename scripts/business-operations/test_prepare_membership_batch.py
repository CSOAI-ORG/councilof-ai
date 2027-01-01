import json
from pathlib import Path
import tempfile
import unittest

from prepare_membership_batch import make_registry, prepare


def row(name, homepage="https://example.org/", source="source-a"):
    return {"row_id": source + ":" + name, "source_id": source, "name": name,
            "homepage_url": homepage, "source_url": "https://source.example/members",
            "source_revision": "retained-revision", "membership_tier": "Member"}


class OfflineBatchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.catalogue = self.root / "catalogue.json"
        self.capabilities = self.root / "missing-capabilities.json"
        self.state = self.root / "state"

    def source(self, rows):
        self.catalogue.write_text(json.dumps({"schema": "fixture", "sources": [], "rows": rows}))

    def run_batch(self, count=50):
        return prepare(self.catalogue, self.capabilities, self.state, count)

    def test_normalisation_preserves_source_rows_and_stable_identity(self):
        rows = [row("  Example  LTD (member)", "https://www.EXAMPLE.org/a"),
                row("example ltd", "https://example.org/b", "source-b")]
        entities, _ = make_registry({"rows": rows})
        self.assertEqual(len(entities), 1)
        entity = next(iter(entities.values()))
        self.assertEqual(entity["display_name"], "Example LTD")
        self.assertEqual(entity["source_rows"], rows)
        reversed_entities, _ = make_registry({"rows": list(reversed(rows))})
        self.assertEqual(set(entities), set(reversed_entities))
        invalid = [row("No HTTPS", "http://example.org/"), row("No homepage", "")]
        invalid_ids, _ = make_registry({"rows": invalid})
        reordered_invalid_ids, _ = make_registry({"rows": list(reversed(invalid))})
        self.assertEqual(set(invalid_ids), set(reordered_invalid_ids))
        self.source(rows)
        self.assertEqual(self.run_batch()["counts"],
                         {"imported": 2, "unique": 1, "duplicate": 1, "batch": 1, "queued": 1, "held": 0})

    def test_shared_host_subsidiaries_remain_separate_alias_candidates(self):
        entities, aliases = make_registry({"rows": [row("Parent Ltd"), row("Subsidiary Ltd")]})
        self.assertEqual(len(entities), 2)
        self.assertEqual(len(aliases), 1)
        self.assertEqual(aliases[0]["reason"], "SHARED_HOST_DIFFERENT_NAMES")
        self.assertFalse(aliases[0]["automatically_merged"])
        same_name, candidates = make_registry({"rows": [row("Parent Ltd"), row("Parent Ltd", "https://other.org/")]})
        self.assertEqual(len(same_name), 2)
        self.assertEqual(candidates[0]["reason"], "SAME_NAME_DIFFERENT_HOSTS")

    def test_unchanged_runs_advance_without_duplicate_work(self):
        self.source([row("Organisation " + str(i)) for i in range(4)])
        first = self.run_batch(2)
        files = {key: (self.state / "drafts" / (key + ".md")).read_bytes()
                 for key in first["selected_entity_ids"]}
        second = self.run_batch(2)
        self.assertFalse(set(first["selected_entity_ids"]) & set(second["selected_entity_ids"]))
        self.assertEqual(second["counts"]["queued"], 4)
        self.assertEqual(self.run_batch(2)["counts"]["batch"], 0)
        self.assertEqual(len(list((self.state / "drafts").glob("*.md"))), 4)
        for key, content in files.items():
            self.assertEqual((self.state / "drafts" / (key + ".md")).read_bytes(), content)

    def test_source_change_invalidates_prior_draft_and_review(self):
        rows = [row("Example Ltd")]
        self.source(rows)
        first = self.run_batch()
        old_queue = json.loads((self.state / "human_review_queue.json").read_text())
        rows[0]["source_revision"] = "new-retained-revision"
        self.source(rows)
        second = self.run_batch()
        self.assertTrue(second["input_changed"])
        self.assertEqual(second["invalidated_drafts"], 1)
        self.assertEqual(second["invalidated_review_entries"], 1)
        self.assertEqual(first["selected_entity_ids"], second["selected_entity_ids"])
        new_queue = json.loads((self.state / "human_review_queue.json").read_text())
        self.assertNotEqual(old_queue["entries"][0]["review_id"], new_queue["entries"][0]["review_id"])
        archived = self.state / "invalidated" / first["input_digest"] / "drafts"
        self.assertIn("INVALIDATED", next(archived.glob("*.md")).read_text())

    def test_capability_change_invalidates_and_exact_warm_lead_does_not_imply_intent(self):
        self.source([row("Example Ltd")])
        first = self.run_batch()
        self.capabilities.write_text(json.dumps([
            {"kind": "capability", "name": "Evidence maintenance", "status": "documented_offer",
             "scope": ["Current evidence"], "evidence": [{"source_url": "https://example.com/offer"}]},
            {"kind": "warm_lead", "organisation_name": "Example Ltd", "homepage_url": "https://www.example.org/",
             "source_url": "https://example.com/discussion", "description": "Technical discussion only"}]))
        second = self.run_batch()
        self.assertNotEqual(first["input_digest"], second["input_digest"])
        self.assertEqual(second["invalidated_drafts"], 1)
        draft = next((self.state / "drafts").glob("*.md")).read_text()
        self.assertIn("Technical discussion only", draft)
        self.assertIn("Buying intent: UNKNOWN", draft)
        self.assertIn("Billing: HOLD", draft)

    def test_missing_capabilities_queue_cap_and_invalid_identity_hold(self):
        self.source([row("Organisation " + str(i)) for i in range(101)] +
                    [row("HTTP only", "http://example.org/")])
        first = self.run_batch(100)
        self.assertEqual(first["capability_state"], "MISSING")
        self.assertEqual(first["counts"]["queued"], 100)
        self.assertEqual(first["counts"]["held"], 2)
        self.assertEqual(first["invalid_identity_count"], 1)
        self.assertEqual(first["billing_held_entities"], 102)
        self.assertEqual(self.run_batch(100)["counts"]["batch"], 0)
        draft = next((self.state / "drafts").glob("*.md")).read_text()
        self.assertIn("No capability evidence was supplied", draft)
        self.assertIn("not safety certification", draft)
        self.assertIn("DRAFT / UNSENT", draft)
        with self.assertRaises(ValueError):
            self.run_batch(101)


if __name__ == "__main__":
    unittest.main()
