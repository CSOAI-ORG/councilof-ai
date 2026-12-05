import hashlib
import json
import unittest

from regulatory_reaction import catalogue_work


def sha(b):
    return hashlib.sha256(b).hexdigest()


class CatalogueReactionTest(unittest.TestCase):
    def make(self, event="ENTRY_ADDED_TO_INDEX", old=None, new="b" * 64):
        source, native, url = "gb-legislation", "example-1", "https://www.legislation.gov.uk/"
        key = sha(json.dumps([source, native, event, old, new, url], ensure_ascii=False, separators=(",", ":")).encode())
        return {"observation_basis": "PUBLISHER_INDEX_OBSERVATION", "publication_kind": "PUBLISHER_INDEX_METADATA", "request_id": key, "source": source,
                "identifier": native, "event": event, "previous_digest": old, "digest": new,
                "url": url, "observed_at": "2026-11-29T02:00:00Z",
                "source_response_sha256": "a" * 64, "source_index_sha256": "b" * 64, "receipt_sha256": "c" * 64,
                "run_id": 1, "run_attempt": 1, "route": "VERIFY_PUBLICATION_STATUS_AND_ASSESS_SCOPE",
                "legal_applicability": "UNASSESSED"}

    def derive(self, rows, summary=None):
        raw = b"".join(json.dumps(row).encode() + b"\n" for row in rows)
        report = {"files_sha256": {"discovery_candidates.jsonl": sha(raw)},
                  "counts": {"discovery_candidates": len(rows)},
                  "catalogue_delivery": {"state": "REVIEW_QUEUE_AVAILABLE" if rows else "NO_RETAINED_CANDIDATES"}}
        return catalogue_work(report, summary or {}, {sha(raw): raw}.__getitem__)

    def test_each_event_and_retry(self):
        rows = [self.make(), self.make("ENTRY_REVISED", "a" * 64),
                self.make("ABSENT_FROM_PUBLISHER_INDEX", "a" * 64, None), self.make("ENTERED_OBSERVED_WINDOW")]
        result = self.derive(rows)
        self.assertEqual(result["captured_candidates"], 4)
        self.assertTrue(all(r["enactment_verified"] is False for r in result["requests"]))
        self.assertEqual(result, self.derive(rows))
        changed = dict(rows[0], run_id=4)
        self.assertEqual(self.derive([changed])["requests"][0]["request_id"], rows[0]["request_id"])

    def test_research_guides_and_institutional_directories_preserve_their_source_kind(self):
        guide = dict(self.make(), publication_kind="LEGAL_RESEARCH_GUIDE")
        [request] = self.derive([guide])["requests"]
        self.assertEqual(request["scope"], "RESEARCH_LOCATOR_ONLY")
        self.assertFalse(request["enactment_verified"])
        directory = dict(self.make(), publication_kind="INSTITUTIONAL_DIRECTORY",
                         publisher_listed_url="http://www.example.org/")
        [request] = self.derive([directory])["requests"]
        self.assertEqual(request["publisher_listed_url"], directory["publisher_listed_url"])
        self.assertEqual(request["url"], directory["url"])

    def test_policy_metadata_reaches_review_with_ordinary_catalogue_events(self):
        policy = dict(self.make("ABSENT_FROM_PUBLISHER_INDEX", "c" * 64, None),
                      publication_kind="AI_POLICY_INITIATIVE_METADATA",
                      source="oecd-ai-policy-navigator",
                      url="https://oecd.ai/en/dashboards/policy-initiatives/example")
        identity = [policy[k] for k in ("source", "identifier", "event", "previous_digest", "digest", "url")]
        policy["request_id"] = sha(json.dumps(identity, separators=(",", ":")).encode())
        rows = [self.make(), policy]
        result = self.derive(rows)
        self.assertEqual(result["captured_candidates"], 2)
        request = next(item for item in result["requests"] if item["request_id"] == policy["request_id"])
        self.assertEqual(request["scope"], "POLICY_INITIATIVE_METADATA_ONLY")
        self.assertEqual(request["legal_applicability"], "UNASSESSED")
        self.assertEqual(request["state"], "AWAITING_HUMAN_REVIEW")
        self.assertEqual(request["measurement_state"], "UNMEASURED")
        self.assertFalse(request["enactment_verified"])
        self.assertEqual(result, self.derive(rows))
        with self.assertRaises(ValueError):
            self.derive([dict(policy, publication_kind="ENACTED_LAW")])

    def test_unavailable_empty_and_refusals(self):
        self.assertIsNone(catalogue_work({"files_sha256": {}}, {}, None)["captured_candidates"])
        self.assertIsNone(self.derive([], {"catalogue_capture_state": "UNAVAILABLE"})["captured_candidates"])
        self.assertEqual(self.derive([])["captured_candidates"], 0)
        row = self.make()
        for bad in ([dict(row, legal_applicability="APPLIES")], [dict(row, digest="f" * 64)],
                    [row, row], [dict(row, receipt_sha256="bad")], [dict(row, url="file:///local")]):
            with self.assertRaises(ValueError):
                self.derive(bad)


if __name__ == "__main__":
    unittest.main()
